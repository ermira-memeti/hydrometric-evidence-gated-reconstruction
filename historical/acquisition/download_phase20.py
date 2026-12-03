#!/usr/bin/env python3
"""Paper 4 Phase 20: archive 2025-05-01..2025-05-30 NOAA and USGS raw JSON.

Python standard library only. No statistical model is fitted or run in this tool.
Run with --plan to inspect fixed requests without accessing the internet.
"""
import argparse
import csv
import hashlib
import json
import shutil
import sys
import time
import zipfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urljoin, urlparse
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
START = date(2025, 5, 1)
END = date(2025, 5, 30)
NOAA_STATIONS = ("8518750", "8724580", "9414290")
USGS_STATIONS = ("USGS-01491000", "USGS-01646500")
NOAA_DATA = "https://api.tidesandcurrents.noaa.gov/api/prod/datagetter"
NOAA_MD = "https://api.tidesandcurrents.noaa.gov/mdapi/prod/webapi/stations"
USGS_COLL = "https://api.waterdata.usgs.gov/ogcapi/v1/collections"
HOST_ALLOWLIST = {"api.tidesandcurrents.noaa.gov", "api.waterdata.usgs.gov"}
MAX_RESPONSE_BYTES = 18 * 1024 * 1024
MAX_PAGES_PER_TASK = 35


def checksum(data):
    return hashlib.sha256(data).hexdigest()


def now_utc():
    return datetime.now(timezone.utc).isoformat()


def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")


def official_url(url):
    p = urlparse(url)
    if p.scheme != "https" or p.hostname not in HOST_ALLOWLIST or p.username or p.password or p.fragment:
        raise ValueError("Rejected source URL (HTTPS and official hosts only): " + url[:200])
    return url


def fetch_json(url, retries=3):
    official_url(url)
    last = None
    for attempt in range(retries):
        try:
            req = Request(url, headers={
                "User-Agent": "Paper4-Phase20-Public-Hydrometry-Archive/1.0 (academic public data)",
                "Accept": "application/json",
            })
            with urlopen(req, timeout=55) as resp:
                final_url = official_url(resp.geturl())
                data = resp.read(MAX_RESPONSE_BYTES + 1)
            if len(data) > MAX_RESPONSE_BYTES:
                raise ValueError("Large API response; request must be split further")
            payload = json.loads(data)
            if not isinstance(payload, dict):
                raise ValueError("Expected JSON object from API")
            if "error" in payload or "errors" in payload:
                raise ValueError("Provider reported error: " + str(payload.get("error", payload.get("errors")))[:280])
            return data, payload, final_url
        except (HTTPError, URLError, TimeoutError, OSError, ValueError, json.JSONDecodeError) as ex:
            last = ex
            if attempt + 1 < retries:
                time.sleep(attempt + 1)
    raise RuntimeError(str(last))


def date_chunks(first, last, length):
    current = first
    while current <= last:
        end = min(last, current + timedelta(days=length - 1))
        yield current, end
        current = end + timedelta(days=1)


