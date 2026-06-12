#!/usr/bin/env python3
"""Generate a channels.xml for iptv-org/epg covering the channels in baiti.m3u.

Scans the site channel maps bundled in a local clone of iptv-org/epg and
picks, for each tvg-id in our playlist, the first site that carries it.

Usage:
    python3 scripts/build_epg_channels.py /path/to/epg-clone > channels.xml
"""

import re
import sys
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
PLAYLIST = ROOT / "playlist" / "baiti.m3u"

CHANNEL_RE = re.compile(
    r'<channel\s+[^>]*xmltv_id="([^"]+)"[^>]*>.*?</channel>', re.DOTALL
)


def playlist_ids() -> list[str]:
    ids = []
    for m in re.finditer(r'tvg-id="([^"]+)"', PLAYLIST.read_text(encoding="utf-8")):
        base = m.group(1).split("@")[0]  # drop feed suffix (e.g. @SD)
        if base and base not in ids:
            ids.append(base)
    return ids


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    epg_dir = Path(sys.argv[1])
    sites_dir = epg_dir / "sites"
    if not sites_dir.is_dir():
        sys.exit(f"error: {sites_dir} not found — pass a clone of iptv-org/epg")

    wanted = playlist_ids()
    found: dict[str, str] = {}

    def lang_rank(entry: str) -> int:
        m = re.search(r'lang="([^"]+)"', entry)
        lang = m.group(1) if m else ""
        return {"ar": 0, "en": 1}.get(lang, 2)

    for channels_file in sorted(sites_dir.glob("*/*.channels.xml")):
        text = channels_file.read_text(encoding="utf-8", errors="replace")
        for m in CHANNEL_RE.finditer(text):
            base = m.group(1).split("@")[0]
            if base not in wanted:
                continue
            if base not in found or lang_rank(m.group(0)) < lang_rank(found[base]):
                found[base] = m.group(0)

    missing = [i for i in wanted if i not in found]

    print('<?xml version="1.0" encoding="UTF-8"?>')
    print("<channels>")
    for cid in wanted:
        if cid in found:
            print("  " + re.sub(r"\s+", " ", found[cid]))
    print("</channels>")

    print(f"matched {len(found)}/{len(wanted)} channels", file=sys.stderr)
    for cid in missing:
        print(f"  no EPG source: {escape(cid)}", file=sys.stderr)


if __name__ == "__main__":
    main()
