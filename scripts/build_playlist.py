#!/usr/bin/env python3
"""Build a curated baiti.m3u from iptv-org source playlists.

Parses source M3U files, probes each stream for liveness, and writes
only working channels to the output playlist. Re-run any time to
refresh the playlist (dead streams get dropped automatically).

Usage:
    python3 scripts/build_playlist.py [--skip-probe]
"""

import argparse
import concurrent.futures
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE_DIR = ROOT / "source"
OUTPUT = ROOT / "playlist" / "baiti.m3u"

PROBE_TIMEOUT = 12  # seconds per stream
MAX_WORKERS = 16

# (source file, predicate on channel) -> output group
# Saudi playlist: take everything family-friendly; Arabic playlist: kids only.
SOURCES = [
    ("sa.m3u", None),          # keep original group-title
    ("ara.m3u", "Kids"),       # only group-title="Kids"
]

# Channels to always exclude (case-insensitive substring of name)
EXCLUDE = ["radio"]


@dataclass
class Channel:
    extinf: str
    url: str
    name: str
    group: str
    extra_lines: list = field(default_factory=list)  # EXTVLCOPT etc.

    @property
    def headers(self):
        """Extract http headers needed for probing (referrer/user-agent)."""
        hdrs = []
        for line in self.extra_lines:
            m = re.match(r"#EXTVLCOPT:http-referrer=(.+)", line)
            if m:
                hdrs += ["-e", m.group(1).strip()]
            m = re.match(r"#EXTVLCOPT:http-user-agent=(.+)", line)
            if m:
                hdrs += ["-A", m.group(1).strip()]
        return hdrs


def parse_m3u(path: Path) -> list[Channel]:
    channels = []
    lines = path.read_text(encoding="utf-8").splitlines()
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if line.startswith("#EXTINF"):
            extinf = line
            extra = []
            i += 1
            while i < len(lines) and lines[i].startswith("#"):
                extra.append(lines[i].strip())
                i += 1
            if i >= len(lines):
                break
            url = lines[i].strip()
            name = extinf.rsplit(",", 1)[-1].strip()
            m = re.search(r'group-title="([^"]*)"', extinf)
            group = m.group(1) if m else "Undefined"
            channels.append(Channel(extinf, url, name, group, extra))
        i += 1
    return channels


def probe(ch: Channel) -> bool:
    """Return True if the stream responds with an HLS manifest."""
    cmd = [
        "curl", "-sL", "--max-time", str(PROBE_TIMEOUT),
        "-o", "-", "--range", "0-2047", *ch.headers, ch.url,
    ]
    try:
        out = subprocess.run(cmd, capture_output=True, timeout=PROBE_TIMEOUT + 3)
        body = out.stdout[:2048].decode("utf-8", errors="replace")
        return "#EXTM3U" in body
    except (subprocess.TimeoutExpired, OSError):
        return False


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-probe", action="store_true",
                        help="include all channels without liveness check")
    args = parser.parse_args()

    candidates: list[Channel] = []
    seen_urls = set()
    for fname, group_filter in SOURCES:
        path = SOURCE_DIR / fname
        if not path.exists():
            print(f"warning: {path} missing, skipping", file=sys.stderr)
            continue
        for ch in parse_m3u(path):
            if group_filter and group_filter not in ch.group.split(";"):
                continue
            if any(x in ch.name.lower() for x in EXCLUDE):
                continue
            if ch.url in seen_urls:
                continue
            seen_urls.add(ch.url)
            candidates.append(ch)

    print(f"{len(candidates)} candidate channels")

    if args.skip_probe:
        alive = candidates
    else:
        alive = []
        with concurrent.futures.ThreadPoolExecutor(MAX_WORKERS) as pool:
            results = pool.map(probe, candidates)
            for ch, ok in zip(candidates, results):
                status = "OK  " if ok else "DEAD"
                print(f"  [{status}] {ch.name}")
                if ok:
                    alive.append(ch)
        print(f"{len(alive)}/{len(candidates)} streams alive")

    alive.sort(key=lambda c: (c.group, c.name.lower()))

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT.open("w", encoding="utf-8") as f:
        f.write('#EXTM3U x-tvg-url="https://zymawy.github.io/baiti-iptv/guide.xml"\n')
        for ch in alive:
            f.write(ch.extinf + "\n")
            for line in ch.extra_lines:
                f.write(line + "\n")
            f.write(ch.url + "\n")
    print(f"wrote {OUTPUT} ({len(alive)} channels)")


if __name__ == "__main__":
    main()