def plan_tasks():
    tasks = []
    for station in NOAA_STATIONS:
        for first, last in date_chunks(START, END, 15):
            params = urlencode({
                "begin_date": first.strftime("%Y%m%d"),
                "end_date": last.strftime("%Y%m%d"),
                "station": station, "product": "water_level", "datum": "MSL",
                "units": "metric", "time_zone": "gmt", "format": "json",
                "application": "Paper4Phase20Hydrometry",
            })
            tasks.append({
                "provider": "NOAA", "station": station, "kind": "observations",
                "start_utc": first.isoformat(), "end_utc": last.isoformat(),
                "relpath": "NOAA/" + station + "_" + str(first) + "_" + str(last) + ".json",
                "url": NOAA_DATA + "?" + params, "key": "data", "paginated": False,
            })
        for kind, suffix in (("station_metadata", ".json"), ("datum_metadata", "/datums.json")):
            tasks.append({
                "provider": "NOAA", "station": station, "kind": kind,
                "relpath": "NOAA/" + station + "_" + kind + ".json",
                "url": NOAA_MD + "/" + station + suffix,
                "paginated": False,
            })
    for site in USGS_STATIONS:
        for first, last in date_chunks(START, END, 7):
            query = urlencode({
                "f": "json", "monitoring_location_id": site, "parameter_code": "00065",
                "datetime": first.isoformat() + "T00:00:00Z/" + last.isoformat() + "T23:59:59Z",
                "limit": 1000,
            })
            tasks.append({
                "provider": "USGS", "station": site, "kind": "continuous",
                "start_utc": first.isoformat(), "end_utc": last.isoformat(),
                "relpath": "USGS/" + site + "_" + str(first) + "_" + str(last),
                "url": USGS_COLL + "/continuous/items?" + query,
                "key": "features", "paginated": True,
            })
        tasks.append({
            "provider": "USGS", "station": site, "kind": "station_metadata",
            "relpath": "USGS/" + site + "_station.json",
            "url": USGS_COLL + "/monitoring-locations/items/" + site + "?f=json",
            "paginated": False,
        })
        tasks.append({
            "provider": "USGS", "station": site, "kind": "series_metadata",
            "relpath": "USGS/" + site + "_timeseries",
            "url": USGS_COLL + "/time-series-metadata/items?" + urlencode({
                "f": "json", "monitoring_location_id": site,
                "parameter_code": "00065", "limit": 500,
            }),
            "key": "features", "paginated": True,
        })
    return tasks


def parse_timestamp(text):
    if not isinstance(text, str):
        return None
    try:
        parsed = datetime.fromisoformat(text.replace(" ", "T").replace("Z", "+00:00"))
        return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed.astimezone(timezone.utc)
    except ValueError:
        return None


def validate_payload(task, payload):
    """Return item count and warnings; source is archived even on quality warning."""
    notices = []
    needed = task.get("key")
    if needed is not None:
        if needed not in payload or not isinstance(payload[needed], list):
            raise ValueError("Unexpected API schema; missing list '" + needed + "'")
        items = payload[needed]
    else:
        items = [payload]
    if not items:
        notices.append("NO_ITEMS_RETURNED - keep as empty; do not manufacture observations")
    if task["kind"] == "observations":
        meta = payload.get("metadata", {})
        if isinstance(meta, dict) and str(meta.get("id", task["station"])) != task["station"]:
            notices.append("STATION_ID_DIFFERENCE_IN_NOAA_METADATA")
        for r in items:
            ts = parse_timestamp(r.get("t")) if isinstance(r, dict) else None
            if ts is None:
                notices.append("NOAA_RECORD_WITH_UNPARSEABLE_TIME")
                continue
            if not (date.fromisoformat(task["start_utc"]) <= ts.date() <= date.fromisoformat(task["end_utc"])):
                notices.append("NOAA_RECORD_OUTSIDE_REQUESTED_PERIOD")
    elif task["kind"] == "continuous":
        for r in items:
            p = r.get("properties", {}) if isinstance(r, dict) else {}
            if str(p.get("monitoring_location_id", task["station"])) != task["station"]:
                notices.append("USGS_RECORD_WRONG_LOCATION")
            if str(p.get("parameter_code", "00065")) != "00065":
                notices.append("USGS_RECORD_WRONG_PARAMETER")
            ts = parse_timestamp(p.get("time"))
            if ts is None:
                notices.append("USGS_RECORD_WITH_UNPARSEABLE_TIME")
                continue
            if not (date.fromisoformat(task["start_utc"]) <= ts.date() <= date.fromisoformat(task["end_utc"])):
                notices.append("USGS_RECORD_OUTSIDE_REQUESTED_PERIOD")
    # Deduplicate identical notice text; numbers are audited later from the raw file.
    return len(items), sorted(set(notices))


def next_page(payload, current):
    links = payload.get("links")
    if not isinstance(links, list):
        return None
    for link in links:
        if isinstance(link, dict) and link.get("rel") == "next" and link.get("href"):
            return official_url(urljoin(current, link["href"]))
    return None


