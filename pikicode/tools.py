"""Agent tools: file operations, shell execution, and search.

Each tool is a Python function that takes arguments and returns a string
(result or error). Errors are returned as text instead of raised, so the
model can self-correct and the program never crashes.
"""

import os
import re
import subprocess

MAX_OUTPUT = 20000  # cap on each tool's output (to control context size)

# tools that require user confirmation before running
DANGEROUS = {"run_shell", "write_file", "edit_file"}


# ─────────────────── workspace boundary detection ───────────────────
# Any action that touches a path outside the workspace needs the user's
# explicit permission. These helpers figure out whether a tool call would
# reach outside the workspace directory.

def is_within_workspace(path: str, workspace: str) -> bool:
    """True if `path` resolves to a location inside `workspace`."""
    try:
        ap = os.path.realpath(os.path.abspath(os.path.expanduser(path)))
        wp = os.path.realpath(os.path.abspath(workspace))
        return os.path.commonpath([ap, wp]) == wp
    except ValueError:
        # different drives on Windows, or invalid path -> treat as outside
        return False


# match: "quoted", 'quoted', C:\drive\paths, ~/home paths, /unix/paths
_PATH_RE = re.compile(
    r'"([^"]+)"|\'([^\']+)\'|([A-Za-z]:[\\/][^\s"\']*)|(~[\\/][^\s"\']*)|(?<![\w])(/[^\s"\']+)'
)


def extract_paths_from_command(command: str) -> list:
    """Best-effort extraction of path-like tokens from a shell command."""
    found = []
    for m in _PATH_RE.finditer(command or ""):
        token = next(g for g in m.groups() if g is not None)
        if "/" in token or "\\" in token or re.match(r"^[A-Za-z]:", token):
            found.append(token)
    return found


def outside_workspace_targets(name: str, args: dict, workspace: str) -> list:
    """Return the list of paths a tool call would reach OUTSIDE the workspace."""
    candidates = []
    if name in ("read_file", "write_file", "edit_file"):
        if args.get("path"):
            candidates.append(args["path"])
    elif name in ("list_dir", "search"):
        candidates.append(args.get("path", "."))
    elif name == "run_shell":
        candidates.extend(extract_paths_from_command(args.get("command", "")))

    outside = []
    for c in candidates:
        if c and not is_within_workspace(c, workspace):
            outside.append(c)
    return outside


def _truncate(text: str) -> str:
    if len(text) > MAX_OUTPUT:
        return text[:MAX_OUTPUT] + f"\n... [output truncated; {len(text) - MAX_OUTPUT} more characters]"
    return text


def _safe_path(path: str) -> str:
    return os.path.abspath(os.path.expanduser(path))


# ─────────────────────────── tool implementations ───────────────────────────

def read_file(path: str) -> str:
    p = _safe_path(path)
    if not os.path.exists(p):
        return f"Error: file not found: {path}"
    if os.path.isdir(p):
        return f"Error: this is a directory, not a file: {path}"
    try:
        with open(p, "r", encoding="utf-8", errors="replace") as f:
            content = f.read()
    except Exception as e:
        return f"Error reading file: {e}"
    if content == "":
        return "(file is empty)"
    lines = content.splitlines()
    numbered = "\n".join(f"{i+1:>4} | {ln}" for i, ln in enumerate(lines))
    return _truncate(numbered)


def write_file(path: str, content: str) -> str:
    p = _safe_path(path)
    try:
        parent = os.path.dirname(p)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(content)
    except Exception as e:
        return f"Error writing file: {e}"
    return f"Wrote {path} ({len(content)} characters)"


def edit_file(path: str, old_text: str, new_text: str) -> str:
    p = _safe_path(path)
    if not os.path.exists(p):
        return f"Error: file not found: {path}"
    try:
        with open(p, "r", encoding="utf-8") as f:
            content = f.read()
    except Exception as e:
        return f"Error reading file: {e}"
    count = content.count(old_text)
    if count == 0:
        return "Error: the text to replace was not found. Make sure it matches the file exactly."
    if count > 1:
        return (f"Error: the text to replace appears {count} times. "
                "Include more surrounding context so it is unique.")
    new_content = content.replace(old_text, new_text)
    try:
        with open(p, "w", encoding="utf-8") as f:
            f.write(new_content)
    except Exception as e:
        return f"Error writing file: {e}"
    return f"Edited {path}"


