"""Configuração lida do ambiente a cada chamada (facilita testes)."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_SECRET = "secret-santa-dev-key"


def data_dir():
    return Path(os.environ.get("DATA_DIR") or (BASE_DIR / "data"))


def profile_dir():
    return data_dir() / "whatsapp_profile"


def debug_dir():
    return data_dir() / "debug"


def delay_range():
    lo = float(os.environ.get("DISPATCH_DELAY_MIN", "40"))
    hi = float(os.environ.get("DISPATCH_DELAY_MAX", "240"))
    if hi < lo:
        lo, hi = hi, lo
    return lo, hi


def auth_wait_seconds():
    return int(os.environ.get("WHATSAPP_AUTH_WAIT", "180"))


def max_consecutive_failures():
    return int(os.environ.get("DISPATCH_MAX_FAILURES", "3"))


def admin_credentials():
    return (
        os.environ.get("ADMIN_USER", "admin"),
        os.environ.get("ADMIN_PASSWORD", "admin"),
    )


def secret_key():
    return os.environ.get("SECRET_KEY", DEFAULT_SECRET)


def is_production():
    return os.environ.get("APP_ENV", "development").lower() == "production"


def novnc_port():
    return os.environ.get("NOVNC_PORT", "6080")


def vnc_password():
    return os.environ.get("VNC_PASSWORD", "")


def delete_after_send():
    return os.environ.get("DELETE_AFTER_SEND", "1") == "1"
