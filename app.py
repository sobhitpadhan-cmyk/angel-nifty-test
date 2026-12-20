#!/usr/bin/env python3
"""Angel One SmartAPI Nifty 50 price test — data only, no orders.

Reads credentials from environment variables (set by the owner in the
Render dashboard). Never prints or displays secret values.
Stdlib only.
"""
import base64
import hashlib
import hmac
import html
import json
import os
import struct
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ENV_NAMES = ("ANGEL_API_KEY", "ANGEL_CLIENT_CODE", "ANGEL_PIN", "ANGEL_TOTP_SECRET")
API_BASE = "https://apiconnect.angelone.in"
NIFTY_TOKEN = "99926000"  # Nifty 50 index token on NSE

_token_cache = {"jwt": None, "expires_at": 0}


def totp_now(secret_b32: str) -> str:
    secret = secret_b32.strip().replace(" ", "").upper()
    pad = "=" * ((8 - len(secret) % 8) % 8)
    key = base64.b32decode(secret + pad)
    counter = int(time.time()) // 30
    msg = struct.pack(">Q", counter)
    digest = hmac.new(key, msg, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code = struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF
    return f"{code % 1_000_000:06d}"


def base_headers(api_key: str) -> dict:
    return {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "X-UserType": "USER",
        "X-SourceID": "WEB",
        "X-ClientLocalIP": "127.0.0.1",
        "X-ClientPublicIP": "127.0.0.1",
        "X-MACAddress": "00:00:00:00:00:00",
        "X-PrivateKey": api_key,
    }


def post_json(path: str, headers: dict, payload: dict) -> dict:
    data = json.dumps(payload).encode()
    req = urllib.request.Request(API_BASE + path, data=data, method="POST", headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        try:
            return json.loads(exc.read().decode())
        except Exception:
            return {"status": False, "message": f"HTTP {exc.code} {exc.reason}"}
    except Exception as exc:  # network etc.
        return {"status": False, "message": f"Network error: {exc}"}


def login(env: dict) -> tuple:
    """Return (jwt, error_message)."""
    now = time.time()
    if _token_cache["jwt"] and now < _token_cache["expires_at"]:
        return _token_cache["jwt"], None
    try:
        code = totp_now(env["ANGEL_TOTP_SECRET"])
    except Exception:
        return None, "TOTP secret galat lag raha hai (base32 key check karo)."
    body = post_json(
        "/rest/auth/angelbroking/user/v1/loginByPassword",
        base_headers(env["ANGEL_API_KEY"]),
        {"clientcode": env["ANGEL_CLIENT_CODE"], "password": env["ANGEL_PIN"], "totp": code},
    )
    if body.get("status") and body.get("data", {}).get("jwtToken"):
        jwt = body["data"]["jwtToken"]
        _token_cache["jwt"] = jwt
        _token_cache["expires_at"] = now + 6 * 3600  # refresh well before daily expiry
        return jwt, None
    return None, body.get("message") or "Login fail ho gaya."


def fetch_nifty(env: dict) -> tuple:
    """Return (price, error_message)."""
    jwt, err = login(env)
    if err:
        return None, f"Login error: {err}"
    headers = base_headers(env["ANGEL_API_KEY"])
    headers["Authorization"] = f"Bearer {jwt}"
    body = post_json(
        "/rest/secure/angelbroking/market/v1/quote/",
        headers,
        {"mode": "LTP", "exchangeTokens": {"NSE": [NIFTY_TOKEN]}},
    )
    if body.get("status"):
        fetched = (body.get("data") or {}).get("fetched") or []
        if fetched and fetched[0].get("ltp") is not None:
            return fetched[0]["ltp"], None
        return None, "Price data khaali aaya. Market band ho sakta hai ya token galat hai."
    # Token may have expired; clear cache so next refresh re-logins.
    _token_cache["jwt"] = None
    _token_cache["expires_at"] = 0
    return None, body.get("message") or "Quote API se error aaya."


def page(title: str, inner: str) -> bytes:
    doc = f"""<!doctype html>
<html lang="hi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<style>
body{{font-family:system-ui,sans-serif;background:#0f172a;color:#e2e8f0;
display:flex;min-height:100vh;align-items:center;justify-content:center;margin:0;padding:16px;box-sizing:border-box}}
.card{{background:#1e293b;border-radius:16px;padding:28px;max-width:480px;width:100%;text-align:center}}
.price{{font-size:48px;font-weight:700;color:#4ade80;margin:12px 0}}
.err{{color:#f87171}} .muted{{color:#94a3b8;font-size:14px}}
code{{background:#334155;padding:2px 8px;border-radius:6px}}
ul{{text-align:left;line-height:1.9}}
a{{color:#38bdf8}}
</style></head><body><div class="card">{inner}</div></body></html>"""
    return doc.encode()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # keep logs clean, no request details
        pass

    def do_GET(self):
        if self.path == "/health":
            body = b"ok"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        env = {name: (os.environ.get(name) or "").strip() for name in ENV_NAMES}
        missing = [name for name in ENV_NAMES if not env[name]]
        ist = datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%d %b %Y, %I:%M:%S %p IST")

        if missing:
            items = "".join(f"<li><code>{html.escape(n)}</code></li>" for n in missing)
            inner = f"""<h2>Angel One Nifty Test</h2>
<p>Abhi ye settings Render dashboard me dalni baki hain:</p>
<ul>{items}</ul>
<p class="muted">Dashboard &rarr; ye service &rarr; Environment &rarr; Add Environment Variable.
Values dalne ke baad page refresh karo.</p>
<p class="muted">{ist}</p>"""
            body = page("Angel One Nifty Test", inner)
        else:
            price, err = fetch_nifty(env)
            if err:
                inner = f"""<h2>Angel One Nifty Test</h2>
<p class="err">Kuch gadbad hui:</p>
<p>{html.escape(str(err))}</p>
<p class="muted">API key, client code, PIN aur TOTP secret check karke page refresh karo.</p>
<p class="muted">{ist}</p>"""
            else:
                inner = f"""<h2>Nifty 50</h2>
<div class="price">{html.escape(f'{float(price):,.2f}')}</div>
<p>Angel One API sahi chal raha hai. ✅</p>
<p class="muted">Last check: {ist}<br>Refresh karne par naya price aayega.</p>"""
            body = page("Nifty 50 — Angel One Test", inner)

        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "10000"))
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
