# DropSafe — Secure Temporary File Drop

**Send the big file. It expires. Nobody signs up.**

Freelancers move large files constantly — source zips, video exports, design
assets — and WeTransfer's free tier is small, slow, and covered in ads.
DropSafe is the clean version: drag, drop, share the link. The file deletes
itself after the expiry time or download limit you chose.

## Features

- Drag-and-drop upload, **no account on either end**
- Links expire by **time** (1 hour – 7 days) *and/or* **download count**
- Optional **password protection** (scrypt-hashed, never stored in the clear)
- **QR code** for handing the link to a phone
- **Sender status page** — a private link showing every download with
  timestamps, plus a delete-now button (the no-email-required version of
  download notifications; SMTP/webhook slots are marked in the code)
- Automatic lifecycle cleanup of expired files — storage never grows unbounded
- Conservative free-tier caps (size + expiry) set by environment variables,
  exactly as the scope's cost warning prescribes

## Getting Started

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload    # dev server on :8000
pytest
```

Configuration (env vars):

| Variable            | Default     | Meaning                        |
|---------------------|-------------|--------------------------------|
| `DROPSAFE_MAX_MB`   | `200`       | Per-file upload cap            |
| `DROPSAFE_MAX_HOURS`| `168` (7d)  | Longest allowed expiry         |

## Storage

Files land on local disk under `data/files/` through a small storage
interface; the metadata lives in SQLite. Swapping in S3/Backblaze B2 means
implementing the same three-method interface (`save`, `open`, `delete`) —
lifecycle deletion is driven by the database either way.

## Project Layout

```
app/
  main.py           FastAPI entry point
  api/routes.py     upload / info / download / status / delete / QR
  core/
    store.py        SQLite metadata + expiry/limit enforcement
    storage.py      File storage backend (local disk; S3-swappable)
    security.py     Password hashing, token generation
static/             Upload, download, and status pages
tests/              Full lifecycle suite incl. expiry and limits
```
