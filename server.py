import json
import os
import random
import threading
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from flask import Flask, render_template_string, request


DEFAULT_LMS_URL = "http://localhost:9000/jsonrpc.js"
EXCLUDED_GENRES = {
    "Hörbuch",
    "Audiobook",
    "Unknown",
    "Speech",
    "Classical",
    "Comedy",
    "Keine Stilrichtung",
    "Audiobuch",
    "Humor",
}


@dataclass(frozen=True)
class Settings:
    lms_url: str
    player_id: Optional[str]
    request_timeout: float

    @classmethod
    def from_environment(cls) -> "Settings":
        timeout = float(os.getenv("LMS_REQUEST_TIMEOUT", "10"))
        return cls(
            lms_url=os.getenv("LMS_URL", DEFAULT_LMS_URL).rstrip("/"),
            player_id=os.getenv("LMS_PLAYER_ID") or None,
            request_timeout=timeout,
        )


class LyrionClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def request(self, params: List[Any]) -> Dict[str, Any]:
        payload = json.dumps(
            {"id": random.randint(1, 1000000), "method": "slim.request", "params": params}
        ).encode("utf-8")
        request = urllib.request.Request(
            self.settings.lms_url,
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(
                request, timeout=self.settings.request_timeout
            ) as response:
                result = json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, ValueError) as error:
            raise RuntimeError(f"Unable to reach Lyrion Music Server: {error}") from error

        if not isinstance(result, dict) or "error" in result:
            raise RuntimeError("Lyrion Music Server returned an invalid response")
        return result

    def players(self) -> List[Dict[str, str]]:
        result = self.request(["", ["players", 0, 99999]])
        players = result.get("result", {}).get("players_loop", [])
        return [
            {"id": str(player["playerid"]), "name": str(player.get("name") or player["playerid"])}
            for player in players
            if player.get("playerid")
        ]

    def titles(self) -> List[Dict[str, Any]]:
        result = self.request(["", ["titles", 0, 99999, "tags:agAlyuc"]])
        tracks = result.get("result", {}).get("titles_loop", [])
        return [
            track
            for track in tracks
            if _valid_track(track)
        ]

    def playlists(self) -> List[Dict[str, str]]:
        result = self.request(["", ["playlists", 0, 99999]])
        playlists = result.get("result", {}).get("playlists_loop", [])
        return [
            {"id": str(playlist["id"]), "name": str(playlist["playlist"])}
            for playlist in playlists
            if playlist.get("id") is not None and playlist.get("playlist")
        ]

    def playlist_tracks(self, playlist_id: str) -> List[Dict[str, Any]]:
        result = self.request(
            ["", ["playlists", "tracks", 0, 99999, f"playlist_id:{playlist_id}", "tags:agAlyuc"]]
        )
        tracks = result.get("result", {}).get("playlisttracks_loop", [])
        return [
            track
            for track in tracks
            if _valid_track(track)
        ]

    def play(self, player_id: str, track: Dict[str, Any]) -> None:
        self.request([player_id, ["playlist", "play", track["url"]]])

    def cover_url(self, track: Dict[str, Any]) -> str:
        base_url = self.settings.lms_url.rsplit("/", 1)[0]
        return f"{base_url}/music/{track.get('coverid', '')}/cover.jpg"


def _valid_track(track: Dict[str, Any]) -> bool:
    try:
        year = int(track.get("year", 0))
    except (TypeError, ValueError):
        return False
    return year > 1940 and track.get("genre") not in EXCLUDED_GENRES