def validate_frozen_package():
    config_path = ROOT / "FROZEN_CONFIG.json"
    conf = json.loads(config_path.read_text(encoding="utf-8"))
    if conf.get("source_interval_utc_start") != str(START) or conf.get("source_interval_utc_end") != str(END):
        raise ValueError("Frozen evaluation dates mismatch downloader")
    if checksum((ROOT / "PROTOCOL_FROZEN.md").read_bytes()) != conf["protocol_sha256"]:
        raise ValueError("Frozen scientific protocol has changed")
    for name, expected in conf["frozen_input_sha256"].items():
        p = ROOT / "frozen_inputs" / name
        if not p.is_file() or checksum(p.read_bytes()) != expected:
            raise ValueError("Changed or missing frozen previous-study artifact: " + name)
    return conf


def collect_task(task, raw_folder, entries, failures, warnings, fetch=fetch_json):
    url = task["url"]
    seen = set()
    page = 0
    while url:
        page += 1
        if page > MAX_PAGES_PER_TASK or url in seen:
            failures.append({"task": task["relpath"], "url": url, "reason": "Cyclic or excessive pagination"})
            return
        seen.add(url)
        try:
            raw, payload, final_url = fetch(url)
            official_url(final_url)
            count, notices = validate_payload(task, payload)
            filename = (task["relpath"] + "_page" + str(page).zfill(3) + ".json") if task.get("paginated") else task["relpath"]
            target = raw_folder / filename
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists():
                raise FileExistsError("Evidence file exists; refusing overwrite")
            target.write_bytes(raw)
            entry = {
                "provider": task["provider"], "station": task["station"],
                "kind": task["kind"], "window_start": task.get("start_utc", ""),
                "window_end": task.get("end_utc", ""), "file": "raw/" + filename,
                "url": url, "final_url": final_url,
                "sha256": checksum(raw), "bytes": len(raw), "item_count": count,
                "retrieved_utc": now_utc(), "page": page, "warnings": notices,
            }
            entries.append(entry)
            if notices:
                warnings.append({"file": entry["file"], "notices": notices})
            print("  OK {:<4} {:<15} {:<17} {:>5} items".format(task["provider"], task["station"], task["kind"], count), flush=True)
            next_url = next_page(payload, final_url) if task.get("paginated") else None
            if next_url is None and task.get("paginated"):
                total = payload.get("numberMatched")
                returned = payload.get("numberReturned")
                if isinstance(total, int) and isinstance(returned, int) and total > returned and page == 1:
                    warnings.append({"file": entry["file"], "notices": ["API_INDICATES_MORE_DATA_BUT_HAS_NO_NEXT_LINK"]})
            url = next_url
        except Exception as exc:
            failures.append({"task": task["relpath"], "url": url, "reason": str(exc)[:400]})
            print("  ERROR {}: {}".format(task["relpath"], str(exc)[:230]), flush=True)
            return


