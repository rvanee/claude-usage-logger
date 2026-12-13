import csv
import json
import os
import tempfile
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CSV_PATH = BASE_DIR / "claude_usage.csv"
RAW_JSONL_PATH = BASE_DIR / "claude_usage_raw.jsonl"

# Buffer rows in memory if another app (e.g. Excel) keeps CSV_PATH locked
PENDING_CSV_ROWS: list[dict] = []


def flatten(obj, prefix="", out=None):
    if out is None:
        out = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            key = f"{prefix}.{k}" if prefix else str(k)
            flatten(v, key, out)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            if isinstance(v, dict) and ("name" in v or "type" in v or "id" in v):
                tag = v.get("name") or v.get("type") or v.get("id") or str(i)
                flatten(v, f"{prefix}.{tag}", out)
            else:
                flatten(v, f"{prefix}.{i}", out)
    else:
        out[prefix] = "" if obj is None else obj
    return out


def retry_io(fn, retries=8, base_delay=0.05):
    """Retry transient Windows file-lock errors (WinError 32 / PermissionError)."""
    for attempt in range(retries):
        try:
            return fn()
        except PermissionError:
            if attempt == retries - 1:
                raise
            time.sleep(base_delay * (2 ** attempt))


def append_jsonl_safe(data: dict):
    line = json.dumps(data, ensure_ascii=False) + "\n"

    def _write():
        with RAW_JSONL_PATH.open("a", encoding="utf-8") as jf:
            jf.write(line)
            jf.flush()

    retry_io(_write)


def flush_rows_to_csv_atomic(new_rows: list[dict]):
    """Read existing CSV, merge new rows, write to temp file, and atomically replace."""
    if not new_rows:
        return

    def _atomic_update():
        existing_fields: list[str] = []
        existing_rows: list[dict] = []

        if CSV_PATH.exists():
            with CSV_PATH.open("r", newline="", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                existing_fields = list(reader.fieldnames or [])
                existing_rows = list(reader)

        all_fields = list(existing_fields)
        for row in new_rows:
            for k in row.keys():
                if k not in all_fields:
                    all_fields.append(k)

        combined_rows = existing_rows + new_rows

        # Write to a temp file in the same directory so os.replace() is atomic on the same volume
        fd, tmp_name = tempfile.mkstemp(prefix=".claude_usage_", suffix=".tmp", dir=str(BASE_DIR))
        tmp_path = Path(tmp_name)
        try:
            with os.fdopen(fd, "w", newline="", encoding="utf-8") as tmp_f:
                writer = csv.DictWriter(tmp_f, fieldnames=all_fields, restval="")
                writer.writeheader()
                writer.writerows(combined_rows)
                tmp_f.flush()
                os.fsync(tmp_f.fileno())
            os.replace(tmp_path, CSV_PATH)
        except Exception:
            tmp_path.unlink(missing_ok=True)
            raise

    retry_io(_atomic_update)


class UsageHandler(BaseHTTPRequestHandler):
    def _send_cors_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def do_OPTIONS(self):
        self.send_response(204)
        self._send_cors_headers()
        self.end_headers()

    def do_POST(self):
        if self.path != "/usage":
            self.send_response(404)
            self._send_cors_headers()
            self.end_headers()
            return

        length = int(self.headers.get("Content-Length", 0))
        data = json.loads(self.rfile.read(length).decode("utf-8"))

        # 1. Append raw JSONL (rarely locked by viewers)
        try:
            append_jsonl_safe(data)
        except PermissionError as e:
            print(f"[WARN] Could not write JSONL (file locked): {e}")

        # 2. Queue flattened row and attempt atomic CSV flush
        flat_row = flatten(data)
        PENDING_CSV_ROWS.append(flat_row)

        try:
            flush_rows_to_csv_atomic(PENDING_CSV_ROWS)
            flushed_count = len(PENDING_CSV_ROWS)
            PENDING_CSV_ROWS.clear()
            print(f"[{data.get('timestamp_utc')}] Logged {len(flat_row)} fields ({flushed_count} row(s) written to CSV).")
        except PermissionError:
            print(
                f"[{data.get('timestamp_utc')}] CSV locked by another program; "
                f"buffered {len(PENDING_CSV_ROWS)} row(s) in memory for next flush."
            )

        self.send_response(204)
        self._send_cors_headers()
        self.end_headers()

    def log_message(self, format, *args):
        pass


if __name__ == "__main__":
    server = HTTPServer(("127.0.0.1", 8765), UsageHandler)
    server.timeout = 0.5
    print(f"Logging Claude usage to {CSV_PATH} on http://127.0.0.1:8765 (Press Ctrl+C to stop)")

    try:
        while True:
            server.handle_request()
    except KeyboardInterrupt:
        if PENDING_CSV_ROWS:
            print(f"\nFlushing {len(PENDING_CSV_ROWS)} buffered row(s) before exit...")
            try:
                flush_rows_to_csv_atomic(PENDING_CSV_ROWS)
            except PermissionError:
                print("[WARN] CSV still locked; buffered rows remain saved in claude_usage_raw.jsonl.")
        print("\nShutting down logger cleanly...")
    finally:
        server.server_close()
        print("Server closed.")