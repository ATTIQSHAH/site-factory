"""Review each generated demo; publish only the sites that pass the quality gate."""
import csv
import shutil
import subprocess
import sys
from pathlib import Path


RESULTS = Path("results/websites_tab.csv")
SITES = Path("sites")


def save_csv(path, rows, fields):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, restval="")
        writer.writeheader()
        writer.writerows(rows)


def main():
    if not RESULTS.is_file():
        raise SystemExit("Missing results/websites_tab.csv")
    with RESULTS.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        fields = list(reader.fieldnames or [])
        rows = list(reader)
    for field in ("review_status", "review_note", "review_report"):
        if field not in fields:
            fields.append(field)

    batched = [row for row in rows if row.get("batch")]
    if not batched:
        raise SystemExit("No generated batch found for review")
    latest = max(int(row["batch"]) for row in batched)
    batch_rows = [row for row in batched if int(row["batch"]) == latest]
    if not batch_rows:
        raise SystemExit("Latest batch contains no leads")

    approved = 0
    failures = []
    for row in batch_rows:
        name = row.get("Name", "")
        relative = (row.get("site_path") or "").strip("/")
        report = Path("review") / f"batch-{latest}" / relative if relative else Path("review") / f"batch-{latest}"

        if row.get("fetch_status") != "ok":
            note = f"Generation failed: {row.get('fetch_status', 'unknown')}"
            row["review_status"] = "failed"
            row["review_note"] = note
            row["review_report"] = ""
            failures.append(f"{name}: {note}")
            continue

        site = (SITES / relative).resolve()
        if not relative or not site.is_dir() or SITES.resolve() not in site.parents:
            note = f"Invalid or missing generated site path: {relative or '(empty)'}"
            row["review_status"] = "failed"
            row["review_note"] = note
            row["review_report"] = ""
            failures.append(f"{name}: {note}")
            continue

        command = [
            sys.executable, "review_site.py",
            "--site", str(site),
            "--report-dir", str(report),
            "--business", name,
            "--phone", row.get("Phone", ""),
            "--source-website", row.get("Website", ""),
        ]
        print(f"Reviewing {name} ({row.get('Website')})", flush=True)
        result = subprocess.run(command, check=False)
        report_path = report / "report.json"
        row["review_report"] = str(report_path)

        if result.returncode == 0:
            row["review_status"] = "passed"
            row["review_note"] = ""
            approved += 1
            continue

        row["review_status"] = "failed"
        row["review_note"] = "Quality review failed; this site's files were excluded from deployment."
        failures.append(f"{name}: quality review failed; see {report_path}")

        # A failed preview must never enter the Cloudflare deployment directory.
        if site.is_dir() and SITES.resolve() in site.parents:
            shutil.rmtree(site)

    # Persist review outcomes so the next run can retry only failed leads.
    save_csv(RESULTS, rows, fields)
    batch_csv = RESULTS.parent / f"batch_{latest}.csv"
    save_csv(batch_csv, batch_rows, fields)

    if approved == 0:
        raise SystemExit(
            "No websites passed the quality gate; deployment has been stopped.\n- "
            + "\n- ".join(failures)
        )

    print(f"Approved {approved} of {len(batch_rows)} leads in batch {latest}.")
    if failures:
        print(
            "The following leads were excluded from this deployment and remain marked for review/retry:\n- "
            + "\n- ".join(failures),
            flush=True,
        )


if __name__ == "__main__":
    main()