def build_archive(out_root=None, fetch=fetch_json):
    config = validate_frozen_package()
    out_root = Path(out_root or ROOT)
    output_dir = out_root / "phase20_output"
    upload_zip = out_root / "P4_20_results_to_upload.zip"
    if output_dir.exists() or upload_zip.exists():
        raise FileExistsError("Prior Phase20 output exists. Move or rename the old output and ZIP before rerunning, to keep evidence immutable.")
    output_dir.mkdir(parents=True)
    tasks = plan_tasks()
    write_json(output_dir / "frozen_request_plan.json", {
        "created_utc": now_utc(), "test_period": [str(START), str(END)],
        "all_2025_measurements_sealed_for_evaluation": True,
        "tasks": tasks, "frozen_config_sha256": checksum((ROOT / "FROZEN_CONFIG.json").read_bytes()),
    })
    # Package a verifiable copy of the frozen protocol, settings and prior-study source.
    shutil.copy2(ROOT / "PROTOCOL_FROZEN.md", output_dir / "PROTOCOL_FROZEN.md")
    shutil.copy2(ROOT / "FROZEN_CONFIG.json", output_dir / "FROZEN_CONFIG.json")
    shutil.copytree(ROOT / "frozen_inputs", output_dir / "frozen_inputs")
    entries, failures, warnings = [], [], []
    for task in tasks:
        collect_task(task, output_dir / "raw", entries, failures, warnings, fetch=fetch)
    for entry in entries:
        if checksum((output_dir / entry["file"]).read_bytes()) != entry["sha256"]:
            failures.append({"task": entry["file"], "url": entry["url"], "reason": "POSTWRITE_SHA256_MISMATCH"})
    complete = not failures
    # Structural and source warnings are not erased by an otherwise successful network request.
    manifest = {
        "project": "Paper 4 - Phase 20: May 2025 sealed historical evaluation acquisition",
        "role": "RAW_PUBLIC_API_ONLY_NO_MODEL_EVALUATION",
        "created_utc": now_utc(), "window_start": str(START), "window_end": str(END),
        "station_count": 5, "task_count": len(tasks), "tasks_completed_without_errors": len(tasks) - len(set(f["task"] for f in failures)),
        "raw_files_archived": len(entries),
        "raw_observation_items_not_deduplicated": sum(e["item_count"] for e in entries if e["kind"] in ("observations", "continuous")),
        "status": "COMPLETE" if complete and not warnings else ("COMPLETE_WITH_WARNINGS" if complete else "INCOMPLETE"),
        "entries": entries, "failures": failures, "warnings": warnings,
        "frozen_config_sha256": checksum((ROOT / "FROZEN_CONFIG.json").read_bytes()),
        "research_cautions": [
            "Historical May 2025 is sealed evaluation data. No calibration, method selection or threshold adjustment on these records.",
            "Two providers only: NOAA and USGS. EA is unavailable as the same historical date range via the prior near-real-time API.",
            "Do not join stations or different time-series identities, gage datums, or units.",
            "Raw API archive does not certify independent physical measurement accuracy; missing natural ground truth is never imputed for scoring.",
        ],
    }
    write_json(output_dir / "acquisition_manifest.json", manifest)
    with (output_dir / "file_checksums.csv").open("w", encoding="utf-8", newline="") as fh:
        fields = ("provider", "station", "kind", "window_start", "window_end", "file", "sha256", "bytes", "item_count", "retrieved_utc", "url", "final_url")
        writer = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(entries)
    summary = (
        "Paper 4 - Phase 20 | MAY 2025 independent-season RAW acquisition\n"
        + "Status: {}\n".format(manifest["status"])
        + "Archived JSON files: {}\n".format(len(entries))
        + "Observation items (before deduplication/eligibility checks): {}\n".format(manifest["raw_observation_items_not_deduplicated"])
        + "Failed source requests: {}\n".format(len(failures))
        + "Source warnings: {}\n".format(len(warnings))
        + "No model was evaluated here. Upload the ZIP to permit an independent audit.\n"
    )
    (output_dir / "RUN_SUMMARY.txt").write_text(summary, encoding="utf-8")
    with zipfile.ZipFile(upload_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=7) as z:
        for file in sorted(output_dir.rglob("*")):
            if file.is_file():
                z.write(file, "phase20_output/" + file.relative_to(output_dir).as_posix())
    with zipfile.ZipFile(upload_zip) as z:
        if z.testzip():
            raise ValueError("ZIP CRC failed after creation")
    print("\n" + summary, flush=True)
    print("UPLOAD THIS FILE: " + str(upload_zip), flush=True)
    return manifest, upload_zip


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", action="store_true", help="Print fixed request plan; no network")
    args = parser.parse_args(argv)
    try:
        validate_frozen_package()
        if args.plan:
            tasks = plan_tasks()
            print(json.dumps({"period": [str(START), str(END)], "task_count": len(tasks),
                              "NOAA": sum(t["provider"] == "NOAA" for t in tasks),
                              "USGS": sum(t["provider"] == "USGS" for t in tasks),
                              "urls": [t["url"] for t in tasks]}, indent=2))
            return 0
        manifest, _ = build_archive()
        return 0 if manifest["status"] == "COMPLETE" else 1
    except Exception as e:
        print("FATAL: " + str(e), file=sys.stderr, flush=True)
        return 2


if __name__ == "__main__":
    sys.exit(main())
