"""Minimal .env loader (stdlib only, no python-dotenv dependency).

Loads KEY=VALUE lines from .env next to this file into os.environ.
Existing environment variables win. Imported for side effect by app/llm/sms.
"""
import os

_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
try:
    with open(_path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, val = line.partition("=")
            val = val.split("#")[0].strip().strip('"').strip("'")
            if val:
                os.environ.setdefault(key.strip(), val)
except FileNotFoundError:
    pass
