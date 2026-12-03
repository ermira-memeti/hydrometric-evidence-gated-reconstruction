#!/usr/bin/env python3
"""Paper 4 Phase 19 evidence acquisition (Python standard library only).

Fetch official water-level measurement JSON, save byte-exact responses, verify hashes,
and bundle the raw evidence. No reconstruction model is trained or evaluated here.
"""
import argparse
import csv
import hashlib
import io
import json
import os
import sys
import time
import zipfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
NOAA_SITES = ("8518750", "8724580", "9414290")
USGS_SITES = ("USGS-01491000", "USGS-01646500")
EA_STATIONS = ("1491TH", "E42196", "52157")
USGS_API = "https://api.waterdata.usgs.gov/ogcapi/v1/collections"
EA_API = "https://environment.data.gov.uk/flood-monitoring"
NOAA_API = "https://api.tidesandcurrents.noaa.gov/api/prod/datagetter"
ALLOWED_HOSTS = {"api.waterdata.usgs.gov", "environment.data.gov.uk", "api.tidesandcurrents.noaa.gov"}
MAX_RESPONSE_BYTES = 25 * 1024 * 1024
MAX_PAGES = 30


def sha256(content):
    return hashlib.sha256(content).hexdigest()


def utc_now():
    return datetime.now(timezone.utc)


def utc_date():
    return utc_now().date()


