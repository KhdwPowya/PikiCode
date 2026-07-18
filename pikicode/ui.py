"""Terminal UI for PikiCode — an opencode-style look built with pure ANSI
(no heavy dependencies, so it stays fast and portable).

Palette: black background + orange accents.
"""

import shutil
import sys
import textwrap

_COLOR = sys.stdout.isatty()

# ── theme: black & orange ──────────────────────────────────────────────
ACCENT = "38;5;208"    # orange (primary accent)
ACCENT2 = "38;5;214"   # lighter orange / amber
TOOL = "38;5;208"      # orange for tool actions
MUTED = "38;5;244"     # grey
OK = "38;5;114"        # green
WARN = "38;5;214"      # amber
ERR = "38;5;203"       # red

# Instagram handle shown in the banner corner
IG_HANDLE = "powya.pezeshkian"


def _c(code: str, text: str) -> str:
    if not _COLOR:
        return text
    return f"\033[{code}m{text}\033[0m"


def accent(t):  return _c(ACCENT, t)
def accent2(t): return _c(ACCENT2, t)
def muted(t):   return _c(MUTED, t)
def bold(t):    return _c("1", t)


def _width() -> int:
    return min(shutil.get_terminal_size((80, 24)).columns, 76)


# ── startup banner ─────────────────────────────────────────────────────
_LOGO = [
    "█▀█ █ █▄▀ █ █▀▀ █▀█ █▀▄ █▀▀",
    "█▀▀ █ █░█ █ █▄▄ █▄█ █▄▀ ██▄",
]


def banner(version: str, model: str, base_url: str, cwd: str):
    w = _width()
    inner = w - 4  # visible content width between "│ " and " │"
    top = "╭" + "─" * (w - 2) + "╮"
    bot = "╰" + "─" * (w - 2) + "╯"

    def empty():
        print(accent("│ ") + " " * inner + accent(" │"))

    def centered(text, color):
        vis = len(text)
        left = max((inner - vis) // 2, 0)
        right = inner - vis - left
        print(accent("│ ") + " " * left + color(text) + " " * right + accent(" │"))

    def right(text, color):
        vis = len(text)
        pad = max(inner - vis, 0)
        print(accent("│ ") + " " * pad + color(text) + accent(" │"))

    print(accent(top))
    empty()
    for line in _LOGO:
        centered(line, lambda s: accent(bold(s)))
    empty()
    centered(f"PikiCode v{version}  ·  AI coding agent for your terminal", muted)
    empty()
    print(accent(bot))

    # big, eye-catching Instagram band (orange highlight, spaced letters)
    ig_band()

    # session info (below the box)
    print(muted("  model  ") + accent2(model))
    print(muted("  host   ") + muted(base_url))
    print(muted("  cwd    ") + muted(_shorten(cwd, w - 10)))
    print(muted("  tips   ") + muted("ask me to build, edit, run or explain code"))
    print(muted("         /help  /clear  /auto  /exit"))
    print()


def ig_band():
    """A full-width orange highlight band showing the Instagram handle, big."""
    w = _width()
    spaced = " ".join(IG_HANDLE.upper())          # letter-spaced = looks bigger
    label = f"INSTAGRAM   {spaced}"
    if len(label) > w:
        label = f"INSTAGRAM   {IG_HANDLE}"
    if len(label) > w:
        label = IG_HANDLE
    left = max((w - len(label)) // 2, 0)
    content = " " * left + label + " " * (w - len(label) - left)
    content = content[:w]
    if _COLOR:
        # black bold text on an orange background
        print(f"\033[48;5;208;38;5;16;1m{content}\033[0m")
    else:
        print(content)
    print()


def _shorten(path: str, maxlen: int) -> str:
    if len(path) <= maxlen:
        return path
    return "…" + path[-(maxlen - 1):]


# ── conversation rendering ─────────────────────────────────────────────
def user_prompt() -> str:
    try:
        return input(accent(bold("❯ ")))
    except EOFError:
        return "/exit"


def assistant(text: str):
    if not text:
        return
    w = _width()
    print(accent(bold("●")) + " " + accent2(bold("PikiCode")))
    for para in text.split("\n"):
        if para.strip() == "":
            print()
            continue
        for line in textwrap.wrap(para, width=w - 2) or [""]:
            print("  " + line)


def tool_run(name: str, summary: str):
    line = _c(TOOL, f"  ⚒ {name}")
    if summary:
        line += muted("  " + _truncate_inline(summary, _width() - 8 - len(name)))
    print(line)


def tool_result(summary: str):
    print(muted("    ↳ " + _truncate_inline(summary, _width() - 6)))


def tool_result_full(result: str, max_lines: int = 40):
    """Print the full tool output (used in /verbose mode)."""
    lines = (result or "(no output)").splitlines() or ["(no output)"]
    for line in lines[:max_lines]:
        print(muted("    │ " + line))
    if len(lines) > max_lines:
        print(muted(f"    │ ... ({len(lines) - max_lines} more lines)"))


def _truncate_inline(s: str, n: int) -> str:
    s = s.replace("\n", " ")
    n = max(n, 10)
    return s if len(s) <= n else s[: n - 1] + "…"


def outside_warning(paths):
    print(_c(WARN, "  ⚠ This action reaches OUTSIDE your workspace:"))
    for p in paths:
        print(_c(WARN, f"      {p}"))


def info(text: str):
    print(accent2(text))


def error(text: str):
    print(_c(ERR, "✗ " + text))


def confirm(question: str) -> bool:
    try:
        ans = input(_c(WARN, f"  {question} ") + muted("[y/N] ")).strip().lower()
    except EOFError:
        return False
    return ans in ("y", "yes")
