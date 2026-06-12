"""
run.py
------
Entry point for Stage 1: Acquire.

This script does three things:
  1. Reads sources.json to get the list of datasets to download
  2. For each enabled source, calls downloader.py to fetch the file
  3. Calls storage.py to save it, then prints a summary

Usage:
  python run.py                          # download all enabled sources
  python run.py --source hcris_hospital_2023  # download one specific source by id
  python run.py --dry-run                # print what would be downloaded, don't fetch

Dependencies:
  pip install requests
"""

import argparse
import json
import sys
import time
from pathlib import Path

# Local modules — each has one job.
import downloader
import storage


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

# Path to the sources config file, relative to this script.
SOURCES_FILE = "sources.json"


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main():
    args = parse_args()
    sources = load_sources(SOURCES_FILE)

    # Filter to a single source if --source flag was passed.
    if args.source:
        sources = [s for s in sources if s["id"] == args.source]
        if not sources:
            print(f"Error: no source with id '{args.source}' found in {SOURCES_FILE}")
            sys.exit(1)

    # Filter out disabled sources unless a specific one was requested.
    if not args.source:
        all_count = len(sources)
        sources = [s for s in sources if s.get("enabled", True)]
        skipped = all_count - len(sources)
        if skipped:
            print(f"Skipping {skipped} disabled source(s).")

    if not sources:
        print("No sources to download. Check 'enabled' flags in sources.json.")
        sys.exit(0)

    print(f"\n{'='*60}")
    print(f"Stage 1 — Acquire: {len(sources)} source(s) to download")
    print(f"{'='*60}\n")

    if args.dry_run:
        print("DRY RUN — no files will be downloaded.\n")
        for source in sources:
            print(f"  [{source['id']}]")
            print(f"  Name     : {source['name']}")
            print(f"  URL      : {source['url']}")
            print(f"  Folder   : {source['local_subfolder']}")
            print(f"  Paginate : {source.get('paginate', False)}")
            print()
        return

    # Run the downloads and collect results.
    results = run_downloads(sources)

    # Print the final summary.
    print_summary(results)

    # Exit with a non-zero code if any downloads failed.
    # This lets a calling script (cron, CI, etc.) detect failures.
    failed = [r for r in results if not r["success"]]
    if failed:
        sys.exit(1)


# ---------------------------------------------------------------------------
# Core logic
# ---------------------------------------------------------------------------

def run_downloads(sources: list) -> list:
    """
    Download each source and save it. Returns a list of result dicts.

    Each result dict has:
      id       : source id
      name     : source name
      success  : True/False
      path     : where the file was saved (on success)
      error    : error message (on failure)
      duration : seconds the download took
    """
    results = []

    for i, source in enumerate(sources, start=1):
        print(f"[{i}/{len(sources)}] {source['name']}")

        start_time = time.time()
        result = {"id": source["id"], "name": source["name"], "success": False}

        try:
            # Step 1: Download the file content (bytes).
            # Route to fetch_paginated() for JSON API sources that may spread
            # their data across multiple pages. Route to fetch() for everything
            # else (zip files, single-response CSVs). The "paginate" flag in
            # sources.json controls which path is taken — no code change needed
            # when adding new sources.
            if source.get("paginate", False):
                content = downloader.fetch_paginated(
                    url=source["url"],
                    source_name=source["name"]
                )
            else:
                content = downloader.fetch(
                    url=source["url"],
                    source_name=source["name"]
                )

            # Step 2: Save the bytes to storage.
            saved_path = storage.save_file(
                source_id=source["id"],
                subfolder=source["local_subfolder"],
                content=content,
                file_extension=source["format"]
            )

            result["success"] = True
            result["path"] = saved_path
            print(f"  Saved to: {saved_path}")

        except Exception as e:
            # Catch everything so one bad source doesn't stop the others.
            result["error"] = str(e)
            print(f"  FAILED: {e}")

        result["duration"] = round(time.time() - start_time, 1)
        print(f"  Time: {result['duration']}s\n")
        results.append(result)

    return results


# ---------------------------------------------------------------------------
# Sources loader
# ---------------------------------------------------------------------------

def load_sources(filepath: str) -> list:
    """
    Read sources.json and return the list of source dicts.
    Exits with a clear error message if the file is missing or malformed.
    """
    path = Path(filepath)

    if not path.exists():
        print(f"Error: sources file not found at '{filepath}'")
        print("Expected a sources.json file next to run.py.")
        sys.exit(1)

    try:
        with open(path, "r") as f:
            data = json.load(f)
    except json.JSONDecodeError as e:
        print(f"Error: could not parse '{filepath}' as JSON.")
        print(f"JSON error: {e}")
        sys.exit(1)

    sources = data.get("sources")
    if not isinstance(sources, list):
        print(f"Error: '{filepath}' must contain a top-level 'sources' list.")
        sys.exit(1)

    return sources


# ---------------------------------------------------------------------------
# Summary printer
# ---------------------------------------------------------------------------

def print_summary(results: list):
    """Print a clean success/failure table at the end of the run."""
    succeeded = [r for r in results if r["success"]]
    failed    = [r for r in results if not r["success"]]

    print(f"\n{'='*60}")
    print(f"Summary: {len(succeeded)} succeeded, {len(failed)} failed")
    print(f"{'='*60}")

    if succeeded:
        print("\nSucceeded:")
        for r in succeeded:
            print(f"  ✓  {r['id']} ({r['duration']}s) → {r['path']}")

    if failed:
        print("\nFailed:")
        for r in failed:
            print(f"  ✗  {r['id']} — {r['error']}")

    print()


# ---------------------------------------------------------------------------
# Argument parser
# ---------------------------------------------------------------------------

def parse_args():
    parser = argparse.ArgumentParser(
        description="Stage 1 — Download CMS datasets defined in sources.json"
    )
    parser.add_argument(
        "--source",
        type=str,
        default=None,
        help="Download only the source with this id (e.g. --source hcris_hospital_2023)"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print what would be downloaded without actually downloading anything"
    )
    return parser.parse_args()


# ---------------------------------------------------------------------------
# Run
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    main()
