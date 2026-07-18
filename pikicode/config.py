"""Load configuration from a .env file or environment variables."""

import os
from dataclasses import dataclass

try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv(*args, **kwargs):
        return False


DEFAULT_BASE_URL = "https://api.groq.com/openai/v1"
DEFAULT_MODEL = "openai/gpt-oss-120b"

# where a distributed .exe stores the user's key on first run
USER_CONFIG_DIR = os.path.join(os.path.expanduser("~"), ".pikicode")
USER_ENV_FILE = os.path.join(USER_CONFIG_DIR, ".env")


@dataclass
class Config:
    api_key: str
    base_url: str
    model: str
    auto_approve: bool


class ConfigError(Exception):
    pass


def save_user_config(api_key: str, base_url: str, model: str) -> bool:
    """Save the key/endpoint/model to the user's home config (used by the .exe)."""
    try:
        os.makedirs(USER_CONFIG_DIR, exist_ok=True)
        with open(USER_ENV_FILE, "w", encoding="utf-8") as f:
            f.write(f"PIKICODE_API_KEY={api_key}\n")
            f.write(f"PIKICODE_BASE_URL={base_url}\n")
            f.write(f"PIKICODE_MODEL={model}\n")
        return True
    except Exception:
        return False


def load_config() -> Config:
    load_dotenv(dotenv_path=os.path.join(os.getcwd(), ".env"))
    load_dotenv(dotenv_path=USER_ENV_FILE)  # key saved by a previous first-run setup
    load_dotenv()  # also pick up a .env elsewhere, without overriding

    api_key = os.getenv("PIKICODE_API_KEY", "").strip()
    base_url = os.getenv("PIKICODE_BASE_URL", DEFAULT_BASE_URL).strip() or DEFAULT_BASE_URL
    model = os.getenv("PIKICODE_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
    auto = os.getenv("PIKICODE_AUTO_APPROVE", "no").strip().lower() in ("yes", "y", "true", "1")

    if not api_key or api_key.lower().startswith("your"):
        raise ConfigError(
            "No API key configured.\n"
            "  1) Copy the example env file:   cp .env.example .env\n"
            "  2) Get a free key at            https://console.groq.com/keys\n"
            "  3) Put it in PIKICODE_API_KEY inside .env"
        )

    return Config(api_key=api_key, base_url=base_url, model=model, auto_approve=auto)