def json_bytes(data):
    return (json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")


def assert_official(url):
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in ALLOWED_HOSTS or parsed.username or parsed.password:
        raise ValueError("Disallowed source URL: " + url)


def fetch_json(url, tries=3):
    assert_official(url)
    last_error = None
    for attempt in range(tries):
        try:
            request = Request(url, headers={
                "Accept": "application/json",
                "User-Agent": "PhD-Hydrometry-Phase19-Research/1.0 (public-data archival)",
            })
            with urlopen(request, timeout=55) as r:
                final_url = r.geturl()
                assert_official(final_url)
                raw = r.read(MAX_RESPONSE_BYTES + 1)
                if len(raw) > MAX_RESPONSE_BYTES:
                    raise ValueError("Response exceeds safety size; split request")
                payload = json.loads(raw)
                if not isinstance(payload, dict):
                    raise ValueError("JSON response is not an object")
                if "error" in payload:
                    raise ValueError("Provider error: " + str(payload["error"])[:300])
                return raw, payload, final_url
        except (HTTPError, URLError, TimeoutError, ValueError, json.JSONDecodeError, OSError) as exc:
            last_error = exc
            if attempt + 1 < tries:
                time.sleep(attempt + 1)
    raise RuntimeError(str(last_error))


def day_chunks(start, end, days):
    cur = start
    while cur <= end:
        last = min(end, cur + timedelta(days=days - 1))
        yield cur, last
        cur = last + timedelta(days=1)


def generate_tasks(today):
    """Freeze request windows without seeing any new response values."""
    tasks = []
    historical_start, historical_end = date(2024, 9, 8), date(2024, 10, 5)
    for station in NOAA_SITES:
        for begin, end in day_chunks(historical_start, historical_end, 14):
            query = urlencode({
                "begin_date": begin.strftime("%Y%m%d"),
                "end_date": end.strftime("%Y%m%d"),
                "station": station, "product": "water_level", "datum": "MSL",
                "units": "metric", "time_zone": "gmt", "format": "json",
                "application": "PhDWaterLevelPhase19",
            })
            tasks.append({"provider": "NOAA", "station": station, "kind": "observations",
                          "window_start": begin.isoformat(), "window_end": end.isoformat(),
                          "file": f"NOAA/{station}_{begin}_{end}.json", "url": NOAA_API + "?" + query,
                          "must_have": "data"})
    for site in USGS_SITES:
        for begin, end in day_chunks(historical_start, historical_end, 7):
            params = urlencode({
                "f": "json", "monitoring_location_id": site, "parameter_code": "00065",
                "datetime": f"{begin.isoformat()}T00:00:00Z/{end.isoformat()}T23:59:59Z",
                "limit": 1000,
            })
            tasks.append({"provider": "USGS", "station": site, "kind": "continuous",
                          "window_start": begin.isoformat(), "window_end": end.isoformat(),
                          "file": f"USGS/{site}_{begin}_{end}",
                          "url": f"{USGS_API}/continuous/items?{params}", "must_have": "features", "paginated": True})
        site_url = f"{USGS_API}/monitoring-locations/items/{site}?f=json"
        series_url = f"{USGS_API}/time-series-metadata/items?" + urlencode({
            "f": "json", "monitoring_location_id": site, "parameter_code": "00065", "limit": 500,
        })
        tasks.extend([
            {"provider": "USGS", "station": site, "kind": "station_metadata",
             "file": f"USGS/{site}_station.json", "url": site_url},
            {"provider": "USGS", "station": site, "kind": "series_metadata",
             "file": f"USGS/{site}_timeseries", "url": series_url, "must_have": "features", "paginated": True},
        ])
    # EA stores only approximately 4 weeks in the real-time service. Use last 21 COMPLETE UTC days.
    # Pilot Nov 1-4, 2026 must be excluded from any newly claimed independent evaluation.
    ea_end = today - timedelta(days=1)
    ea_start = today - timedelta(days=21)
    for station in EA_STATIONS:
        base = f"{EA_API}/id/stations/{station}"
        tasks.extend([
            {"provider": "EA", "station": station, "kind": "station_metadata",
             "file": f"EA/{station}_station.json", "url": base},
            {"provider": "EA", "station": station, "kind": "measure_metadata",
             "file": f"EA/{station}_measures.json", "url": base + "/measures", "must_have": "items"},
        ])
        for begin, end in day_chunks(ea_start, ea_end, 7):
            params = urlencode({"startdate": begin.isoformat(), "enddate": end.isoformat(), "_limit": 10000})
            tasks.append({"provider": "EA", "station": station, "kind": "readings",
                          "window_start": begin.isoformat(), "window_end": end.isoformat(),
                          "file": f"EA/{station}_{begin}_{end}.json",
                          "url": base + "/readings?" + params, "must_have": "items", "limit_guard": 10000})
    return tasks, ea_start, ea_end


def next_link(payload):
    for link in payload.get("links", []):
        if isinstance(link, dict) and link.get("rel") == "next":
            return link.get("href")
    return None


def items_count(payload):
    for field in ("data", "features", "items"):
        if field in payload:
            val = payload[field]
            return len(val) if isinstance(val, list) else (1 if isinstance(val, dict) else 0)
    return 1


def acquire_task(task, raw_folder, entries, failures, fetch=fetch_json):
    previous_urls = set()
    url = task["url"]
    page = 0
    while url:
        page += 1
        if page > MAX_PAGES:
            failures.append({"task": task["file"], "url": url, "error": "Exceeded page limit"})
            break
        if url in previous_urls:
            failures.append({"task": task["file"], "url": url, "error": "Repeated pagination URL"})
            break
        previous_urls.add(url)
        try:
            raw, payload, final_url = fetch(url)
            needed = task.get("must_have")
            if needed and needed not in payload:
                raise ValueError(f"Unexpected payload: missing {needed}")
            count = items_count(payload)
            if task.get("limit_guard") and count >= task["limit_guard"]:
                raise ValueError("Reading count hit request limit; split the interval")
            if task.get("paginated"):
                relname = f"{task['file']}_page{page:03d}.json"
            else:
                relname = task["file"]
            path = raw_folder / relname
            path.parent.mkdir(parents=True, exist_ok=True)
            if path.exists():
                raise FileExistsError("Refusing to overwrite archived evidence " + str(path))
            path.write_bytes(raw)
            entries.append({
                "provider": task["provider"], "station": task["station"],
                "kind": task["kind"], "window_start": task.get("window_start", ""),
                "window_end": task.get("window_end", ""), "file": "raw/" + relname,
                "url": url, "final_url": final_url, "retrieved_utc": utc_now().isoformat(),
                "bytes": len(raw), "sha256": sha256(raw), "item_count": count,
                "page": page,
            })
            print(f"  OK {task['provider']:<4} {task['station']:<15} {task['kind']:<18} {count:>5} items", flush=True)
            url = next_link(payload) if task.get("paginated") else None
            if url:
                assert_official(url)
        except Exception as exc:
            failures.append({"task": task["file"], "url": url, "error": str(exc)})
            print(f"  ERROR {task['file']}: {exc}", flush=True)
            break


def build_package(today=None, out_dir=None, fetch=fetch_json):
    today = today or utc_date()
    tasks, ea_start, ea_end = generate_tasks(today)
    out_dir = Path(out_dir or ROOT / "phase19_output")
    if out_dir.exists():
        raise FileExistsError("Output folder exists; move/rename it instead of overwriting raw evidence: " + str(out_dir))
    out_dir.mkdir(parents=True)
    raw_dir = out_dir / "raw"
    manifest = {
        "project": "Paper 4 | Phase 19", "dataset_type": "REAL_PUBLIC_API_RAW_RESPONSES_IF_COMPLETE",
        "research_role": "NEW_ACQUISITION_ONLY_NOT_MODEL_VALIDATION",
        "created_utc": utc_now().isoformat(), "request_plan_frozen_before_acquisition": True,
        "historical_noaa_usgs_start": "2024-09-08", "historical_noaa_usgs_end": "2024-10-05",
        "development_window_noaa_usgs": ["2024-09-08", "2024-09-21"],
        "sealed_test_window_noaa_usgs": ["2024-09-22", "2024-10-05"],
        "ea_archived_window": [ea_start.isoformat(), ea_end.isoformat()],
        "ea_already_used_pilot": ["2026-11-01", "2026-11-04"],
        "ea_holdout_eligible_not_automatically_tested": "2026-11-05 and later; complete UTC days only",
        "research_warnings": [
            "Do not combine measurements from different stations, measures or datums.",
            "No reconstruction model fitted; no performance or accuracy result implied by acquisition.",
            "Source data may have gaps or quality flags; do not infer zero for missing entries.",
            "EA archive covers only recent weeks, and the Phase 18 Nov 1-4 dates are NOT untouched test data.",
            "No sensor uncertainty, flood stage, or independent instrument ground truth is established.",
            "USGS gage height is relative to its own local gage zero, not automatically NAVD88.",
        ],
        "source_documentation": {
            "NOAA": "https://api.tidesandcurrents.noaa.gov/api/dev",
            "USGS": "https://api.waterdata.usgs.gov/docs/ogcapi/",
            "EA": "https://environment.data.gov.uk/flood-monitoring/doc/reference",
        },
        "tasks_planned": len(tasks), "entries": [], "errors": [],
    }
    (out_dir / "frozen_request_plan.json").write_bytes(json_bytes({
        "generated_as_of_utc_date": today.isoformat(),
        "study_protocol": {k: v for k, v in manifest.items() if k not in ("entries", "errors", "created_utc")},
        "tasks": tasks,
    }))
    for task in tasks:
        acquire_task(task, raw_dir, manifest["entries"], manifest["errors"], fetch=fetch)
    for entry in manifest["entries"]:
        path = out_dir / entry["file"]
        if sha256(path.read_bytes()) != entry["sha256"]:
            raise ValueError("Archived file SHA-256 mismatch: " + str(path))
    manifest["tasks_completed"] = len(tasks) - len({e["task"] for e in manifest["errors"]})
    manifest["n_files"] = len(manifest["entries"])
    manifest["total_items_raw"] = sum(e["item_count"] for e in manifest["entries"] if e["kind"] in ("observations", "continuous", "readings"))
    manifest["status"] = "COMPLETE" if not manifest["errors"] else "INCOMPLETE"
    manifest_path = out_dir / "acquisition_manifest.json"
    manifest_path.write_bytes(json_bytes(manifest))
    with (out_dir / "file_checksums.csv").open("w", encoding="utf-8", newline="") as file:
        fields = ("provider", "station", "kind", "window_start", "window_end", "file", "sha256", "bytes", "item_count", "retrieved_utc", "url")
        writer = csv.DictWriter(file, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(manifest["entries"])
    summary = (
        f"Paper 4 - Phase 19 public acquisition\nStatus: {manifest['status']}\n"
        f"Files saved and verified: {manifest['n_files']}\n"
        f"Raw observation entries (not deduplicated): {manifest['total_items_raw']}\n"
        f"Acquisition problems: {len(manifest['errors'])}\n"
        f"EA archived dates: {ea_start} to {ea_end}\n"
        "The data were not used to train or evaluate a model. Review errors, overlap, provenance and availability after uploading.\n"
    )
    (out_dir / "RUN_SUMMARY.txt").write_text(summary, encoding="utf-8")
    print("\n" + summary, flush=True)
    if manifest["errors"]:
        print("Errors are recorded in acquisition_manifest.json; upload the ZIP even if incomplete.", flush=True)
    output_zip = out_dir.parent / "P4_19_results_to_upload.zip"
    if output_zip.exists():
        raise FileExistsError("Output ZIP exists; move it to prevent accidental overwrite: " + str(output_zip))
    with zipfile.ZipFile(output_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=7) as archive:
        for path in sorted(out_dir.rglob("*")):
            if path.is_file():
                archive.write(path, (Path("phase19_output") / path.relative_to(out_dir)).as_posix())
    with zipfile.ZipFile(output_zip) as archive:
        bad = archive.testzip()
        if bad:
            raise ValueError("ZIP verification failed: " + str(bad))
    print(f"UPLOAD THIS FILE: {output_zip}", flush=True)
    return manifest, output_zip


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", action="store_true", help="Show frozen requests; no network calls")
    parser.add_argument("--today", help="Override UTC date for test or reproducibility (YYYY-MM-DD)")
    args = parser.parse_args()
    today = date.fromisoformat(args.today) if args.today else utc_date()
    tasks, ea_start, ea_end = generate_tasks(today)
    if args.plan:
        print(json.dumps({"tasks": len(tasks), "EA_window": [str(ea_start), str(ea_end)],
                          "provider_task_counts": {p: sum(t["provider"] == p for t in tasks) for p in ("NOAA", "USGS", "EA")},
                          "request_urls": [t["url"] for t in tasks]}, indent=2))
        return 0
    try:
        manifest, _ = build_package(today)
    except Exception as exc:
        print("FATAL ERROR: " + str(exc), file=sys.stderr)
        return 2
    return 0 if manifest["status"] == "COMPLETE" else 1


if __name__ == "__main__":
    sys.exit(main())
