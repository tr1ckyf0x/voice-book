"""Private settings of this machine: ~/.config/voice-book/config (KEY=value), environment variables win."""
import os

DIR = os.path.expanduser("~/.config/voice-book")


def setting(key, default=None):
    if key in os.environ: return os.environ[key]
    if os.path.exists(f"{DIR}/config"):
        for line in open(f"{DIR}/config", encoding="utf-8"):
            name, eq, value = line.strip().partition("=")
            if eq and name == key: return value
    return default
