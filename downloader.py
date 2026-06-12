"""
downloader.py
-------------
Handles HTTP downloading only.

This module has exactly one job: take a URL, fetch the content, return the bytes.
It does not know about files, folders, S3, or sources.json.

If you ever need to swap the HTTP library (e.g. from requests to httpx),
or add OAuth headers for a vendor API, this is the only file you touch.
"""

import time
import requests


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

# How many seconds to wait for the server to respond before giving up.
# CMS files can be large — 60s is a safe timeout for initial connection.
REQUEST_TIMEOUT_SECONDS = 60

# How many times to retry a failed download before giving up entirely.
MAX_RETRIES = 3

# How many seconds to wait between retry attempts.
# Increases with each retry: 5s, 10s, 15s (RETRY_DELAY * attempt_number).
RETRY_DELAY_SECONDS = 5


# ---------------------------------------------------------------------------
# Public interface — this is what run.py calls
# ---------------------------------------------------------------------------

def fetch(url: str, source_name: str) -> bytes:
    """
    Download a file from a URL and return its raw bytes.

    Retries up to MAX_RETRIES times on network errors or server errors (5xx).
    Raises an exception if all retries fail — run.py catches it and moves on.

    Parameters
    ----------
    url         : the full URL to download
    source_name : human-readable name used only for log messages

    Returns
    -------
    Raw bytes of the downloaded file.
    """

    last_exception = None

    for attempt in range(1, MAX_RETRIES + 1):

        try:
            print(f"  Downloading: {source_name}")
            print(f"  URL: {url}")
            if attempt > 1:
                print(f"  (Retry {attempt} of {MAX_RETRIES})")

            response = _make_request(url)

            # Log the file size so you know what you received.
            size_mb = len(response.content) / (1024 * 1024)
            print(f"  Received: {size_mb:.2f} MB")

            return response.content

        except requests.exceptions.Timeout:
            last_exception = Exception(f"Timed out after {REQUEST_TIMEOUT_SECONDS}s")
            print(f"  Timeout on attempt {attempt}. Waiting before retry...")

        except requests.exceptions.ConnectionError as e:
            last_exception = e
            print(f"  Connection error on attempt {attempt}: {e}")

        except requests.exceptions.HTTPError as e:
            # Don't retry on client errors (4xx) — they won't fix themselves.
            # Do retry on server errors (5xx) — the server may recover.
            status = e.response.status_code if e.response is not None else 0
            if 400 <= status < 500:
                raise Exception(f"HTTP {status} client error — not retrying: {url}") from e
            last_exception = e
            print(f"  HTTP {status} server error on attempt {attempt}. Waiting before retry...")

        # Wait before the next attempt. Delay grows with each retry.
        if attempt < MAX_RETRIES:
            wait = RETRY_DELAY_SECONDS * attempt
            print(f"  Waiting {wait}s before retry...")
            time.sleep(wait)

    # All retries exhausted.
    raise Exception(
        f"Failed to download '{source_name}' after {MAX_RETRIES} attempts. "
        f"Last error: {last_exception}"
    )


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _make_request(url: str) -> requests.Response:
    """
    Execute the actual HTTP GET request.

    Separated from fetch() so it's easy to add headers, auth tokens,
    or swap the underlying library without touching retry logic.
    """

    # stream=False: load the whole file into memory at once.
    # This is fine for files up to a few hundred MB.
    # For very large files (>500MB), switch to stream=True and write chunks.
    response = requests.get(
        url,
        timeout=REQUEST_TIMEOUT_SECONDS,
        stream=False,
        headers={
            # A descriptive User-Agent is good practice — identifies your
            # requests in server logs and avoids bot-blocking.
            "User-Agent": "hospital-utilization-pipeline/1.0 (data research)"
        }
    )

    # Raise an exception for 4xx/5xx status codes.
    # Without this, requests silently returns a 404 as if it succeeded.
    response.raise_for_status()

    return response
