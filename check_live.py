"""Poll all new paths in parallel and verify the shared Cloudflare Pages deployment."""
import csv
import os
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

from site_quality import assess_html

RES = Path(os.getenv("RESULTS", "results/websites_tab.csv"))
BASE_URL = os.getenv("BASE_URL", "").rstrip("/")
RETRIES = max(1, int(os.getenv("DEPLOY_CHECK_RETRIES", "45")))
INTERVAL = max(2, int(os.getenv("DEPLOY_CHECK_INTERVAL", "20")))
MAX_WORKERS = max(1, min(20, int(os.getenv("DEPLOY_CHECK_WORKERS", "12"))))


def select_verification_rows(rows, approved_only=False):
    """Limit deployment-only checks to sites that passed the offline quality gate."""
    if not approved_only:
        return list(rows)
    return [
        row for row in rows
        if row.get("review_status", "").strip().lower() == "passed" and row.get("site_path")
    ]


def check_once(row):
    """Request one public site once; a 200 response is then content-quality checked."""
    site_path = (row.get("site_path") or "").strip("/")
    # BASE_URL is authoritative after a hosting migration. Older result rows may
    # still contain the previous Direct Upload hostname in site_url.
    url = (BASE_URL + "/" + site_path) if BASE_URL and site_path else (row.get("site_url") or "").strip()
    if not url:
        return row, "not_live_yet", None, "", "Missing BASE_URL or site_url"
    try:
        response = requests.get(
            url,
            timeout=25,
            headers={"User-Agent": "Mozilla/5.0 (compatible; SiteFactoryQA/1.0)"},
        )
        if response.status_code == 200:
            quality = assess_html(
                response.text,
                row.get("Name", ""),
                row.get("Phone", ""),
            )
            status = "live" if quality["passed"] else "needs_review"
            return row, status, quality, str(response.status_code), url
        return row, "not_live_yet", None, str(response.status_code), f"HTTP {response.status_code}"
    except Exception as exc:
        return row, "not_live_yet", None, "", str(exc)[:180]


def write_csv(path, rows, columns):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, restval="")
        writer.writeheader()
        writer.writerows(rows)


def main():
    if not RES.is_file():
        raise SystemExit(f"Missing results file: {RES}")
    with RES.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        raise SystemExit("Results file contains no leads")

    approved_only = os.getenv("VERIFY_APPROVED_ONLY", "0").strip().lower() in {"1", "true", "yes"}
    verification_rows = select_verification_rows(rows, approved_only)
    if not verification_rows:
        scope = "quality-approved sites" if approved_only else "leads"
        raise SystemExit(f"Results file contains no {scope} to verify")

    pending = [
        row for row in verification_rows
        if not (row.get("live_status") == "live" and row.get("quality_score"))
    ]
    for attempt in range(1, RETRIES + 1):
        if not pending:
            break
        with ThreadPoolExecutor(max_workers=min(MAX_WORKERS, len(pending))) as pool:
            results = list(pool.map(check_once, pending))

        still_pending = []
        for row, status, quality, http_status, detail in results:
            if status == "not_live_yet":
                row["deployment_last_error"] = detail
                still_pending.append(row)
                continue
            row["site_url"] = detail
            row["live_status"] = status
            row["quality_score"] = str(quality.get("score", 0))
            row["quality_status"] = quality.get("status", "")
            row["quality_issues"] = " | ".join(quality.get("issues", []))
            row["deployment_http_status"] = http_status
            row["deployment_check_attempts"] = str(attempt)
            print(f'{row.get("Name", detail)}: {status}', flush=True)
        pending = still_pending
        if pending and attempt < RETRIES:
            print(f"Cloudflare Pages is still publishing {len(pending)} path(s); retry {attempt + 1}/{RETRIES}.", flush=True)
            time.sleep(INTERVAL)

    for row in pending:
        row["live_status"] = "not_live_yet"
        row["quality_score"] = "0"
        row["quality_status"] = "not_live"
        row["quality_issues"] = row.get("deployment_last_error") or "The Pages URL did not become reachable before the deployment timeout."
        row["deployment_check_attempts"] = str(RETRIES)

    columns = list(dict.fromkeys(
        ["live_status", "quality_score", "quality_status", "quality_issues",
         "deployment_http_status", "deployment_check_attempts", "deployment_last_error"]
        + [key for row in rows for key in row]
    ))
    directory = RES.parent
    write_csv(RES, rows, columns)
    # In approved-only deployment mode, unreviewed/failed rows remain in the master
    # CSV but must not be counted as live-deployment failures.
    live = [row for row in verification_rows if row.get("live_status") == "live"]
    needs_review = [row for row in verification_rows if row.get("live_status") == "needs_review"]
    not_live = [row for row in verification_rows if row.get("live_status") != "live" and row.get("live_status") != "needs_review"]
    write_csv(directory / "live_leads.csv", live, columns)
    write_csv(directory / "needs_review.csv", needs_review, columns)
    write_csv(directory / "not_live_leads.csv", not_live, columns)

    batches = sorted({row.get("batch") or "1" for row in rows}, key=lambda value: int(value))
    for batch in batches:
        batch_rows = [row for row in verification_rows if (row.get("batch") or "1") == batch]
        write_csv(directory / f"batch_{batch}_live.csv", [row for row in batch_rows if row.get("live_status") == "live"], columns)

    print(f"Deployment report: {len(live)} live, {len(needs_review)} need review, {len(not_live)} not live")
    if not_live or needs_review:
        raise SystemExit("One or more websites did not pass live deployment verification; see results CSV and reports.")


if __name__ == "__main__":
    main()
