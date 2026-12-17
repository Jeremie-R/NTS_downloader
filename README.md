# NTS Episode Downloader

Download NTS episodes as tagged MP3s for personal, offline listening —
for a flight, a train, or anywhere without a connection.

Unofficial. Not affiliated with NTS. Please support NTS and the artists;
this is for listening to episodes you could already stream, offline.

## Why not a web page?

The previous version ran entirely in the browser. That kept breaking:
episode audio is served by SoundCloud/Mixcloud as signed HLS streams, and
browsers block the cross-origin requests needed to fetch and convert them,
so every upstream change silently killed it.

This version runs locally and delegates extraction to
[yt-dlp](https://github.com/yt-dlp/yt-dlp), which ships a maintained
`nts.live` extractor. When NTS or SoundCloud changes something, updating
yt-dlp is usually the whole fix:

```bash
pip install -U yt-dlp
```

## Setup

Requires Python 3.10+ and [ffmpeg](https://ffmpeg.org/) on your PATH
(macOS: `brew install ffmpeg`, Debian/Ubuntu: `sudo apt install ffmpeg`).

```bash
git clone <this repo>
cd nts-downloader
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

## Use

```bash
# One or more episodes at once
python nts_download.py \
  https://www.nts.live/shows/bill-spencer/episodes/bill-spencer-8th-november-2026 \
  https://www.nts.live/shows/breakfast/episodes/breakfast-lil-c-20th-november-2026

# Choose the folder and bitrate
python nts_download.py -o ~/Music/NTS --bitrate 192 <episode-url>

# Keep the original audio (usually AAC/.m4a, no conversion)
python nts_download.py --format original <episode-url>
```

Files land in `./downloads` by default, named
`<show title> - <broadcast date>.mp3`, with title/date/genre metadata and
square artwork embedded.

### Prefer pasting links into a page?

```bash
python nts_download.py --serve
# open http://127.0.0.1:8765
```

That serves a tiny page on your own machine only (localhost); downloads
still happen locally and land in the output folder.

## Notes

- Episode audio is fetched with parallel HLS fragment downloads. Without
  that, a two-hour episode can take the better part of an hour; with it,
  a few minutes.
- A two-hour episode at the default 128 kbps is roughly 110 MB.
  `--bitrate 96` brings that to about 85 MB if space or data is tight.
- If a download fails, first try `pip install -U yt-dlp` — extractor
  fixes land there quickly.

## Tests

```bash
python -m unittest discover -s tests
```
