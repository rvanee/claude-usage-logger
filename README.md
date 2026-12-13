# Claude Usage Logger

A lightweight Manifest V3 browser extension and zero-dependency Python receiver that periodically polls your `claude.ai` usage limits and logs them locally to CSV and JSONL files.

## What Gets Logged

Every 5 minutes (and immediately upon installation or browser startup), the extension queries your active `claude.ai` session and records:
* **5-hour session limit** (`utilization` percentage and `resets_at` timestamp)
* **7-day overall limit** (`utilization` percentage and `resets_at` timestamp)
* **Per-model weekly sub-limits** (e.g., Fable, Opus, Sonnet, Claude Design — depending on your plan)
* **Extra usage & credits** (`overage_spend_limit` monthly spend/cap and `prepaid/credits` remaining balance, if enabled)

All fields are automatically flattened into `claude_usage.csv`, while the full unflattened payloads are preserved in `claude_usage_raw.jsonl`.

---

## Prerequisites

- **Python 3.8 or newer** (uses only the Python standard library; no third-party packages or `pip install` required)
- **Google Chrome** or **Microsoft Edge** (desktop)
- An active paid **Claude** account signed in at `https://claude.ai` in the same browser

---

## Installation & Setup

### Step 1: Clone or Download the Repository

Clone the repository to a local folder (using a OneDrive or Google Drive synced folder automatically backs up your CSV to the cloud):

```powershell
git clone https://github.com/rvanee/claude-usage-logger.git
cd claude-usage-logger
```

Then start the logger:
```powershell
python logger.py
```

Leave this terminal running in the background while you use Claude. Press Ctrl+C at any time for a clean shutdown.

### Step 2: Install the Unpacked Browser Extension
* Open Chrome or Edge **and verify you are logged in at https://claude.ai**.
* Open a new tab and navigate to:
    - Chrome: [chrome://extensions](chrome://extensions)
    - Edge: [edge://extensions](edge://extensions)

* Enable Developer mode using the toggle switch in the top-right corner (Chrome) or left sidebar (Edge).
* Click Load unpacked.
* In the folder picker dialog, select the claude-usage-logger folder itself — the directory that directly contains manifest.json (do not select a parent folder or a .zip archive).
* Confirm Claude Usage Logger appears in your extensions list with its toggle switched On.

### Step 3: Verifying That It Works
* Within 2–3 seconds of clicking Load unpacked, switch back to the terminal running logger.py. You should see a confirmation line:
```Plaintext
[2026-12-13T20:15:00.123Z] Logged 24 fields to CSV.
```

* Check the claude-usage-logger folder — both claude_usage.csv and claude_usage_raw.jsonl will now exist with your first snapshot.
* Subsequent snapshots will be appended automatically every 5 minutes as long as Chrome/Edge is open and logger.py is running.

---

## Folder Structure

Keep all source files together in a single directory (for example, `C:\Users\<YourName>\OneDrive\Documents\claude-usage-logger\`):

```text
claude-usage-logger/
├── manifest.json            # Chrome/Edge Manifest V3 extension configuration
├── background.js            # Background service worker that polls claude.ai every 5 min
├── logger.py                # Local HTTP server (127.0.0.1:8765) that writes CSV & JSONL logs
├── README.md                # This documentation
├── .gitignore               # Prevents personal CSV/JSONL logs from being pushed to Git
├── claude_usage.csv         # (Auto-generated) Flattened usage history
└── claude_usage_raw.jsonl   # (Auto-generated) Raw JSON responses
