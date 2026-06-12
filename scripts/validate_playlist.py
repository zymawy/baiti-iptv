#!/usr/bin/env python3
"""Validate every channel in baiti.m3u by decoding the stream with ffprobe.

Stricter than build_playlist.py's manifest probe: confirms the stream
actually delivers playable video, and reports resolution.

Usage:
    python3 scripts/validate_playlist.py
"""

import concurrent.futures
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLAYLIST = ROOT / "playlist" / "baiti.m3u"

TIMEOUT = 25
MAX_WORKERS = 8


def parse(path: Path):
    lines = path.read_text(encoding="utf-8").splitlines()
    i = 0
    while i < len(lines):
        if lines[i].startswith("#EXTINF"):
            name = lines[i].rsplit(",", 1)[-1].strip()
            referrer = None
            i += 1
            while i < len(lines) and lines[i].startswith("#"):
                m = re.match(r"#EXTVLCOPT:http-referrer=(.+)", lines[i])
                if m:
                    referrer = m.group(1).strip()
                i += 1
            yield name, lines[i].strip(), referrer
        i += 1


def check(entry):
    name, url, referrer = entry
    cmd = ["ffprobe", "-v", "error"]
    if referrer:
        cmd += ["-headers", f"Referer: {referrer}\r\n"]
    cmd += [
        "-select_streams", "v:0",
        "-show_entries", "stream=width,height",
        "-of", "csv=p=0", url,
    ]
    try:
        out = subprocess.run(cmd, capture_output=True, timeout=TIMEOUT, text=True)
        res = next((l for l in out.stdout.splitlines() if l.strip(",")), "")
        if out.returncode == 0 and res:
            return name, f"OK   {res.strip(',').replace(',', 'x')}"
        return name, "FAIL no video stream"
    except subprocess.TimeoutExpired:
        return name, "FAIL timeout"


def main():
    entries = list(parse(PLAYLIST))
    fails = 0
    with concurrent.futures.ThreadPoolExecutor(MAX_WORKERS) as pool:
        for name, status in pool.map(check, entries):
            print(f"  [{status:<20}] {name}")
            fails += status.startswith("FAIL")
    print(f"\n{len(entries) - fails}/{len(entries)} channels deliver video")


if __name__ == "__main__":
    main()
