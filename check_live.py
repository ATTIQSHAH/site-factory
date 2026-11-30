"""Poll the shared Cloudflare Pages deployment and verify every published demo."""
import csv
import os
import time
from pathlib import Path

import requests

from site_quality import assess_html

RES = Path(os.getenv("RESULTS", "results/websites_tab.csv"))
BASE_URL = os.getenv("BASE_URL", "").rstrip("/")
RETRIES = max(1, int(os.getenv("DEPLOY_CHECK_RETRIES", "45")))
INTERVAL = max(2, int(os.getenv("DEPLOY_CHECK_INTERVAL", "20")))


def inspect(url, row):
    """Wait for the published path, then run the same deterministic content gate."""
    last_error = "deployment URL is empty"
    last_status = ""
    for attempt in range(RETRIES):
        try:
            response = requests.get(
                url,
                timeout=25,
                headers={"User-Agent": "Mozilla/5.0 (compatible; SiteFactoryQA/1.0)"},
            )
            last_status = str(response.status_code)
            if response.status_code == 200:
                quality = assess_html(
                    response.text,
                    row.get("Name", ""),
                    row.get("Phone", ""),
                )
                if quality["passed"]:
                    return "live", quality, last_status, attempt + 1
                return "needs_review", quality, last_status, attempt + 1
            last_error = f"HTTP {response.status_code}"
        except Exception as exc:
            last_error = str(exc)[:180]
        if attempt + 1 < RETRIES:
            time.sleep(INTERVAL)
    return "not_live_yet", {
        "score": 0,
        "status": "not_live",
        "issues": [last_error],
        "blocking_issues": True,
    }, last_status, RETRIES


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

    for row in rows:
        url = (row.get("site_url") or "").strip()
        if not url and BASE_URL and row.get("site_path"):
            url = BASE_URL + "/" + row["site_path"].strip("/")
        if not url:
            row["live_status"] = "not_live_yet"
            row["quality_issues"] = "Missing BASE_URL or site_url"
            continue
        if row.get("live_status") == "live" and row.get("quality_score"):
            continue

        status, quality, http_status, attempts = inspect(url, row)
        row["site_url"] = url
        row["live_status"] = status
        row["quality_score"] = str(quality.get("score", 0))
        row["quality_status"] = quality.get("status", "")
        row["quality_issues"] = " | ".join(quality.get("issues", []))
        row["deployment_http_status"] = http_status
        row["deployment_check_attempts"] = str(attempts)
        print(f'{row.get("Name", url)}: {status} (HTTP {http_status or "n/a"})', flush=True)

    columns = list(dict.fromkeys(
        ["live_status", "quality_score", "quality_status", "quality_issues",
         "deployment_http_status", "deployment_check_attempts"]
        + [key for row in rows for key in row]
    ))
    directory = RES.parent
    write_csv(RES, rows, columns)
    live = [row for row in rows if row.get("live_status") == "live"]
    needs_review = [row for row in rows if row.get("live_status") == "needs_review"]
    not_live = [row for row in rows if row.get("live_status") != "live" and row.get("live_status") != "needs_review"]
    write_csv(directory / "live_leads.csv", live, columns)
    write_csv(directory / "needs_review.csv", needs_review, columns)
    write_csv(directory / "not_live_leads.csv", not_live, columns)

    batches = sorted({row.get("batch") or "1" for row in rows}, key=lambda value: int(value))
    for batch in batches:
        batch_rows = [row for row in rows if (row.get("batch") or "1") == batch]
        write_csv(directory / f"batch_{batch}_live.csv", [row for row in batch_rows if row.get("live_status") == "live"], columns)

    print(f"Deployment report: {len(live)} live, {len(needs_review)} need review, {len(not_live)} not live")
    if not_live or needs_review:
        raise SystemExit("One or more websites did not pass live deployment verification; see results CSV and reports.")


if __name__ == "__main__":
    main()