def list_dir(path: str = ".") -> str:
    p = _safe_path(path)
    if not os.path.exists(p):
        return f"Error: path not found: {path}"
    if not os.path.isdir(p):
        return f"Error: not a directory: {path}"
    try:
        entries = sorted(os.listdir(p))
    except Exception as e:
        return f"Error reading directory: {e}"
    if not entries:
        return "(directory is empty)"
    lines = []
    for name in entries:
        full = os.path.join(p, name)
        if os.path.isdir(full):
            lines.append(f"[dir]  {name}/")
        else:
            try:
                size = os.path.getsize(full)
            except OSError:
                size = 0
            lines.append(f"[file] {name}  ({size} bytes)")
    return _truncate("\n".join(lines))


def run_shell(command: str) -> str:
    try:
        result = subprocess.run(
            command, shell=True, capture_output=True, text=True, timeout=120,
        )
    except subprocess.TimeoutExpired:
        return "Error: command timed out after 120 seconds."
    except Exception as e:
        return f"Error running command: {e}"
    out = result.stdout or ""
    err = result.stderr or ""
    parts = [f"(exit code: {result.returncode})"]
    if out:
        parts.append("── stdout ──\n" + out)
    if err:
        parts.append("── stderr ──\n" + err)
    if not out and not err:
        parts.append("(no output)")
    return _truncate("\n".join(parts))


def search(pattern: str, path: str = ".") -> str:
    """Search text across files. Uses ripgrep if available, otherwise pure Python."""
    p = _safe_path(path)
    try:
        result = subprocess.run(
            ["rg", "--line-number", "--no-heading", "--color=never", pattern, p],
            capture_output=True, text=True, timeout=60,
        )
        if result.returncode in (0, 1):
            out = result.stdout.strip()
            return _truncate(out) if out else "No matches found."
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass

    matches = []
    skip_dirs = {".git", "node_modules", "__pycache__", ".venv", "venv"}
    for root, dirs, files in os.walk(p):
        dirs[:] = [d for d in dirs if d not in skip_dirs]
        for fn in files:
            fp = os.path.join(root, fn)
            try:
                with open(fp, "r", encoding="utf-8", errors="ignore") as f:
                    for i, line in enumerate(f, 1):
                        if pattern in line:
                            rel = os.path.relpath(fp, os.getcwd())
                            matches.append(f"{rel}:{i}: {line.rstrip()}")
                            if len(matches) >= 200:
                                return _truncate("\n".join(matches) + "\n... [more matches exist]")
            except Exception:
                continue
    return _truncate("\n".join(matches)) if matches else "No matches found."


# ─────────────────────────── dispatch table ───────────────────────────

_IMPL = {
    "read_file": read_file,
    "write_file": write_file,
    "edit_file": edit_file,
    "list_dir": list_dir,
    "run_shell": run_shell,
    "search": search,
}


def execute(name: str, args: dict) -> str:
    fn = _IMPL.get(name)
    if fn is None:
        return f"Error: unknown tool: {name}"
    try:
        return fn(**args)
    except TypeError as e:
        return f"Error: invalid arguments for {name}: {e}"
    except Exception as e:
        return f"Unexpected error in {name}: {e}"


def summarize_call(name: str, args: dict) -> str:
    if name == "run_shell":
        return args.get("command", "")
    if name in ("read_file", "write_file", "edit_file"):
        return args.get("path", "")
    if name == "list_dir":
        return args.get("path", ".")
    if name == "search":
        return f'"{args.get("pattern", "")}" in {args.get("path", ".")}'
    return str(args)


# OpenAI-style function/tool schema
SCHEMA = [
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read a text file's contents (with line numbers).",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string", "description": "File path"}},
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Create or fully overwrite a file. Parent directories are created as needed.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "File path"},
                    "content": {"type": "string", "description": "Full file content"},
                },
                "required": ["path", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "edit_file",
            "description": "Replace a unique snippet of text in a file with new text.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "File path"},
                    "old_text": {"type": "string", "description": "Exact text to replace (must be unique)"},
                    "new_text": {"type": "string", "description": "Replacement text"},
                },
                "required": ["path", "old_text", "new_text"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_dir",
            "description": "List the files and subdirectories in a directory.",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string", "description": "Directory path (default: current)"}},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_shell",
            "description": "Run a shell (bash) command and return its output.",
            "parameters": {
                "type": "object",
                "properties": {"command": {"type": "string", "description": "The command to run"}},
                "required": ["command"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search",
            "description": "Recursively search for text within files in a directory.",
            "parameters": {
                "type": "object",
                "properties": {
                    "pattern": {"type": "string", "description": "Text to find"},
                    "path": {"type": "string", "description": "Directory to search (default: current)"},
                },
                "required": ["pattern"],
            },
        },
    },
]
