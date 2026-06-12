# Baiti IPTV

Curated, family-friendly live TV playlist (Saudi + Arabic kids channels) built from
[iptv-org/iptv](https://github.com/iptv-org/iptv) public streams, with an
auto-generated TV guide (EPG) via [iptv-org/epg](https://github.com/iptv-org/epg).

All streams are publicly available channels listed by iptv-org. No video is hosted
or proxied here — players connect directly to each broadcaster's stream.

## URLs (after GitHub Pages is enabled)

| What | URL |
|---|---|
| Playlist | `https://zymawy.github.io/baiti-iptv/baiti.m3u` |
| TV Guide (XMLTV) | `https://zymawy.github.io/baiti-iptv/guide.xml` |

## Use it

**TiviMate / OTT Navigator / IPTV Smarters (Android TV):**
add a playlist with the M3U URL above, and set the EPG URL to `guide.xml`.
The playlist also embeds the guide URL via `x-tvg-url`, so most players pick it up automatically.

**VLC (quick test):** `vlc playlist/baiti.m3u`

**Baiti TV app:** SmartTube is YouTube-only — for a built-in "Live TV" tab, parse
`baiti.m3u` and play entries with ExoPlayer (HLS is supported natively).
Honor `#EXTVLCOPT:http-referrer=` lines by setting the `Referer` header on the media request.

## Refresh the playlist

Stream liveness must be probed **from inside Saudi Arabia / MENA** (several channels are
geo-blocked, so GitHub's US runners would wrongly drop them). Run locally:

```bash
# 1. update sources
curl -sLo source/sa.m3u   https://iptv-org.github.io/iptv/countries/sa.m3u
curl -sLo source/kids.m3u https://iptv-org.github.io/iptv/categories/kids.m3u
curl -sLo source/ara.m3u  https://iptv-org.github.io/iptv/languages/ara.m3u

# 2. probe streams + rebuild playlist/baiti.m3u
python3 scripts/build_playlist.py

# 3. commit & push — the workflow republishes Pages and refreshes the EPG
```

Channel selection rules live at the top of `scripts/build_playlist.py`
(`SOURCES` and `EXCLUDE`).

## EPG automation

`.github/workflows/epg.yml` runs daily (and on push):

1. clones `iptv-org/epg`
2. `scripts/build_epg_channels.py` maps each `tvg-id` in `baiti.m3u` to an EPG
   source site (prefers Arabic-language sources)
3. grabs 2 days of guide data → `guide.xml`
4. publishes `baiti.m3u` + `guide.xml` to GitHub Pages

**One-time setup:** in the GitHub repo go to *Settings → Pages → Source: GitHub Actions*.

## Expectations

- Free public streams: expect occasional dead channels and quality changes —
  re-run the refresh steps when channels die.
- Some channels are geo-blocked outside MENA.
- A few channels have no EPG source (listed in the workflow logs); they still play,
  just without guide data.
