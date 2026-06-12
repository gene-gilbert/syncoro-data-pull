"""
downloader.py
-------------
Handles HTTP downloading only.

This module has exactly one job: take a URL, fetch the content, return the bytes.
It does not know about files, folders, S3, or sources.json.

Two public functions:
  fetch()           -- single request, returns bytes. Use for zip/csv direct downloads.
  fetch_paginated() -- walks all pages of a JSON API, merges into one list, returns bytes.
                       Use when sources.json has "paginate": true.

If you ever need to swap the HTTP library (e.g. from requests to httpx),
or add OAuth headers for a vendor API, this is the only file you touch.
"""

import json
import time
from urllib.parse import urlparse, parse_qs, urlencode, urlunparse

import requests


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

# How many seconds to wait for the server to respond before giving up.
# CMS files can be large — 60s is a safe timeout for initial connection.
REQUEST_TIMEOUT_SECONDS = 60

# How many times to retry a failed request before giving up entirely.
MAX_RETRIES = 3

# How many seconds to wait between retry attempts.
# Increases with each retry: 5s, 10s, 15s (RETRY_DELAY_SECONDS * attempt_number).
RETRY_DELAY_SECONDS = 5

# How many records to request per page when paginating.
# 10,000 is the safe maximum for CMS data-api/v1 endpoints.
# The URL in sources.json may already set this via ?size=N — we read that value
# and use it, so you can tune it per-source without touching this file.
DEFAULT_PAGE_SIZE = 10000

# Safety cap on the number of pages we'll fetch in one run.
# At 10,000 records/page, 500 pages = 5,000,000 records — far more than any
# CMS dataset. This prevents an infinite loop if an API misbehaves.
MAX_PAGES = 500


# ---------------------------------------------------------------------------
# Public interface — this is what run.py calls
# ---------------------------------------------------------------------------

