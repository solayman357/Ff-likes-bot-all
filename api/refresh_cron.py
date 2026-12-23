#!/usr/bin/env python3
"""Cron job script: triggers JWT token refresh via /refresh and polls /refresh_status
until completion. Verifies the report belongs to THIS run (run_id + started_at)."""
import os
import sys
import time
import requests

API_URL = os.getenv("API_URL", "").rstrip("/")
API_KEY = os.getenv("API_KEY", "")

POLL_INTERVAL = int(os.getenv("REFRESH_POLL_INTERVAL", "10"))
MAX_WAIT = int(os.getenv("REFRESH_MAX_WAIT", "3600"))

if not API_URL:
    print("❌ Missing API_URL env var", flush=True)
    sys.exit(1)
if not API_KEY:
    print("❌ Missing API_KEY env var", flush=True)
    sys.exit(1)


def http_get(path, timeout=30):
    try:
        resp = requests.get(f"{API_URL}{path}?key={API_KEY}", timeout=timeout)
        try:
            data = resp.json()
        except Exception:
            data = None
        return resp.status_code, data, resp.text
    except requests.exceptions.Timeout:
        return None, None, "timeout"
    except requests.exceptions.ConnectionError:
        return None, None, "connection_error"
    except Exception as e:
        return None, None, f"request_error:{type(e).__name__}"


def main():
    # Step 1: Trigger refresh via /refresh
    status, data, text = http_get("/refresh")
    if status is None:
        print(f"❌ Refresh trigger failed: {text}", flush=True)
        sys.exit(1)
    if status == 401:
        print("❌ Refresh trigger failed: HTTP 401 (invalid API_KEY)", flush=True)
        sys.exit(1)
    if status != 200:
        print(f"❌ Refresh trigger failed: HTTP {status}", flush=True)
        sys.exit(1)
    if not isinstance(data, dict):
        print(f"❌ Refresh trigger returned invalid response: {text[:200]}", flush=True)
        sys.exit(1)

    trigger_status = data.get("status", "")
    if trigger_status == "already_running":
        print("⏳ Refresh already running - cron job will not start a duplicate", flush=True)
        sys.exit(1)
    if trigger_status != "started":
        print(f"❌ Refresh trigger returned unexpected status: {trigger_status}", flush=True)
        sys.exit(1)

    run_id = data.get("run_id", "")
    started_at = data.get("started_at", 0)
    if not run_id:
        print("❌ Refresh trigger did not return a run_id", flush=True)
        sys.exit(1)

    print(f"🔄 Refresh triggered: run_id={run_id} - polling for completion...", flush=True)

    # Step 2: Poll /refresh_status until refresh completes
    start_time = time.time()
    while True:
        elapsed = time.time() - start_time
        if elapsed > MAX_WAIT:
            print(f"❌ Refresh timed out after {MAX_WAIT}s", flush=True)
            sys.exit(1)

        status, data, text = http_get("/refresh_status")
        if status is None:
            print(f"⚠️ Status poll error: {text} - retrying in {POLL_INTERVAL}s", flush=True)
            time.sleep(POLL_INTERVAL)
            continue
        if status == 401:
            print("❌ Status poll failed: HTTP 401 (invalid API_KEY)", flush=True)
            sys.exit(1)
        if status != 200:
            print(f"⚠️ Status poll returned HTTP {status} - retrying in {POLL_INTERVAL}s", flush=True)
            time.sleep(POLL_INTERVAL)
            continue
        if not isinstance(data, dict):
            print(f"⚠️ Status poll returned invalid response - retrying in {POLL_INTERVAL}s", flush=True)
            time.sleep(POLL_INTERVAL)
            continue

        running = data.get("refresh_running", False)
        if not running:
            # Refresh has completed - verify report belongs to THIS run
            report = data.get("last_report", {})
            report_run_id = report.get("run_id", "")
            report_started_at = report.get("started_at", 0)

            # Verify the report is from this run (not a stale report)
            if report_run_id != run_id:
                print(f"❌ Report run_id mismatch: expected {run_id}, got {report_run_id}", flush=True)
                sys.exit(1)
            if report_started_at < started_at:
                print(f"❌ Report is stale: started_at {report_started_at} < {started_at}", flush=True)
                sys.exit(1)

            report_status = report.get("status", "unknown")
            if report_status == "completed":
                valid = report.get("final_valid_jwt_count", 0)
                source = report.get("source_account_count", 0)
                print(f"✅ Refresh completed successfully: {valid}/{source} valid tokens (run_id={run_id})", flush=True)
                sys.exit(0)
            else:
                error = report.get("error", "unknown error")
                rejected = report.get("rejected_reason", "")
                valid = report.get("valid_count", 0)
                source = report.get("source_count", 0)
                min_req = report.get("min_required", "N/A")
                print(f"❌ Refresh completed with failure: {error}", flush=True)
                if rejected:
                    print(f"   Reason: {rejected} ({valid}/{source} valid, minimum required: {min_req})", flush=True)
                sys.exit(1)

        # Still running - wait and poll again
        print(f"   Refresh in progress ({elapsed:.0f}s elapsed) - polling again in {POLL_INTERVAL}s...", flush=True)
        time.sleep(POLL_INTERVAL)


if __name__ == "__main__":
    main()
