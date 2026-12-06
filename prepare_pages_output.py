"""Build Cloudflare Pages output from websites that passed offline review."""
import csv
import html
import shutil
from pathlib import Path, PurePosixPath


def approved_site_paths(results_csv: Path):
    """Return unique, safe site paths for rows marked as quality-approved."""
    with results_csv.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))

    paths = []
    seen = set()
    for row in rows:
        if (row.get("review_status") or "").strip().lower() != "passed":
            continue
        raw_path = (row.get("site_path") or "").strip().strip("/")
        if not raw_path:
            continue

        relative = PurePosixPath(raw_path)
        if relative.is_absolute() or ".." in relative.parts or not relative.parts:
            raise ValueError(f"Unsafe approved site path: {raw_path}")
        normalized = relative.as_posix()
        if normalized not in seen:
            seen.add(normalized)
            paths.append((normalized, (row.get("Name") or normalized).strip()))

    return paths


def prepare_pages_output(
    results_csv: Path = Path("results/websites_tab.csv"),
    sites_dir: Path = Path("sites"),
    output_dir: Path = Path("pages-output"),
):
    """Copy only approved site folders into a clean Pages build directory."""
    if not results_csv.is_file():
        raise FileNotFoundError(f"Missing results CSV: {results_csv}")

    source_root = sites_dir.resolve()
    approved = approved_site_paths(results_csv)
    if not approved:
        raise RuntimeError("No websites have passed the quality review; refusing to publish an empty site collection.")

    if output_dir.exists():
        shutil.rmtree(output_dir)
    output_dir.mkdir(parents=True)

    copied = []
    for relative, name in approved:
        source = (source_root / relative).resolve()
        if source_root not in source.parents:
            raise ValueError(f"Approved site path escapes the sites directory: {relative}")
        if not (source / "index.html").is_file():
            raise FileNotFoundError(f"Approved website is missing index.html: {relative}")

        destination = output_dir / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(source, destination)
        copied.append((relative, name))

    # Give the project root a safe landing page without listing all prospect URLs.
    (output_dir / "index.html").write_text(
        "<!doctype html>\n"
        '<html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<meta name="robots" content="noindex,nofollow">'
        "<title>Site Factory Preview Collection</title></head>"
        '<body style="font-family:system-ui,sans-serif;max-width:720px;margin:12vh auto;padding:24px;color:#222">'
        "<h1>Site Factory preview collection</h1>"
        "<p>This collection contains temporary website previews. Open the individual preview link supplied with your results.</p>"
        "</body></html>\n",
        encoding="utf-8",
    )

    print(f"Prepared {len(copied)} quality-approved websites in {output_dir}:")
    for relative, name in copied:
        print(f"- {name}: /{relative}/")
    return copied


if __name__ == "__main__":
    prepare_pages_output()
