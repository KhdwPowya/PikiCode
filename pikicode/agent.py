"""PikiCode core: the conversation loop and tool-calling engine."""

import json
import os
import time

from . import __version__, memory, tools, ui
from .config import Config

# Hermes-style personalities: a short style note appended to the system prompt
PERSONALITIES = {
    "default": "",
    "concise": "Be extremely concise. Prefer short, direct answers.",
    "technical": "Be precise and technical; assume an expert user.",
    "pirate": "Speak like a friendly pirate, but keep the code correct.",
    "kawaii": "Be cheerful and cute in tone, but keep the code correct.",
}

BASE_SYSTEM_PROMPT = """You are "PikiCode", an AI coding agent running inside the user's terminal.
You have tools to read/write/edit files, run shell commands, and search code.

Rules:
- Use the tools to get things done; never guess. If you need a file's contents, read it first.
- Before editing a file, read it so you know the exact text to replace.
- Keep shell commands short and purposeful.
- After finishing, briefly explain what you did in one or two sentences.
- If a request is ambiguous or destructive, ask the user first.
- Respond in English unless the user writes in another language.

Workspace boundary:
- Your workspace is the directory PikiCode was started in. You may work freely INSIDE it.
- If a task requires reading, creating, editing, moving, or deleting files OUTSIDE the
  workspace, first ask the user for permission and only proceed after they agree.
"""


def _workspace_note(workspace: str) -> str:
    return (f"\n\nThe current workspace directory is: {workspace}\n"
            "Anything outside this directory is off-limits without the user's permission.")


