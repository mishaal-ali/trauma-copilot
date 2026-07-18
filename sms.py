"""Physician alert channel abstraction.

Priority: Telegram bot > Twilio SMS > simulated (UI phone panel).
Everything degrades gracefully — a channel error can never kill a live demo.

Telegram setup (free, no approval, works over wifi):
  1. In Telegram, message @BotFather -> /newbot -> get the bot token
  2. Put TELEGRAM_BOT_TOKEN=<token> in .env
  3. Open your new bot in Telegram and press Start (lets it message you)
  4. Restart the server. Replies like "Y MTP" in the bot chat confirm orders.
"""
import json
import os
import urllib.parse
import urllib.request

import envload  # noqa: F401  (loads .env into os.environ)

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_READY = bool(TELEGRAM_TOKEN)
TWILIO_READY = all(os.environ.get(k) for k in
                   ("TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_FROM", "PHYSICIAN_PHONE"))

_chat_id = os.environ.get("TELEGRAM_CHAT_ID") or None
_update_offset = 0


def _tg(method: str, **params) -> dict:
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/{method}"
    try:
        import requests  # bundles CA certs; macOS system Python often lacks them
        return requests.post(url, data=params, timeout=10).json()
    except ImportError:
        data = urllib.parse.urlencode(params).encode()
        with urllib.request.urlopen(url, data=data, timeout=10) as r:
            return json.load(r)


def bot_status() -> dict:
    """Validate the token and report the bot's username. Never raises."""
    if not TELEGRAM_READY:
        return {"ok": False, "error": "no token"}
    try:
        me = _tg("getMe")
        if not me.get("ok"):
            return {"ok": False, "error": f"token rejected: {me.get('description', 'unknown')}"}
        return {"ok": True, "username": me["result"].get("username")}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}


def _discover_chat_id():
    """Find the chat of whoever messaged the bot (the physician pressing Start)."""
    global _chat_id, _update_offset
    if _chat_id:
        return _chat_id
    res = _tg("getUpdates")
    if not res.get("ok"):
        raise RuntimeError(f"Telegram API error: {res.get('description', res)}")
    for u in res.get("result", []):
        _update_offset = max(_update_offset, u["update_id"] + 1)
        chat = (u.get("message") or {}).get("chat")
        if chat:
            _remember_chat(chat["id"])
    return _chat_id


def _remember_chat(chat_id):
    """Cache chat id in memory AND persist to .env so restarts keep it."""
    global _chat_id
    if _chat_id or chat_id is None:
        return
    _chat_id = chat_id
    try:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
        with open(path) as f:
            content = f.read()
        if "TELEGRAM_CHAT_ID=" not in content:
            with open(path, "a") as f:
                f.write(f"\nTELEGRAM_CHAT_ID={chat_id}\n")
    except OSError:
        pass


def poll_replies() -> list[str]:
    """New inbound Telegram texts since last poll. Never raises.
    Also learns the physician's chat id from ANY message it reads —
    otherwise a non-'Y' message would be consumed and lost forever."""
    global _update_offset
    if not TELEGRAM_READY:
        return []
    try:
        res = _tg("getUpdates", offset=_update_offset)
        out = []
        for u in res.get("result", []):
            _update_offset = max(_update_offset, u["update_id"] + 1)
            msg = u.get("message") or {}
            if msg.get("chat"):
                _remember_chat(msg["chat"]["id"])
            if msg.get("text"):
                out.append(msg["text"])
        return out
    except Exception:  # noqa: BLE001
        return []


def send_sms(body: str) -> dict:
    """Send alert to the physician. Returns a descriptor; UI shows it either way."""
    if TELEGRAM_READY:
        try:
            chat = _discover_chat_id()
            if chat is None:
                st = bot_status()
                who = f"@{st['username']}" if st.get("ok") else st.get("error", "?")
                return {"mode": "simulated", "body": body,
                        "channel_error": f"Telegram: no chat yet — bot is {who}; send it any message, then rerun"}
            _tg("sendMessage", chat_id=chat, text=body)
            return {"mode": "telegram", "body": body}
        except Exception as e:  # noqa: BLE001
            return {"mode": "simulated", "body": body,
                    "channel_error": f"Telegram {type(e).__name__}: {e}"}
    if TWILIO_READY:
        try:
            from twilio.rest import Client
            c = Client(os.environ["TWILIO_ACCOUNT_SID"], os.environ["TWILIO_AUTH_TOKEN"])
            msg = c.messages.create(
                body=body, from_=os.environ["TWILIO_FROM"], to=os.environ["PHYSICIAN_PHONE"])
            return {"mode": "twilio", "sid": msg.sid, "body": body}
        except Exception as e:  # noqa: BLE001
            return {"mode": "simulated", "body": body,
                    "channel_error": f"Twilio {type(e).__name__}: {e}"}
    return {"mode": "simulated", "body": body}


def send_document(path: str, caption: str = "") -> dict:
    """Send a file (e.g. the handoff PDF) to the physician's Telegram chat."""
    if not TELEGRAM_READY:
        return {"mode": "simulated"}
    try:
        import requests
        chat = _discover_chat_id()
        if chat is None:
            return {"mode": "simulated", "channel_error": "Telegram: no chat"}
        with open(path, "rb") as f:
            r = requests.post(
                f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendDocument",
                data={"chat_id": chat, "caption": caption},
                files={"document": ("trauma_handoff.pdf", f, "application/pdf")},
                timeout=30)
        return {"mode": "telegram", "ok": r.json().get("ok", False)}
    except Exception as e:  # noqa: BLE001
        return {"mode": "simulated", "channel_error": f"Telegram {type(e).__name__}: {e}"}


def place_call(recipient: str, script: str) -> dict:
    """Simulated voice call (rendered as a call card in the UI)."""
    return {"mode": "simulated", "recipient": recipient, "script": script}
