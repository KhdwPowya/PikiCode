"""Offline tests for PikiCode — no API key or openai library required.

A fake client simulates the model so we can exercise the full agent loop
and every tool.
"""

import os
import sys
import tempfile
import types

sys.modules.setdefault("openai", types.ModuleType("openai"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from pikicode import tools                 # noqa: E402
from pikicode.agent import Agent           # noqa: E402
from pikicode.config import Config         # noqa: E402

PASS, FAIL = 0, 0


def check(name, cond):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  ok   {name}")
    else:
        FAIL += 1
        print(f"  FAIL {name}  <<<")


# ─────────────────────────── tools ───────────────────────────
print("\n[1] tools")
work = tempfile.mkdtemp()
os.chdir(work)

r = tools.execute("write_file", {"path": "hello.txt", "content": "hello world"})
check("write_file writes", "Wrote" in r and os.path.exists(os.path.join(work, "hello.txt")))

r = tools.execute("read_file", {"path": "hello.txt"})
check("read_file numbers lines", "hello world" in r and "1 |" in r)

r = tools.execute("read_file", {"path": "nope.txt"})
check("read_file handles missing", "not found" in r)

r = tools.execute("edit_file", {"path": "hello.txt", "old_text": "world", "new_text": "PikiCode"})
check("edit_file replaces", "Edited" in r)
check("edit_file changed content", "PikiCode" in open("hello.txt", encoding="utf-8").read())

r = tools.execute("edit_file", {"path": "hello.txt", "old_text": "absent", "new_text": "x"})
check("edit_file handles missing text", "not found" in r)

r = tools.execute("list_dir", {"path": "."})
check("list_dir sees file", "hello.txt" in r)

r = tools.execute("run_shell", {"command": "echo hi123"})
check("run_shell runs", "hi123" in r and "exit code: 0" in r)

r = tools.execute("run_shell", {"command": "exit 3"})
check("run_shell reports exit code", "exit code: 3" in r)

open("data.py", "w").write("secret_token = 42\n")
r = tools.execute("search", {"pattern": "secret_token", "path": "."})
check("search finds pattern", "secret_token" in r)

r = tools.execute("unknown_tool", {})
check("unknown tool handled", "unknown tool" in r)

r = tools.execute("read_file", {})
check("missing args don't crash", "Error" in r)


# ─────────── fake model client ───────────
class _Fn:
    def __init__(self, name, arguments):
        self.name = name
        self.arguments = arguments

class _ToolCall:
    def __init__(self, id, name, arguments):
        self.id = id
        self.function = _Fn(name, arguments)

class _Msg:
    def __init__(self, content=None, tool_calls=None):
        self.content = content
        self.tool_calls = tool_calls

class _Choice:
    def __init__(self, msg):
        self.message = msg

class _Resp:
    def __init__(self, msg):
        self.choices = [_Choice(msg)]

class FakeChat:
    def __init__(self, script):
        self.script = list(script)
        self.calls = 0
        self.completions = self

    def create(self, **kwargs):
        msg = self.script[self.calls]
        self.calls += 1
        return _Resp(msg)

class FakeClient:
    def __init__(self, script):
        self.chat = FakeChat(script)


print("\n[2] agent loop (fake model)")
cfg = Config(api_key="fake", base_url="http://fake", model="fake-model", auto_approve=True)

script = [
    _Msg(content=None, tool_calls=[
        _ToolCall("call_1", "write_file", '{"path": "out.txt", "content": "made by the agent"}')
    ]),
    _Msg(content="I created out.txt.", tool_calls=None),
]
agent = Agent(cfg, client=FakeClient(script))
agent.messages.append({"role": "user", "content": "create a file out.txt"})
agent._agent_turn()
check("agent ran tool and made file", os.path.exists(os.path.join(work, "out.txt")))
check("file content correct", "made by the agent" in open("out.txt", encoding="utf-8").read())
roles = [m["role"] for m in agent.messages]
check("tool message recorded", "tool" in roles)
check("final assistant message recorded", roles[-1] == "assistant")

script2 = [
    _Msg(content=None, tool_calls=[
        _ToolCall("c1", "write_file", '{"path": "a.txt", "content": "1"}'),
        _ToolCall("c2", "write_file", '{"path": "b.txt", "content": "2"}'),
    ]),
    _Msg(content="Made two files.", tool_calls=None),
]
agent2 = Agent(cfg, client=FakeClient(script2))
agent2.messages.append({"role": "user", "content": "make two files"})
agent2._agent_turn()
check("multiple tools in one turn",
      os.path.exists(os.path.join(work, "a.txt")) and os.path.exists(os.path.join(work, "b.txt")))

script3 = [
    _Msg(content=None, tool_calls=[_ToolCall("c1", "read_file", '{bad json')]),
    _Msg(content="done.", tool_calls=None),
]
agent3 = Agent(cfg, client=FakeClient(script3))
agent3.messages.append({"role": "user", "content": "read"})
try:
    agent3._agent_turn()
    check("bad JSON args don't crash", True)
except Exception:
    check("bad JSON args don't crash", False)

# command handling
check("/help handled", agent._handle_command("/help") is True)
check("/exit returns False", agent._handle_command("/exit") is False)


# ─────────────────────────── workspace boundary ───────────────────────────
print("\n[3] workspace boundary")
import pikicode.ui as ui  # noqa: E402

# is_within_workspace
check("path inside is within", tools.is_within_workspace("sub/file.txt", work))
check("workspace itself is within", tools.is_within_workspace(".", work))
outside_dir = tempfile.mkdtemp()
check("other dir is outside", not tools.is_within_workspace(outside_dir, work))

# extract paths from shell command
paths = tools.extract_paths_from_command('mv a.txt "/etc/passwd" && echo hi')
check("extracts absolute path from command", any("/etc/passwd" in p for p in paths))
check("ignores non-path words", not tools.extract_paths_from_command("git status"))

# outside_workspace_targets
check("write inside -> no outside", tools.outside_workspace_targets(
    "write_file", {"path": "x.txt", "content": "1"}, work) == [])
out = tools.outside_workspace_targets(
    "write_file", {"path": os.path.join(outside_dir, "y.txt"), "content": "1"}, work)
check("write outside -> flagged", len(out) == 1)

# agent gate: outside write is blocked when user says no
import json as _json  # noqa: E402
_orig_confirm = ui.confirm
outside_target = os.path.join(outside_dir, "blocked.txt")
_deny_args = _json.dumps({"path": outside_target, "content": "should not be written"})
script_out = [
    _Msg(content=None, tool_calls=[_ToolCall("c1", "write_file", _deny_args)]),
    _Msg(content="ok", tool_calls=None),
]
ui.confirm = lambda q: False           # user denies
agent_out = Agent(cfg, client=FakeClient(script_out))
agent_out.messages.append({"role": "user", "content": "write outside"})
agent_out._agent_turn()
check("denied outside write did NOT create file", not os.path.exists(outside_target))
# the tool result fed back to the model should mention no permission
tool_msgs = [m for m in agent_out.messages if m["role"] == "tool"]
check("denial reported to model", any("permission" in m["content"] for m in tool_msgs))

# and allowed when user says yes
_allow_args = _json.dumps({"path": outside_target, "content": "allowed"})
ui.confirm = lambda q: True            # user allows
agent_ok = Agent(cfg, client=FakeClient([
    _Msg(content=None, tool_calls=[_ToolCall("c1", "write_file", _allow_args)]),
    _Msg(content="ok", tool_calls=None),
]))
agent_ok.messages.append({"role": "user", "content": "write outside"})
agent_ok._agent_turn()
check("allowed outside write DID create file", os.path.exists(outside_target))
ui.confirm = _orig_confirm


# ─────────────────────────── config ───────────────────────────
print("\n[4] config")
from pikicode.config import load_config, ConfigError

for k in ("PIKICODE_API_KEY", "PIKICODE_BASE_URL", "PIKICODE_MODEL", "PIKICODE_AUTO_APPROVE"):
    os.environ.pop(k, None)

try:
    load_config()
    check("missing key raises", False)
except ConfigError:
    check("missing key raises", True)

os.environ["PIKICODE_API_KEY"] = "gsk-test"
cfg = load_config()
check("defaults to Groq", "groq" in cfg.base_url and cfg.model == "openai/gpt-oss-120b")


# ─────────────────────────── /model and /learn ───────────────────────────
print("\n[5] /model and /learn")
import pikicode.memory as memory  # noqa: E402

# isolate memory in a temp file
memtmp = tempfile.mkdtemp()
memory.MEMORY_DIR = memtmp
memory.MEMORY_FILE = os.path.join(memtmp, "learned.md")

cfg2 = Config(api_key="fake", base_url="http://fake", model="model-a", auto_approve=True)
ag = Agent(cfg2, client=FakeClient([]))

# /model switches the model id (case preserved)
ag._handle_command("/model Llama-3.3-70B")
check("/model switches model", ag.config.model == "Llama-3.3-70B")
check("/model returns True (stay in loop)", ag._handle_command("/model") is True)

# /learn persists a lesson and injects it into the system prompt
ag._handle_command("/learn always use tabs, not spaces")
check("lesson written to file", "always use tabs" in memory.load_lessons())
check("lesson applied to current session",
      "always use tabs" in ag.messages[0]["content"])
check("lessons_for_prompt includes it", "always use tabs" in memory.lessons_for_prompt())

# a brand-new agent loads the saved lesson at startup
ag2 = Agent(cfg2, client=FakeClient([]))
check("new session remembers lesson", "always use tabs" in ag2.messages[0]["content"])

# /learn with no text just reports; doesn't crash
check("/learn without text is safe", ag._handle_command("/learn") is True)


# ─────────────────────────── Hermes-style commands ───────────────────────────
print("\n[6] Hermes-style commands")
cfg3 = Config(api_key="fake", base_url="https://api.groq.com/openai/v1",
              model="m", auto_approve=True)

a = Agent(cfg3, client=FakeClient([]))
ok_all = all(a._handle_command(c) is True
             for c in ("/help", "/tools", "/status", "/usage", "/model", "/personality"))
check("info commands stay in loop", ok_all)

a._handle_command("/verbose")
check("/verbose on", a.verbose is True)
a._handle_command("/verbose")
check("/verbose off", a.verbose is False)

before = a.auto_approve
a._handle_command("/yolo")
check("/yolo toggles auto", a.auto_approve != before)

a._handle_command("/personality technical")
check("/personality set", a.personality == "technical")
check("/personality in system prompt", "Personality" in a.messages[0]["content"])
a._handle_command("/personality default")
check("/personality default clears", a.personality is None)

a._handle_command("/title My Build")
check("/title set", a.title == "My Build")

# /undo removes the last exchange
au = Agent(cfg3, client=FakeClient([_Msg(content="hi", tool_calls=None)]))
au.messages.append({"role": "user", "content": "hello"})
au._agent_turn()
n_before = len(au.messages)
au._handle_command("/undo")
check("/undo removed exchange", len(au.messages) < n_before and au.messages[-1]["role"] == "system")

# /retry re-runs the last user turn
ar = Agent(cfg3, client=FakeClient([_Msg(content="first", tool_calls=None),
                                    _Msg(content="second", tool_calls=None)]))
ar.messages.append({"role": "user", "content": "do it"})
ar._agent_turn()
ar._handle_command("/retry")
check("/retry produced a new reply", ar.messages[-1]["content"] == "second")

# /new resets counters
a.usage = {"prompt": 10, "completion": 5}
a.title = "x"
a._handle_command("/new")
check("/new resets usage & title", a.usage["prompt"] == 0 and a.title is None)

# /compress collapses history into a summary
ac = Agent(cfg3, client=FakeClient([_Msg(content="SUMMARY TEXT", tool_calls=None)]))
ac.messages.append({"role": "user", "content": "stuff"})
ac.messages.append({"role": "assistant", "content": "reply"})
ac._handle_command("/compress")
check("/compress collapses history",
      len(ac.messages) == 2 and "SUMMARY TEXT" in ac.messages[1]["content"])

# /reload is safe even without the openai lib installed
os.environ["PIKICODE_API_KEY"] = "gsk-test"
check("/reload returns True", a._handle_command("/reload") is True)

# unknown command is handled gracefully
check("unknown command handled", a._handle_command("/nope") is True)


print(f"\nResult: {PASS} passed, {FAIL} failed")
sys.exit(1 if FAIL else 0)
