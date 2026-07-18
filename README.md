<div align="center">

# ⬡ PikiCode

**An AI coding agent that lives in your terminal.**

Read, write, and edit files, run commands, and search your codebase — all through
a plain conversation. Works with any OpenAI-compatible model, and ships with a
free one out of the box.

![Python](https://img.shields.io/badge/python-3.9%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)
![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey)

</div>

```
╭──────────────────────────────────────────────────────────╮
│                                                          │
│              █▀█ █ █▄▀ █ █▀▀ █▀█ █▀▄ █▀▀                  │
│              █▀▀ █ █░█ █ █▄▄ █▄█ █▄▀ ██▄                  │
│                                                          │
│      PikiCode  ·  AI coding agent for your terminal      │
╰──────────────────────────────────────────────────────────╯
        INSTAGRAM   P O W Y A . P E Z E S H K I A N

❯ create a hello-world flask app
● PikiCode
  Done — created app.py and requirements.txt.
  ⚒ write_file  app.py
    ↳ Wrote app.py (214 characters)
```

---

## ✨ Features

- **Talks and acts** — give it a task in plain language; it uses real tools to do it.
- **Six built-in tools** — read, write, and edit files, list directories, run shell
  commands, and search code.
- **Any model** — any OpenAI-compatible endpoint. Free [Groq](https://groq.com) model
  by default; switch to Xiaomi MiMo (or anything else) in one line.
- **Learns from mistakes** — correct it with `/learn` and it never repeats that
  mistake, across sessions.
- **Safe by design** — asks before running commands or touching files, and always
  asks before doing anything **outside your workspace**.
- **Lean** — pure-Python, two dependencies, fast startup.
- **17 commands** — sessions, models, token usage, personalities, and more.

---

## 🚀 Install

### Option A — download the app (no Python needed)

1. Grab **`pikicode.exe`** from the [Releases](../../releases) page.
2. Run it. On first launch it asks for a free API key and remembers it.

### Option B — from source

```bash
git clone https://github.com/<username>/pikicode.git
cd pikicode
pip install -r requirements.txt
python -m pikicode
```

Or install the `pikicode` command globally with [pipx](https://pipx.pypa.io):

```bash
pipx install .
```

---

## 🔑 Get a free API key

PikiCode defaults to **Groq**, which is free and needs no credit card:

1. Create a key at <https://console.groq.com/keys> (looks like `gsk_...`).
2. Copy `.env.example` to `.env` and put your key in `PIKICODE_API_KEY`
   — or just run PikiCode and paste the key when it asks.

---

## 💬 Usage

```
❯ show me the files here and explain each one
❯ write a script that converts CSVs to JSON, and save it
❯ debug this error: [paste the traceback]
```

### Commands

| Command             | Action |
|---------------------|--------|
| `/help`             | Show help |
| `/model [id]`       | Show or switch the AI model |
| `/tools`            | List the agent's tools |
| `/status`           | Session info (model, tokens, duration) |
| `/usage`            | Token usage this session |
| `/title <text>`     | Name the current session |
| `/personality [x]`  | Tone: default, concise, technical, pirate, kawaii |
| `/verbose`          | Toggle full tool output |
| `/auto` (`/yolo`)   | Toggle auto-approval of actions |
| `/learn <text>`     | Teach it a lesson so it stops repeating a mistake |
| `/compress`         | Summarize history to save tokens |
| `/retry`            | Redo the last turn |
| `/undo`             | Remove the last exchange |
| `/clear` (`/reset`) | Clear the conversation |
| `/new`              | Fresh session |
| `/reload`           | Reload settings from `.env` |
| `/exit` (`/quit`)   | Quit |

---

## ⚙️ Configuration

Set these in `.env` (or let the first-run setup handle it):

| Variable              | Default                              |
|-----------------------|--------------------------------------|
| `PIKICODE_API_KEY`    | *(required)*                         |
| `PIKICODE_BASE_URL`   | `https://api.groq.com/openai/v1`     |
| `PIKICODE_MODEL`      | `openai/gpt-oss-120b`                |
| `PIKICODE_AUTO_APPROVE` | `no`                               |

**Switch to Xiaomi MiMo** (or any provider) by changing three lines:

```env
PIKICODE_API_KEY=sk-xxxx
PIKICODE_BASE_URL=https://api.xiaomimimo.com/v1
PIKICODE_MODEL=mimo-v2.5-pro
```

### Customize behavior

Drop an `AGENTS.md` in any project — its contents are added to the agent's
instructions (e.g. *"always write comments"*, *"use FastAPI"*).

### Safety

PikiCode treats the folder it starts in as its **workspace**. Anything outside
it requires your explicit permission — even with `/auto` on.

---

## 🛠️ Build the .exe

A Windows `.exe` is built automatically by GitHub Actions
(`.github/workflows/build-exe.yml`):

```bash
git tag v1.0.0 && git push origin v1.0.0   # → builds & attaches pikicode.exe to a Release
```

Or build locally on Windows with `build.bat`, or:

```bash
pip install -r requirements.txt pyinstaller
pyinstaller --onefile --name pikicode run.py   # → dist/pikicode.exe
```

---

## 🧪 Tests

```bash
python test_pikicode.py
```

Runs the full tool + agent + command suite against a mock model — no API key needed.

---

## 📁 Project structure

```
pikicode/
├── pikicode/
│   ├── __main__.py   entry point + first-run setup
│   ├── config.py     settings & providers
│   ├── agent.py      the agent loop, tools, commands
│   ├── tools.py      file / shell / search tools
│   ├── memory.py     persistent "learned" memory
│   └── ui.py         terminal UI
├── run.py            PyInstaller entry
├── build.bat         local Windows build
├── .github/workflows/build-exe.yml
├── requirements.txt · pyproject.toml · test_pikicode.py
└── README.md · LICENSE · .gitignore · .env.example · AGENTS.md
```

---

## 📄 License

MIT — see [LICENSE](LICENSE).

<div align="center">

Built with ❤️ by [@powya.pezeshkian](https://instagram.com/powya.pezeshkian)

</div>
