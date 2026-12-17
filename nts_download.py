#!/usr/bin/env python3
"""Download NTS episodes as tagged MP3s for personal, offline listening.

This is a small, local replacement for a browser-based downloader. It does
not try to reimplement NTS/SoundCloud/Mixcloud extraction in the browser
(that is what kept breaking: CORS, signed stream URLs and extractor changes).
Instead it delegates extraction to yt-dlp, which ships a maintained
``nts.live`` extractor, and uses ffmpeg to convert and tag the result.

Usage:
    python nts_download.py <episode-url> [<episode-url> ...]
    python nts_download.py --output ~/Music/NTS <episode-url>
    python nts_download.py --serve          # tiny local paste-a-link page

Requires: Python 3.10+, yt-dlp (pip install -r requirements.txt) and
ffmpeg on PATH.
"""

from __future__ import annotations

import argparse
import html
import re
import shutil
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

EPISODE_RE = re.compile(
    r"^https?://(?:www\.)?nts\.live/shows/[^/?#]+/episodes/[^/?#]+/?(?:[?#].*)?$"
)


def is_episode_url(url: str) -> bool:
    return bool(EPISODE_RE.match(url.strip()))


def clean_urls(raw: str | list[str]) -> list[str]:
    """Split pasted text / arguments into validated, de-duplicated URLs."""
    if isinstance(raw, str):
        candidates = re.split(r"[\s,]+", raw)
    else:
        candidates = raw
    urls: list[str] = []
    for candidate in candidates:
        candidate = candidate.strip()
        if candidate and candidate not in urls:
            urls.append(candidate)
    bad = [u for u in urls if not is_episode_url(u)]
    if bad:
        raise ValueError(
            "Not an NTS episode URL (expected "
            "https://www.nts.live/shows/<show>/episodes/<episode>): "
            + ", ".join(bad)
        )
    if not urls:
        raise ValueError("No episode URLs given.")
    return urls


def build_options(output_dir: Path, bitrate: int, audio_format: str) -> dict:
    options: dict = {
        "format": "bestaudio/best",
        "noplaylist": True,
        # SoundCloud serves these as many small HLS fragments; fetching
        # them in parallel is the difference between minutes and an hour.
        "concurrent_fragment_downloads": 16,
        "writethumbnail": True,
        "outtmpl": str(output_dir / "%(title)s - %(upload_date>%Y-%m-%d)s.%(ext)s"),
        "postprocessors": [
            {"key": "FFmpegMetadata", "add_metadata": True},
            {"key": "EmbedThumbnail"},
        ],
    }
    if audio_format != "original":
        options["postprocessors"].insert(
            0,
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": audio_format,
                "preferredquality": str(bitrate),
            },
        )
    return options


def download(urls: list[str], output_dir: Path, bitrate: int = 128,
             audio_format: str = "mp3") -> list[Path]:
    try:
        from yt_dlp import YoutubeDL
    except ImportError as exc:  # pragma: no cover - environment problem
        raise SystemExit(
            "yt-dlp is not installed. Run: pip install -r requirements.txt"
        ) from exc
    if audio_format != "original" and shutil.which("ffmpeg") is None:
        raise SystemExit(
            "ffmpeg is required to convert/tag audio and was not found on PATH. "
            "Install it (macOS: brew install ffmpeg, Debian/Ubuntu: "
            "sudo apt install ffmpeg), or use --format original."
        )

    output_dir.mkdir(parents=True, exist_ok=True)
    before = {p.resolve() for p in output_dir.iterdir()}
    with YoutubeDL(build_options(output_dir, bitrate, audio_format)) as ydl:
        ydl.download(urls)
    return sorted(
        p for p in output_dir.iterdir() if p.resolve() not in before and p.is_file()
    )


# --------------------------------------------------------------------------
# Optional tiny local web page: paste links, files land in the output folder.
# Bound to localhost only; it is a convenience front-end, not a public service.
# --------------------------------------------------------------------------

PAGE = """<!doctype html>
<meta charset="utf-8"><title>NTS Episode Downloader</title>
<style>body{{font-family:system-ui,sans-serif;max-width:640px;margin:3rem auto;
padding:0 1rem;line-height:1.5}}textarea{{width:100%;height:8rem}}
button{{padding:.6rem 1.2rem;font-size:1rem}}</style>
<h1>NTS Episode Downloader</h1>
<p>Paste one or more NTS episode links. Tagged MP3s are saved to
<code>{output}</code> on this computer.</p>
<form method="post" action="/download">
<textarea name="urls" placeholder="https://www.nts.live/shows/.../episodes/..."></textarea>
<p><button type="submit">Download</button></p></form>
{message}
"""


def serve(output_dir: Path, port: int, bitrate: int) -> None:
    status: list[str] = []

    class Handler(BaseHTTPRequestHandler):
        def _send(self, body: str) -> None:
            data = body.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self) -> None:  # noqa: N802 (http.server API)
            message = "".join(f"<p>{html.escape(s)}</p>" for s in status)
            self._send(PAGE.format(output=html.escape(str(output_dir)),
                                   message=message))

        def do_POST(self) -> None:  # noqa: N802
            length = int(self.headers.get("Content-Length", 0))
            form = parse_qs(self.rfile.read(length).decode())
            try:
                urls = clean_urls(form.get("urls", [""])[0])
            except ValueError as exc:
                status.append(str(exc))
                self.do_GET()
                return

            def run() -> None:
                try:
                    files = download(urls, output_dir, bitrate)
                    status.append("Done: " + ", ".join(p.name for p in files))
                except Exception as exc:  # surface it on the page, don't die
                    status.append(f"Failed: {exc}")

            threading.Thread(target=run, daemon=True).start()
            status.append(f"Downloading {len(urls)} episode(s)… refresh for status.")
            self.do_GET()

        def log_message(self, *args) -> None:  # keep the terminal quiet
            pass

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"NTS downloader at http://127.0.0.1:{port}  (Ctrl-C to stop)")
    print(f"Files will be saved to {output_dir}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Download NTS episodes as tagged MP3s (personal use)."
    )
    parser.add_argument("urls", nargs="*", help="NTS episode URL(s)")
    parser.add_argument("-o", "--output", type=Path, default=Path("downloads"),
                        help="output folder (default: ./downloads)")
    parser.add_argument("--bitrate", type=int, default=128,
                        help="MP3 bitrate in kbps (default: 128)")
    parser.add_argument("--format", choices=["mp3", "m4a", "original"],
                        default="mp3",
                        help="output format (default: mp3; 'original' keeps "
                             "the source audio, usually AAC in .m4a)")
    parser.add_argument("--serve", action="store_true",
                        help="run a tiny local web page instead of downloading")
    parser.add_argument("--port", type=int, default=8765,
                        help="port for --serve (default: 8765)")
    args = parser.parse_args(argv)

    if args.serve:
        serve(args.output, args.port, args.bitrate)
        return 0
    try:
        urls = clean_urls(args.urls)
    except ValueError as exc:
        parser.error(str(exc))
    files = download(urls, args.output, args.bitrate, args.format)
    for path in files:
        print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
