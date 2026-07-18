"""Entry point for PikiCode — run with the `pikicode` command or the .exe."""

import sys

from . import config, ui
from .agent import Agent
from .config import ConfigError, load_config


def _first_run_setup():
    """Interactive setup when no API key is configured (great for the .exe)."""
    ui.info("Welcome to PikiCode! Let's set you up (takes 20 seconds).")
    print("Get a FREE API key here: https://console.groq.com/keys")
    print()
    try:
        key = input("Paste your API key: ").strip()
    except (EOFError, KeyboardInterrupt):
        return False
    if not key:
        ui.error("No key entered.")
        return False
    base_url = input(f"API base URL [{config.DEFAULT_BASE_URL}]: ").strip() or config.DEFAULT_BASE_URL
    model = input(f"Model [{config.DEFAULT_MODEL}]: ").strip() or config.DEFAULT_MODEL
    if config.save_user_config(key, base_url, model):
        ui.info(f"Saved to {config.USER_ENV_FILE}\n")
        return True
    ui.error("Could not save your settings.")
    return False


def main():
    try:
        cfg = load_config()
    except ConfigError as e:
        # if we're in a real terminal, offer an interactive setup instead of failing
        if sys.stdin.isatty():
            if not _first_run_setup():
                sys.exit(1)
            try:
                cfg = load_config()
            except ConfigError as e2:
                ui.error(str(e2))
                sys.exit(1)
        else:
            ui.error(str(e))
            sys.exit(1)

    agent = Agent(cfg)
    try:
        agent.run()
    except KeyboardInterrupt:
        print()
        ui.info("Bye! 👋")
        sys.exit(0)


if __name__ == "__main__":
    main()
