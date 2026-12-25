import json
import os
import re
import subprocess
import threading
import time
from typing import Any, Dict, List

# On a computer: OAuth 2.0 login (`xurl auth oauth2`). On GitHub Actions: X_AUTH=oauth1, because OAuth 2.0 refresh
# tokens change on every use and each cloud run starts on an empty machine. X retires OAuth 1.0a on 2027-03-31
# (docs.x.com, checked 2026-12-24), after official scoring ends.
def auth_type() -> str:
    return os.getenv("X_AUTH", "oauth2").strip().lower() or "oauth2"

# OAuth 2.0 refresh tokens work only once. Parallel workers must not refresh at the same moment, or one of
# them uses a spent refresh token and the saved login breaks. `xurl token` refreshes only when needed, so
# running it under this lock before each call makes refreshes happen one at a time.
_token_lock = threading.Lock()

NOT_LOGGED_IN = (
    "xurl has no OAuth 2.0 login. Run `xurl auth oauth2` while logged in to x.com as the writer account "
    "(README step A.1), then `xurl auth status` should show an oauth2 line."
)


def ensure_token() -> None:
    """Refresh the OAuth 2.0 access token if it has expired, one caller at a time. Never opens a browser."""
    if auth_type() != "oauth2":
        return  # OAuth 1.0a keys do not expire, so there is nothing to refresh
    with _token_lock:
        result = subprocess.run(["xurl", "token"], text=True, capture_output=True)
    if result.returncode != 0:
        raise RuntimeError(f"{NOT_LOGGED_IN}\n{result.stderr.strip()}")


def _with_auth(cmd: List[str]) -> List[str]:
    if cmd[:1] != ["xurl"] or "--auth" in cmd:
        return cmd
    return cmd[:1] + ["--auth", auth_type()] + cmd[1:]

# Statuses worth another try. 401 is not one: a 401 seen on 2026-12-01 was a bad pagination request, not a blip.
RETRY_STATUSES = {429, 500, 502, 503, 504}
MAX_ATTEMPTS = 4
BASE_DELAY_S = 5.0


def _is_note_submission(cmd: List[str]) -> bool:
    """POST /2/notes is never retried: a failed call may still have created the note."""
    return "POST" in cmd and any(re.fullmatch(r"/2/notes/?", part) for part in cmd)


def _status_in(output: str) -> int | None:
    match = re.search(r'"status"\s*:\s*(\d{3})', output)
    return int(match.group(1)) if match else None


def run_xurl(cmd: List[str], verbose_if_failed: bool = False) -> Dict[str, Any]:
    """
    Run `xurl` and return its JSON stdout as a Python dict.
    Retries with backoff on 429 and 5xx, except when submitting a note.
    """
    cmd = _with_auth(cmd)
    attempts = 1 if _is_note_submission(cmd) else MAX_ATTEMPTS
    for attempt in range(1, attempts + 1):
        ensure_token()
        try:
            completed = subprocess.run(cmd, check=True, text=True, capture_output=True)
            break
        except subprocess.CalledProcessError as exc:
            if attempt < attempts and _status_in((exc.stdout or "") + (exc.stderr or "")) in RETRY_STATUSES:
                time.sleep(BASE_DELAY_S * 2 ** (attempt - 1))
                continue
            if verbose_if_failed:
                print(exc.stderr)
                print(f"\n[ xurl failed with exit code {exc.returncode} ]", flush=True)
                if exc.stdout:
                    print("── stdout ──")
                    print(exc.stdout, end="", flush=True)
                if exc.stderr:
                    print("── stderr ──")
                    print(exc.stderr, end="", flush=True)
            raise
    return json.loads(completed.stdout)
