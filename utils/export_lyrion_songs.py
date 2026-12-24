import argparse
import csv
import os
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List
from urllib.parse import unquote

from server import LyrionClient, Settings


def music_path(url: str) -> str:
    path = unquote(url)
    return path[7:] if path.startswith("file://") else path


def songs(client: LyrionClient) -> Iterable[Dict[str, Any]]:
    result = client.request(["", ["titles", 0, 99999, "tags:agAlyuc"]])
    tracks: List[Dict[str, Any]] = result.get("result", {}).get("titles_loop", [])
    for track in tracks:
        if track.get("url"):
            yield {
                "title": track.get("title", ""),
                "artist": track.get("artist", ""),
                "album": track.get("album", ""),
                "year": track.get("year", ""),
                "path": music_path(track["url"]),
            }


def write_csv(rows: Iterable[Dict[str, Any]], output: str) -> int:
    destination = sys.stdout if output == "-" else Path(output).open(
        "w", encoding="utf-8", newline=""
    )
    try:
        writer = csv.DictWriter(
            destination,
            fieldnames=["title", "artist", "album", "year", "path"],
        )
        writer.writeheader()
        count = 0
        for row in rows:
            writer.writerow(row)
            count += 1
        return count
    finally:
        if output != "-":
            destination.close()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Export all songs from Lyrion Music Server to CSV."
    )
    parser.add_argument(
        "-o",
        "--output",
        default="lyrion-songs.csv",
        help="CSV output path, or '-' for stdout (default: lyrion-songs.csv)",
    )
    parser.add_argument(
        "--lms-url",
        default=os.getenv(
            "LMS_URL", "http://martin-peime-j4005i-c:9000/jsonrpc.js"
        ),
        help="Lyrion JSON-RPC URL (default: LMS_URL or the configured server)",
    )
    args = parser.parse_args()

    environment = Settings.from_environment()
    settings = Settings(
        lms_url=args.lms_url.rstrip("/"),
        player_id=environment.player_id,
        request_timeout=environment.request_timeout,
    )
    try:
        count = write_csv(songs(LyrionClient(settings)), args.output)
    except RuntimeError as error:
        parser.error(str(error))
    if args.output != "-":
        print(f"Exported {count} songs to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