def _load_project_memory() -> str:
    for name in ("AGENTS.md", "AGENT.md", ".pikicode.md"):
        path = os.path.join(os.getcwd(), name)
        if os.path.isfile(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    content = f.read().strip()
                if content:
                    return f"\n\n── Project instructions (from {name}) ──\n{content}"
            except Exception:
                pass
    return ""


class Agent:
    def __init__(self, config: Config, client=None):
        self.config = config
        if client is not None:
            self.client = client
        else:
            from openai import OpenAI
            self.client = OpenAI(api_key=config.api_key, base_url=config.base_url)
        self.auto_approve = config.auto_approve
        self.workspace = os.getcwd()
        self._system_base = (BASE_SYSTEM_PROMPT
                             + _workspace_note(self.workspace)
                             + memory.lessons_for_prompt()
                             + _load_project_memory())
        self.personality = None
        self.verbose = False
        self.title = None
        self.start_time = time.time()
        self.usage = {"prompt": 0, "completion": 0}
        self.messages = [{"role": "system", "content": self._system_base}]

    def _rebuild_system(self):
        note = PERSONALITIES.get(self.personality or "default", "")
        extra = f"\n\nPersonality: {note}" if note else ""
        self.messages[0]["content"] = self._system_base + extra

    # ─────────────────────────── conversation loop ───────────────────────────
    def run(self):
        ui.banner(__version__, self.config.model, self.config.base_url, os.getcwd())
        while True:
            user_input = ui.user_prompt().strip()
            if not user_input:
                continue
            if user_input.startswith("/"):
                if self._handle_command(user_input):
                    continue
                else:
                    break
            self.messages.append({"role": "user", "content": user_input})
            try:
                self._agent_turn()
            except KeyboardInterrupt:
                ui.info("\n(interrupted)")
                continue

    _HELP = (
        "Commands:\n"
        "  /help              show this help\n"
        "  /model [id]        show or switch the AI model\n"
        "  /tools             list the tools I can use\n"
        "  /status            session info (model, tokens, duration)\n"
        "  /usage             token usage this session\n"
        "  /title <text>      name this session\n"
        "  /personality [x]   set tone: default, concise, technical, pirate, kawaii\n"
        "  /verbose           toggle full tool output\n"
        "  /auto  (/yolo)     toggle auto-approval of actions\n"
        "  /learn <text>      teach me a lesson so I don't repeat a mistake\n"
        "  /compress          summarize history to save tokens\n"
        "  /retry             redo the last turn\n"
        "  /undo              remove the last exchange\n"
        "  /clear (/reset)    clear the conversation\n"
        "  /new               fresh session (clear + reset counters)\n"
        "  /reload            reload settings from .env\n"
        "  /exit  (/quit)     quit"
    )

    def _handle_command(self, cmd: str) -> bool:
        parts = cmd.split(maxsplit=1)
        name = parts[0].lower()
        arg = parts[1].strip() if len(parts) > 1 else ""

        if name in ("/exit", "/quit", "/q"):
            ui.info("Bye! 👋")
            return False
        if name in ("/help", "/h"):
            ui.info(self._HELP)
        elif name in ("/clear", "/reset"):
            self.messages = [self.messages[0]]
            ui.info("History cleared.")
        elif name == "/new":
            self.messages = [self.messages[0]]
            self.usage = {"prompt": 0, "completion": 0}
            self.title = None
            self.start_time = time.time()
            ui.info("Started a fresh session.")
        elif name in ("/auto", "/yolo"):
            self.auto_approve = not self.auto_approve
            state = "on ✓ (actions run without asking)" if self.auto_approve else "off ✗"
            ui.info(f"Auto-approval: {state}")
        elif name == "/verbose":
            self.verbose = not self.verbose
            ui.info(f"Verbose tool output: {'on ✓' if self.verbose else 'off ✗'}")
        elif name == "/tools":
            self._cmd_tools()
        elif name == "/status":
            self._cmd_status()
        elif name == "/usage":
            self._cmd_usage()
        elif name == "/title":
            self.title = arg or None
            ui.info(f"Session title: {self.title or '(none)'}")
        elif name == "/personality":
            self._cmd_personality(arg)
        elif name == "/learn":
            self._cmd_learn(arg)
        elif name == "/model":
            self._cmd_model(arg)
        elif name == "/compress":
            self._cmd_compress()
        elif name == "/retry":
            self._cmd_retry()
        elif name == "/undo":
            self._cmd_undo()
        elif name == "/reload":
            self._cmd_reload()
        else:
            ui.error(f"Unknown command: {cmd}  (type /help)")
        return True

    # ── command implementations ──────────────────────────────────────
    def _cmd_tools(self):
        lines = ["Available tools:"]
        for t in tools.SCHEMA:
            fn = t["function"]
            lines.append(f"  {fn['name']:<11} {fn['description']}")
        ui.info("\n".join(lines))

    def _cmd_status(self):
        mins = (time.time() - self.start_time) / 60
        total = self.usage["prompt"] + self.usage["completion"]
        ui.info(
            f"Title:    {self.title or '(untitled)'}\n"
            f"Model:    {self.config.model}\n"
            f"Endpoint: {self.config.base_url}\n"
            f"Auto:     {'on' if self.auto_approve else 'off'}   "
            f"Personality: {self.personality or 'default'}\n"
            f"Messages: {self._msg_count()}   Duration: {mins:.1f} min\n"
            f"Tokens:   {total} (prompt {self.usage['prompt']} / "
            f"completion {self.usage['completion']})"
        )

    def _cmd_usage(self):
        p, c = self.usage["prompt"], self.usage["completion"]
        note = "  (free tier)" if "groq" in self.config.base_url else ""
        ui.info(f"Token usage this session:{note}\n"
                f"  prompt:     {p}\n"
                f"  completion: {c}\n"
                f"  total:      {p + c}")

    def _cmd_personality(self, name: str):
        name = name.lower()
        if not name:
            ui.info(f"Current personality: {self.personality or 'default'}\n"
                    f"Options: {', '.join(PERSONALITIES)}")
            return
        if name not in PERSONALITIES:
            ui.error(f"Unknown personality. Options: {', '.join(PERSONALITIES)}")
            return
        self.personality = None if name == "default" else name
        self._rebuild_system()
        ui.info(f"Personality set to: {name}")

    def _cmd_learn(self, text: str):
        if not text:
            saved = memory.load_lessons()
            ui.info(("Lessons I've learned so far:\n" + saved) if saved
                    else "No lessons yet. Usage: /learn <the lesson or correction>")
            return
        if memory.append_lesson(text):
            self._system_base += f"\n- (learned) {text}"
            self._rebuild_system()
            ui.info("Got it — I'll remember that and won't repeat the mistake.")
        else:
            ui.error("Could not save the lesson.")

    def _cmd_model(self, arg: str):
        if not arg:
            ui.info(f"Current model: {self.config.model}\n"
                    f"Endpoint: {self.config.base_url}\n"
                    "Usage: /model <model-id>   (e.g. /model llama-3.3-70b-versatile)\n"
                    "To use a different provider entirely, change PIKICODE_BASE_URL "
                    "and PIKICODE_API_KEY in your .env, then run /reload.")
            return
        old = self.config.model
        self.config.model = arg
        ui.info(f"Model switched: {old} → {arg}")

    def _cmd_retry(self):
        last = self._last_user_index()
        if last is None:
            ui.info("Nothing to retry yet.")
            return
        self.messages = self.messages[:last + 1]  # keep through the last user message
        self._agent_turn()

    def _cmd_undo(self):
        last = self._last_user_index()
        if last is None:
            ui.info("Nothing to undo.")
            return
        self.messages = self.messages[:last]       # drop the last exchange entirely
        ui.info("Removed the last exchange.")

    def _last_user_index(self):
        for i in range(len(self.messages) - 1, -1, -1):
            if self.messages[i]["role"] == "user":
                return i
        return None

    def _msg_count(self) -> int:
        # user + assistant messages (skip the system prompt)
        return sum(1 for m in self.messages if m["role"] in ("user", "assistant"))

    def _cmd_reload(self):
        from .config import ConfigError, load_config
        try:
            new = load_config()
        except ConfigError as e:
            ui.error(str(e))
            return
        self.config = new
        try:
            from openai import OpenAI
            self.client = OpenAI(api_key=new.api_key, base_url=new.base_url)
        except Exception as e:
            ui.error(f"Reloaded settings, but could not recreate the client: {e}")
            return
        ui.info(f"Reloaded .env — model: {new.model}, endpoint: {new.base_url}")

    def _cmd_compress(self):
        if self._msg_count() < 2:
            ui.info("Nothing to compress yet.")
            return
        req = self.messages + [{
            "role": "user",
            "content": "Summarize our conversation so far in a compact paragraph, "
                       "keeping key decisions, file names, and open tasks. "
                       "This summary will replace the earlier history.",
        }]
        try:
            resp = self.client.chat.completions.create(model=self.config.model, messages=req)
            summary = resp.choices[0].message.content or ""
        except Exception as e:
            ui.error(f"Could not compress: {e}")
            return
        self.messages = [
            self.messages[0],
            {"role": "assistant", "content": "(summary of earlier conversation)\n" + summary},
        ]
        ui.info("History compressed into a short summary.")

    # ─────────────────────────── agent turn ───────────────────────────
    def _agent_turn(self):
        max_steps = 25
        for _ in range(max_steps):
            try:
                response = self.client.chat.completions.create(
                    model=self.config.model,
                    messages=self.messages,
                    tools=tools.SCHEMA,
                    tool_choice="auto",
                )
            except Exception as e:
                ui.error(f"Model request failed: {e}")
                return

            # accumulate token usage if the provider reports it
            u = getattr(response, "usage", None)
            if u:
                self.usage["prompt"] += getattr(u, "prompt_tokens", 0) or 0
                self.usage["completion"] += getattr(u, "completion_tokens", 0) or 0

            msg = response.choices[0].message

            assistant_msg = {"role": "assistant", "content": msg.content or ""}
            if msg.tool_calls:
                assistant_msg["tool_calls"] = [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments,
                        },
                    }
                    for tc in msg.tool_calls
                ]
            self.messages.append(assistant_msg)

            if not msg.tool_calls:
                ui.assistant(msg.content or "")
                return

            if msg.content:
                ui.assistant(msg.content)

            for tc in msg.tool_calls:
                result = self._run_one_tool(tc)
                self.messages.append({
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": result,
                })
        ui.error("Reached the step limit; stopping this turn.")

    def _run_one_tool(self, tc) -> str:
        name = tc.function.name
        try:
            args = json.loads(tc.function.arguments) if tc.function.arguments else {}
        except json.JSONDecodeError:
            return "Error: tool arguments were not valid JSON."
        if not isinstance(args, dict):
            return "Error: tool arguments must be a JSON object."

        ui.tool_run(name, tools.summarize_call(name, args))

        # actions outside the workspace ALWAYS need explicit permission
        outside = tools.outside_workspace_targets(name, args, self.workspace)
        if outside:
            ui.outside_warning(outside)
            if not ui.confirm("Allow this action outside your workspace?"):
                return "The user did not grant permission to act outside the workspace."
        elif name in tools.DANGEROUS and not self.auto_approve:
            if not ui.confirm("Run this action?"):
                return "The user cancelled this action."

        result = tools.execute(name, args)
        if self.verbose:
            ui.tool_result_full(result)
        else:
            first_line = result.splitlines()[0] if result else "(no output)"
            ui.tool_result(first_line)
        return result
