# MusicGame

MusicGame plays a random song from a [Lyrion Music Server](https://lyrion.org/)
without showing its details. Players guess the title, artist, and year, then
press **Reveal answer** to see the result and album cover.

## Run locally

```powershell
python -m pip install -r requirements.txt
$env:LMS_URL = "http://your-lyrion-host:9000/jsonrpc.js"
$env:LMS_PLAYER_ID = "your-player-id" # optional: uses the first available player otherwise
python server.py
```

Open <http://localhost:8050>. The server listens on port `8050` by default.
Use `PORT`, `HOST`, and `LMS_REQUEST_TIMEOUT` to customize it.

When starting a round, choose a Lyrion playlist to restrict the possible
songs. **All songs** is selected by default and uses the complete eligible
library. Playlist tracks are loaded and cached the first time that playlist
is used.

Choose the Lyrion player on the start page. If `LMS_PLAYER_ID` matches an
available player, it is selected by default; otherwise the first player is
selected. Subsequent songs use the same player.

## Export the complete song list

The exporter includes every indexed song, including songs excluded from the
game, and writes the Lyrion file URL as a `/music/...` path:

```powershell
python export_lyrion_songs.py --output lyrion-songs.csv
```

The exporter defaults to the configured Lyrion server. Set `LMS_URL` or use
`--lms-url` to target another server. Use `--output -` to write CSV to
standard output.

## Remove playlist metadata lines

To remove M3U metadata lines beginning with `#`, write the cleaned playlist
to standard output or a separate file:

```powershell
python utils\remove_hash_lines.py chits.m3u --output cleaned.m3u
```

## Shuffle playlist lines

To randomly reorder every line in a playlist, write the result to standard
output or a separate file:

```powershell
python utils\shuffle_lines.py cleaned.m3u --output shuffled.m3u
```

## Run with Docker

Build and start it directly with Docker Compose:

```powershell
docker compose up --build -d
```

The Compose setup builds the local `Dockerfile`. For a manual Docker build:

```powershell
docker build -t musicgame .
docker run --rm -p 8050:8050 `
  -e LMS_URL=http://host.docker.internal:9000/jsonrpc.js `
  -e LMS_PLAYER_ID=your-player-id musicgame
```

`GET /health` is available for container health checks. Player management,
scoring, and persistent game history are not yet part of the software.
