The purpose of this is to create a scripted downloader to get text files (or zip?) from multiple disparate sources, and save that data to either local storage, or in the future to migrate to AWS S3
This does not do any transforming of the data, loading into databases, nothing, it just gets the raw data to manipulate in other ways.

# Stage 1 — Acquire: CMS Data Downloader

Downloads CMS public datasets to local storage (with S3 support ready to enable).

---

## File Structure

```
stage1/
├── run.py          # Entry point. Run this.
├── downloader.py   # HTTP fetching only. One job: URL → bytes.
├── storage.py      # File saving only. One job: bytes → disk (or S3).
├── sources.json    # Dataset registry. Add/remove/disable sources here.
├── README.md       # This file.
└── data/           # Downloaded files land here (created automatically).
    ├── hcris/
    │   └── 2024-01-15/
    │       └── hcris_fy2023.zip
    ├── pos/
    │   └── 2024-01-15/
    │       └── pos_hospitals.json
    └── ...
```

**One rule:** each file has one job. To change how files are saved, edit `storage.py`.
To change how URLs are fetched, edit `downloader.py`. To add a new dataset,
edit `sources.json` only — no Python changes needed.

---

## Setup

```bash
pip install requests
```

That's the only dependency.

---

## Usage

```bash
# Download all enabled sources
python run.py

# See what would run without downloading anything
python run.py --dry-run

# Download one specific source by id
python run.py --source hcris_fy2023

# Download multiple specific sources (run twice, or set others to enabled: false)
python run.py --source pos_hospitals
```

---

## Adding a New Dataset

Open `sources.json` and add an entry to the `"sources"` array:

```json
{
  "id": "my_new_dataset",
  "name": "Human Readable Name",
  "description": "What this dataset contains and why we need it.",
  "url": "https://example.com/path/to/file.csv",
  "format": "csv",
  "cadence": "annual",
  "local_subfolder": "my_folder",
  "enabled": true
}
```

No Python changes needed. Run `python run.py --dry-run` to confirm it's picked up.

**`format`** controls the file extension saved to disk: `zip`, `csv`, or `json`.  
**`cadence`** is informational only (`annual` or `quarterly`) — it does not affect scheduling.  
**`enabled: false`** skips a source without deleting it. Useful for sources you want
to download manually or haven't gotten DUA access for yet (e.g. HCUP, MedPAR).

---

## Scheduling (without Airflow)

The script is a plain Python file — any scheduler can run it.

**Cron (simplest option):**
```cron
# Run every Sunday at 2am — catches quarterly CMS releases
0 2 * * 0 cd /path/to/stage1 && python run.py >> logs/run.log 2>&1
```

**On a Mac (launchd) or Linux systemd timer** — both work fine for a lightweight job.

**GitHub Actions** (free, runs in the cloud, logs stored automatically):
```yaml
# .github/workflows/cms_download.yml
on:
  schedule:
    - cron: '0 2 * * 0'   # Every Sunday 2am UTC
jobs:
  download:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - run: pip install requests
      - run: python run.py
```

The script exits with code `1` if any download fails, so any scheduler that
watches exit codes will alert on failures.

---

## Switching to S3

1. `pip install boto3`
2. Set environment variables:
   ```bash
   export AWS_ACCESS_KEY_ID=...
   export AWS_SECRET_ACCESS_KEY=...
   export AWS_DEFAULT_REGION=us-east-1
   export S3_BUCKET_NAME=your-bucket-name
   ```
3. Open `storage.py`, scroll to `_save_s3()`, and uncomment the boto3 block.
4. In `save_file()` at the top of `storage.py`, change `_save_local(...)` to `_save_s3(...)`.

`run.py` and `downloader.py` don't change at all. Files will land at:
```
s3://your-bucket/{subfolder}/{vintage_date}/{source_id}.{extension}
```

---

## Data Directory Layout

Every download run creates a date-stamped subfolder:
```
data/hcris/2024-01-15/hcris_fy2023.zip
data/hcris/2024-04-02/hcris_fy2023.zip   ← re-run 3 months later
```

Old runs are never overwritten or deleted. This mirrors how raw zones in
data lakes work — every vintage is retained. CMS occasionally republishes
corrected files; the date folder tells you exactly which pull you're looking at.

---

## CMS Data Sources

| id | Source | Cadence | What it contains |
|----|--------|---------|-----------------|
| `hcris_fy*` | HCRIS Cost Reports | Annual | Beds, revenue, expenses, FTEs per hospital |
| `pos_hospitals` | Provider of Services | Quarterly | Facility master: CCN, type, ownership, beds |
| `inpatient_puf_*` | Medicare Inpatient PUF | Annual | Discharges + payments by hospital + DRG |
| `outpatient_puf_*` | Medicare Outpatient PUF | Annual | Services + payments by hospital + APC |
| `hospital_general_info` | Care Compare General Info | Quarterly | Name, address, star rating |
| `hcahps_survey` | HCAHPS Survey | Quarterly | Patient experience scores |
| `hospital_readmissions` | Readmissions Reduction | Annual | 30-day readmission rates by condition |
| `hospital_mortality` | Mortality Measures | Annual | 30-day mortality rates (disabled by default) |
| `ipps_fy*_impact` | IPPS Final Rule Impact File | Annual | CMI, wage index, CCR (disabled — manual download) |

Sources marked `enabled: false` in `sources.json` are skipped by default.
Enable them individually once you have access or have verified the URL.

---

## Known Limitations

- **CMS URLs change.** CMS dataset IDs on `data.cms.gov` are stable but the
  direct download URLs sometimes shift between releases. If a download returns
  404, check `data.cms.gov` for the updated URL and fix it in `sources.json`.

- **Large files.** HCRIS ZIPs are 200–400 MB. The inpatient/outpatient PUFs
  can be 100–200 MB. Budget 10–20 minutes for a full run on a typical connection.

- **Pagination.** Some CMS API endpoints cap results at 10,000 rows per request.
  The current URLs include `?size=500000` which works for most endpoints but may
  need a paginated loop for very large datasets. See `downloader.py` comments
  for where to add pagination support.

- **HCUP and MedPAR** require Data Use Agreements and are not downloadable via
  public URL. Those sources are in `sources.json` with `enabled: false` as
  placeholders — add the real download URL once your DUA is approved.
