"""
storage.py
----------
Handles writing downloaded files to disk.

This is the ONLY file you need to change when moving from local storage to S3.
The rest of the pipeline (downloader.py, run.py) calls save_file() and never
thinks about where files actually go.

To add S3 support later:
  1. pip install boto3
  2. Add a save_file_s3() function below
  3. In save_file(), swap the call from _save_local() to _save_local_or_s3()
     based on a config flag or environment variable
"""

import os
from datetime import datetime
from pathlib import Path


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

# Root folder where all downloaded data lands.
# Change this one line to redirect everything to a different drive or mount.
LOCAL_DATA_ROOT = "./data"


# ---------------------------------------------------------------------------
# Public interface — this is what run.py calls
# ---------------------------------------------------------------------------

def save_file(source_id: str, subfolder: str, content: bytes, file_extension: str) -> str:
    """
    Save a downloaded file to storage and return the path where it was saved.

    Parameters
    ----------
    source_id     : the 'id' field from sources.json, used as the filename stem
    subfolder     : the 'local_subfolder' field from sources.json (e.g. 'hcris')
    content       : the raw bytes returned by the downloader
    file_extension: file type without the dot (e.g. 'zip', 'csv')

    Returns
    -------
    The full path string where the file was saved.
    """
    return _save_local(source_id, subfolder, content, file_extension)


# ---------------------------------------------------------------------------
# Local storage implementation
# ---------------------------------------------------------------------------

def _save_local(source_id: str, subfolder: str, content: bytes, file_extension: str) -> str:
    """
    Write bytes to a file on the local filesystem.

    Files are organized as:
        ./data/{subfolder}/{vintage_date}/{source_id}.{extension}

    The vintage_date folder (e.g. '2024-01-15') makes every download run
    immutable — re-running never overwrites a previous download. This mirrors
    how raw zones in data lakes work: one folder per run, nothing deleted.
    """

    # Build the directory path, creating folders if they don't exist yet.
    # vintage_date stamps the folder so each run is its own partition.
    vintage_date = datetime.utcnow().strftime("%Y-%m-%d")
    directory = Path(LOCAL_DATA_ROOT) / subfolder / vintage_date

    # exist_ok=True means no error if the folder already exists.
    # parents=True creates all intermediate folders (data/, data/hcris/, etc.)
    os.makedirs(directory, exist_ok=True)

    # Full path: e.g. ./data/hcris/2024-01-15/hcris_hospital_2023.zip
    file_path = directory / f"{source_id}.{file_extension}"

    # Write the raw bytes exactly as received — no decoding, no modification.
    with open(file_path, "wb") as f:
        f.write(content)

    return str(file_path)


# ---------------------------------------------------------------------------
# S3 stub — fill this in when you're ready to move to cloud storage
# ---------------------------------------------------------------------------

def _save_s3(source_id: str, subfolder: str, content: bytes, file_extension: str) -> str:
    """
    [STUB] Upload bytes to an S3 bucket.

    When ready to implement:
      1. pip install boto3
      2. Set environment variables: AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_DEFAULT_REGION
      3. Set S3_BUCKET_NAME below
      4. Uncomment the boto3 code
      5. In save_file() above, change the call from _save_local() to _save_s3()

    S3 key will follow the same partition structure as local:
        s3://{bucket}/{subfolder}/{vintage_date}/{source_id}.{extension}
    """

    # S3_BUCKET_NAME = os.environ.get("S3_BUCKET_NAME", "your-bucket-name")
    # vintage_date = datetime.utcnow().strftime("%Y-%m-%d")
    # s3_key = f"{subfolder}/{vintage_date}/{source_id}.{file_extension}"
    #
    # import boto3
    # s3 = boto3.client("s3")
    # s3.put_object(Bucket=S3_BUCKET_NAME, Key=s3_key, Body=content)
    #
    # return f"s3://{S3_BUCKET_NAME}/{s3_key}"

    raise NotImplementedError("S3 storage not yet configured. See the stub above.")
