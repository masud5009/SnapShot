"""
Upload client for SnapShot.

API CONTRACT (implement this on the Laravel side)
-------------------------------------------------
POST  <upload_url>
Headers:
    X-Client-Id    random id generated once per install (use it for rate limiting)
    X-SnapShot-Key optional shared key (only sent if configured)
    User-Agent     SnapShot/<version>
Body: multipart/form-data, one field named "image" containing a PNG file

Success (HTTP 200 or 201), JSON:   {"url": "https://your-domain.com/s/Xk29aB"}
Error   (HTTP 4xx / 5xx), JSON:    {"message": "human readable reason"}

CONFIGURATION
-------------
Until the API exists, leave DEFAULT_UPLOAD_URL empty: the Upload button then
shows a friendly "coming soon" message and everything else keeps working.
When the API is ready, put its URL in DEFAULT_UPLOAD_URL and rebuild.
For testing without rebuilding, create  %APPDATA%\\SnapShot\\config.json :
    {"upload_url": "https://your-domain.com/api/snapshot/upload", "api_key": ""}
"""
import http.client
import json
import os
import ssl
import threading
import urllib.parse
import uuid

APP_VERSION = "1.0.1"
DEFAULT_UPLOAD_URL = ""      # <- set this when your Laravel API is live
DEFAULT_API_KEY = ""         # optional
TIMEOUT = 30
CHUNK_SIZE = 32768


class UploadError(Exception):
    pass


class UploadCancelled(Exception):
    pass


def _config_path():
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    return os.path.join(base, "SnapShot", "config.json")


def _read_file():
    try:
        with open(_config_path(), encoding="utf-8-sig") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _save_client_id(client_id):
    data = _read_file()
    data["client_id"] = client_id
    try:
        os.makedirs(os.path.dirname(_config_path()), exist_ok=True)
        with open(_config_path(), "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except OSError:
        pass


def load_config():
    cfg = {"upload_url": DEFAULT_UPLOAD_URL, "api_key": DEFAULT_API_KEY, "client_id": ""}
    data = _read_file()
    for key in cfg:
        val = data.get(key)
        if isinstance(val, str) and val.strip():
            cfg[key] = val.strip()
    if not cfg["client_id"]:
        cfg["client_id"] = uuid.uuid4().hex
        _save_client_id(cfg["client_id"])
    return cfg


def is_configured():
    return bool(load_config()["upload_url"])


def _message_from(raw, default):
    try:
        msg = json.loads(raw.decode("utf-8", "replace")).get("message")
        if isinstance(msg, str) and msg.strip():
            return msg.strip()
    except (ValueError, AttributeError):
        pass
    return default


def _send_multipart(
    url: str,
    body: bytes,
    headers: dict[str, str],
    cancel_event: threading.Event | None = None,
    progress_cb=None,
) -> tuple[int, bytes]:
    parsed = urllib.parse.urlsplit(url)
    scheme = parsed.scheme.lower()
    if scheme not in ("http", "https") or not parsed.netloc:
        raise UploadError("Invalid upload URL.")

    path = parsed.path or "/"
    if parsed.query:
        path = f"{path}?{parsed.query}"

    if scheme == "https":
        conn = http.client.HTTPSConnection(
            parsed.hostname,
            parsed.port or 443,
            timeout=TIMEOUT,
            context=ssl.create_default_context(),
        )
    else:
        conn = http.client.HTTPConnection(
            parsed.hostname,
            parsed.port or 80,
            timeout=TIMEOUT,
        )

    try:
        if cancel_event and cancel_event.is_set():
            raise UploadCancelled()

        conn.putrequest("POST", path)
        for k, v in headers.items():
            conn.putheader(k, v)
        conn.putheader("Content-Length", str(len(body)))
        conn.endheaders()

        total = len(body)
        sent = 0
        while sent < total:
            if cancel_event and cancel_event.is_set():
                raise UploadCancelled()
            end = min(sent + CHUNK_SIZE, total)
            conn.send(body[sent:end])
            sent = end
            if progress_cb:
                pct = min(90, int((sent / total) * 90)) if total else 90
                progress_cb(pct)

        if cancel_event and cancel_event.is_set():
            raise UploadCancelled()

        resp = conn.getresponse()
        payload = resp.read()
        if cancel_event and cancel_event.is_set():
            raise UploadCancelled()
        return resp.status, payload
    except UploadCancelled:
        raise
    except (http.client.HTTPException, ssl.SSLError, TimeoutError, OSError):
        if cancel_event and cancel_event.is_set():
            raise UploadCancelled() from None
        raise UploadError("Could not reach the server. Check your internet connection.") from None
    finally:
        try:
            conn.close()
        except OSError:
            pass


def upload_png(
    data: bytes,
    cancel_event: threading.Event | None = None,
    progress_cb=None,
) -> str:
    """Upload PNG bytes, return the share link. Raises UploadError or UploadCancelled."""
    cfg = load_config()
    url = cfg["upload_url"]
    if not url:
        raise UploadError("Upload is not set up yet.")

    boundary = "----SnapShot" + uuid.uuid4().hex
    head = (f"--{boundary}\r\n"
            'Content-Disposition: form-data; name="image"; filename="screenshot.png"\r\n'
            "Content-Type: image/png\r\n\r\n").encode()
    tail = f"\r\n--{boundary}--\r\n".encode()
    body = head + data + tail

    headers = {
        "Content-Type": f"multipart/form-data; boundary={boundary}",
        "Accept": "application/json",
        "User-Agent": f"SnapShot/{APP_VERSION}",
        "X-Client-Id": cfg["client_id"],
    }
    if cfg["api_key"]:
        headers["X-SnapShot-Key"] = cfg["api_key"]

    status, payload = _send_multipart(url, body, headers, cancel_event, progress_cb)
    if status in (307, 308):
        # Not expected for direct API endpoints; surface clean error if unfollowed
        raise UploadError(f"Server redirected request ({status}).")
    if status >= 400:
        raise UploadError(_message_from(payload, f"Server error ({status})."))

    if progress_cb:
        progress_cb(100)

    try:
        link = json.loads(payload.decode("utf-8", "replace")).get("url", "")
    except (ValueError, AttributeError):
        link = ""
    if not (isinstance(link, str) and link.startswith(("http://", "https://"))):
        raise UploadError("The server did not return a valid link.")
    return link