class Game:
    def __init__(self, client: LyrionClient) -> None:
        self.client = client
        self.player_id: Optional[str] = None
        self.tracks_by_playlist: Dict[Optional[str], List[Dict[str, Any]]] = {}
        self.current_track: Optional[Dict[str, Any]] = None
        self.current_playlist_id: Optional[str] = None
        self.current_playlist_name = "All songs"
        self.lock = threading.Lock()

    def next_track(
        self, playlist_id: Optional[str], playlist_name: str = "All songs",
        player_id: Optional[str] = None,
    ) -> None:
        with self.lock:
            if not player_id:
                raise RuntimeError("No Lyrion player is configured or available")
            if playlist_id not in self.tracks_by_playlist:
                self.tracks_by_playlist[playlist_id] = (
                    self.client.playlist_tracks(playlist_id)
                    if playlist_id
                    else self.client.titles()
                )
            tracks = self.tracks_by_playlist[playlist_id]
            if not tracks:
                raise RuntimeError("No eligible tracks were found")
            track = random.choice(tracks)
            self.client.play(player_id, track)
            self.player_id = player_id
            self.current_playlist_id = playlist_id
            self.current_playlist_name = playlist_name
            self.current_track = track


PAGE = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{{ title }} · MusicGame</title>
  <style>
    :root { color-scheme: dark; font-family: system-ui, sans-serif; }
    * { box-sizing: border-box; }
    body { background: #111827; color: #f9fafb; margin: 0; min-height: 100vh; overflow-x: hidden; }
    main { display: grid; min-height: 100svh; place-items: center; padding: max(1rem, env(safe-area-inset-top)) max(1rem, env(safe-area-inset-right)) max(1rem, env(safe-area-inset-bottom)) max(1rem, env(safe-area-inset-left)); }
    .card { background: #1f2937; border: 1px solid #374151; border-radius: 1rem; max-width: 42rem; padding: clamp(1.25rem, 5vw, 2rem); text-align: center; width: 100%; }
    h1 { font-size: clamp(2rem, 12vw, 4rem); line-height: 1.1; margin: 0 0 1rem; overflow-wrap: anywhere; }
    p { color: #d1d5db; font-size: clamp(1rem, 4vw, 1.15rem); line-height: 1.5; }
    form { margin-top: 1.5rem; }
    label, select { display: block; margin: 0 auto .75rem; max-width: 22rem; text-align: left; width: 100%; }
    label { color: #d1d5db; font-weight: 700; }
    select { background: #111827; border: 1px solid #4b5563; border-radius: .6rem; color: #f9fafb; font-size: 1.05rem; min-height: 3.25rem; padding: .75rem; }
    button { background: #8b5cf6; border: 0; border-radius: .6rem; color: white; cursor: pointer; font-size: 1.15rem; font-weight: 700; min-height: 3.25rem; padding: .85rem 1.5rem; width: min(100%, 22rem); }
    button:hover { background: #7c3aed; } button:focus-visible { outline: 3px solid #c4b5fd; outline-offset: 3px; }
    a { color: #c4b5fd; }
    table { border-collapse: collapse; margin: 1.5rem auto; table-layout: fixed; text-align: left; width: 100%; }
    th, td { border-bottom: 1px solid #374151; overflow-wrap: anywhere; padding: .8rem; vertical-align: top; } th { color: #c4b5fd; width: 35%; }
    img { border-radius: .5rem; height: auto; max-height: 20rem; max-width: 100%; object-fit: cover; }
    .error { color: #fca5a5; }
    @media (max-width: 30rem) {
      .card { border-radius: .75rem; }
      th, td { padding: .65rem .45rem; }
    }
  </style>
</head>
<body><main><section class="card">
  {% if error %}<p class="error" role="alert">{{ error }}</p>{% endif %}
  {{ content|safe }}
</section></main></body>
</html>
"""

REVEAL_PAGE = """
<h1>Answer</h1><p>{{ playlist_name }}</p><table>
  <tr><th>Title</th><td>{{ track.title or "Unknown" }}</td></tr>
  <tr><th>Artist</th><td>{{ track.artist or "Unknown" }}</td></tr>
  <tr><th>Album</th><td>{{ track.album or "Unknown" }}</td></tr>
  <tr><th>Year</th><td>{{ track.year or "Unknown" }}</td></tr>
</table>
<img src="{{ cover_url }}" alt="Album cover">
<form action="/next" method="post">
  <input type="hidden" name="playlist_id" value="{{ playlist_id }}">
  <input type="hidden" name="player_id" value="{{ player_id }}">
  <button type="submit">Play next song</button>
</form>
<p><a href="/">Change player or song collection</a></p>
"""

INDEX_PAGE = """
<h1>MusicGame</h1>
<p>Play a song and let everyone guess the title, artist, and year.</p>
<form action="/next" method="post">
  <label for="player">Player</label>
  <select id="player" name="player_id" required>
    {% if not players %}<option value="">No players available</option>{% endif %}
    {% for player in players %}
      <option value="{{ player.id }}"{% if player.id == default_player_id %} selected{% endif %}>{{ player.name }}</option>
    {% endfor %}
  </select>
  <label for="playlist">Song collection</label>
  <select id="playlist" name="playlist_id">
    <option value="">All songs</option>
    {% for playlist in playlists %}
      <option value="{{ playlist.id }}">{{ playlist.name }}</option>
    {% endfor %}
  </select>
  <button type="submit">Play next song</button>
</form>
"""

NOW_PLAYING_PAGE = """
<h1>Now playing</h1>
<p>{{ playlist_name }}</p>
<p>Make your guess, then reveal the answer.</p>
<form action="/reveal" method="post">
  <button type="submit">Reveal answer</button>
</form>
<p><a href="/">Change player or song collection</a></p>
"""


def create_app(settings: Optional[Settings] = None) -> Flask:
    app = Flask(__name__)
    game = Game(LyrionClient(settings or Settings.from_environment()))

    def page(title: str, content: str, error: Optional[str] = None) -> str:
        return render_template_string(PAGE, title=title, content=content, error=error)

    @app.get("/")
    def index() -> str:
        try:
            playlists = game.client.playlists()
            players = game.client.players()
        except RuntimeError as error:
            return page("Error", "<h1>Music server unavailable</h1>", str(error)), 503
        content = render_template_string(
            INDEX_PAGE, playlists=playlists, players=players,
            default_player_id=game.client.settings.player_id,
        )
        return page("Ready", content)

    @app.post("/next")
    def next_song() -> str:
        playlist_id = request.form.get("playlist_id") or None
        player_id = request.form.get("player_id") or None
        playlist_name = "All songs"
        try:
            players = game.client.players()
        except RuntimeError as error:
            return page("Error", "<h1>Music server unavailable</h1>", str(error)), 503
        if not player_id:
            player_id = game.client.settings.player_id or (players[0]["id"] if players else None)
        if not player_id or not any(player["id"] == player_id for player in players):
            return page(
                "Error", "<h1>Player unavailable</h1>",
                "The selected player is not available",
            ), 400
        if playlist_id:
            try:
                playlist = next(
                    playlist
                    for playlist in game.client.playlists()
                    if playlist["id"] == playlist_id
                )
            except (RuntimeError, StopIteration) as error:
                message = (
                    str(error)
                    if isinstance(error, RuntimeError)
                    else "The selected playlist is not available"
                )
                return page("Error", "<h1>Playlist unavailable</h1>", message), 400
            playlist_name = playlist["name"]
        try:
            game.next_track(playlist_id, playlist_name, player_id)
        except RuntimeError as error:
            return page("Error", "<h1>Music server unavailable</h1>", str(error)), 503
        content = render_template_string(
            NOW_PLAYING_PAGE, playlist_name=game.current_playlist_name
        )
        return page("Now playing", content)

    @app.post("/reveal")
    def reveal() -> str:
        if not game.current_track:
            return page("No song", "<h1>No song selected</h1>", "Start a round first."), 409
        track = game.current_track
        content = render_template_string(
            REVEAL_PAGE,
            track=track,
            cover_url=game.client.cover_url(track),
            playlist_id=game.current_playlist_id or "",
            player_id=game.player_id or "",
            playlist_name=game.current_playlist_name,
        )
        return page("Answer", content)

    @app.get("/health")
    def health() -> Dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()

if __name__ == "__main__":
    app.run(
        host=os.getenv("HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", "8050")),
    )