def fetch(url: str, source_name: str) -> bytes:
    """
    Download a file from a URL and return its raw bytes.

    Use this for direct file downloads (zip, csv) where the entire file
    is returned in a single response.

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


def fetch_paginated(url: str, source_name: str) -> bytes:
    """
    Fetch all pages of a JSON API endpoint and return the merged records as bytes.

    Use this for CMS data-api/v1 endpoints that return JSON arrays and may
    spread their data across multiple pages (when sources.json has "paginate": true).

    How it works:
      1. Read the ?size=N value from the URL — that becomes our page size.
      2. Fetch page 1 (offset=0), page 2 (offset=N), page 3 (offset=2N), ...
      3. Stop when a page returns fewer records than the page size — that means
         we've reached the last page.
      4. Merge all records into one list and return it as JSON bytes, exactly
         as if the API had returned everything in a single response.

    The merged output is saved to disk by storage.py as a .json file.

    Parameters
    ----------
    url         : base URL from sources.json, with ?size=N&offset=0
    source_name : human-readable name used only for log messages

    Returns
    -------
    JSON-encoded bytes containing a list of all records across all pages.
    """

    # Pull the page size out of the URL's ?size= parameter.
    # If the URL doesn't specify one, fall back to DEFAULT_PAGE_SIZE.
    page_size = _get_page_size_from_url(url, DEFAULT_PAGE_SIZE)

    print(f"  Downloading (paginated): {source_name}")
    print(f"  Base URL: {url}")
    print(f"  Page size: {page_size:,} records per request")

    all_records = []   # We accumulate every record from every page here.
    page_number = 1

    while page_number <= MAX_PAGES:

        # Calculate how many records to skip to get to this page.
        offset = (page_number - 1) * page_size

        # Build the URL for this specific page by updating ?offset=.
        page_url = _set_url_params(url, size=page_size, offset=offset)

        print(f"  Page {page_number}: requesting {page_size:,} records at offset {offset:,} ...")

        # Fetch this page, with the same retry logic as fetch().
        page_content = _fetch_with_retries(page_url, source_name, page_number)

        # Parse the JSON. CMS data-api/v1 returns a plain JSON array.
        try:
            page_records = json.loads(page_content)
        except json.JSONDecodeError as e:
            raise Exception(
                f"Page {page_number} of '{source_name}' did not return valid JSON. "
                f"Error: {e}. First 200 chars: {page_content[:200]}"
            )

        # The API should return a list. If it returned something else
        # (an error dict, for example), bail out with a clear message.
        if not isinstance(page_records, list):
            raise Exception(
                f"Page {page_number} of '{source_name}' returned {type(page_records).__name__} "
                f"instead of a list. Response: {str(page_records)[:300]}"
            )

        records_this_page = len(page_records)
        all_records.extend(page_records)

        print(f"  Page {page_number}: got {records_this_page:,} records "
              f"(total so far: {len(all_records):,})")

        # If this page returned fewer records than we asked for, it's the last page.
        # A full page means there might be more; a partial page means we're done.
        if records_this_page < page_size:
            print(f"  Last page reached (received {records_this_page:,} < {page_size:,}).")
            break

        page_number += 1

    else:
        # We hit MAX_PAGES — this is a safety guard, not a normal exit.
        print(f"  WARNING: hit MAX_PAGES limit ({MAX_PAGES}). "
              f"Download may be incomplete. Check the source URL.")

    total = len(all_records)
    size_mb = len(json.dumps(all_records).encode("utf-8")) / (1024 * 1024)
    print(f"  Complete: {total:,} total records across {page_number} page(s), {size_mb:.2f} MB")

    # Serialize the merged list back to bytes so storage.py can save it
    # exactly the same way it saves any other download.
    return json.dumps(all_records, indent=2).encode("utf-8")


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _fetch_with_retries(url: str, source_name: str, page_number: int) -> bytes:
    """
    Fetch a single URL with retry logic. Used internally by fetch_paginated().

    Identical retry behavior to fetch() but operates silently (no duplicate
    "Downloading:" header line) since fetch_paginated() already logged that.
    """

    last_exception = None

    for attempt in range(1, MAX_RETRIES + 1):

        try:
            if attempt > 1:
                print(f"  (Retry {attempt} of {MAX_RETRIES} for page {page_number})")

            response = _make_request(url)
            return response.content

        except requests.exceptions.Timeout:
            last_exception = Exception(f"Timed out after {REQUEST_TIMEOUT_SECONDS}s")
            print(f"  Timeout on page {page_number}, attempt {attempt}.")

        except requests.exceptions.ConnectionError as e:
            last_exception = e
            print(f"  Connection error on page {page_number}, attempt {attempt}: {e}")

        except requests.exceptions.HTTPError as e:
            status = e.response.status_code if e.response is not None else 0
            if 400 <= status < 500:
                raise Exception(
                    f"HTTP {status} client error on page {page_number} — not retrying."
                ) from e
            last_exception = e
            print(f"  HTTP {status} server error on page {page_number}, attempt {attempt}.")

        if attempt < MAX_RETRIES:
            wait = RETRY_DELAY_SECONDS * attempt
            print(f"  Waiting {wait}s before retry...")
            time.sleep(wait)

    raise Exception(
        f"Failed to fetch page {page_number} of '{source_name}' "
        f"after {MAX_RETRIES} attempts. Last error: {last_exception}"
    )


def _make_request(url: str) -> requests.Response:
    """
    Execute the actual HTTP GET request.

    Separated so it's easy to add headers, auth tokens, or swap the
    underlying library without touching retry logic.
    """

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


def _get_page_size_from_url(url: str, default: int) -> int:
    """
    Read the ?size=N parameter from a URL and return it as an integer.

    If the URL has no ?size= parameter, return the default.
    This lets each source in sources.json control its own page size
    without touching the Python code.

    Example:
      url = "https://...?size=10000&offset=0"  →  returns 10000
      url = "https://...?offset=0"             →  returns default
    """

    parsed = urlparse(url)
    params = parse_qs(parsed.query)

    # parse_qs returns lists (e.g. {"size": ["10000"]}), so take the first value.
    size_values = params.get("size", [])
    if size_values:
        try:
            return int(size_values[0])
        except ValueError:
            pass  # If it's not a valid int, fall through to the default.

    return default


def _set_url_params(url: str, size: int, offset: int) -> str:
    """
    Return a copy of the URL with ?size= and ?offset= set to the given values.

    Replaces any existing size/offset values. All other query parameters
    (e.g. filters) are preserved exactly as they were.

    Example:
      _set_url_params("https://...?size=10000&offset=0", size=10000, offset=20000)
      →  "https://...?size=10000&offset=20000"
    """

    parsed = urlparse(url)
    params = parse_qs(parsed.query, keep_blank_values=True)

    # Overwrite size and offset. parse_qs uses lists as values, so wrap in [].
    params["size"]   = [str(size)]
    params["offset"] = [str(offset)]

    # Rebuild the URL with the updated query string.
    # doseq=True tells urlencode to unpack the lists back to key=value pairs.
    new_query = urlencode(params, doseq=True)
    new_parsed = parsed._replace(query=new_query)

    return urlunparse(new_parsed)
