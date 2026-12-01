import json
import re
import subprocess
import time
from typing import Any, Dict, List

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
    attempts = 1 if _is_note_submission(cmd) else MAX_ATTEMPTS
    for attempt in range(1, attempts + 1):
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
