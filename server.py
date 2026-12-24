import json
import os
import random
import threading
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Dict, List, Optional
from urllib.parse import quote

from flask import Flask, Response, render_template_string, request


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
        return f"/cover/{track.get('coverid', '')}/cover.jpg"

    def cover_image(self, cover_id: str) -> tuple[bytes, str]:
        base_url = self.settings.lms_url.rsplit("/", 1)[0]
        request = urllib.request.Request(
            f"{base_url}/music/{quote(cover_id, safe='')}/cover.jpg",
            method="GET",
        )
        try:
            with urllib.request.urlopen(
                request, timeout=self.settings.request_timeout
            ) as response:
                return response.read(), response.headers.get_content_type()
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as error:
            raise RuntimeError(f"Unable to load album cover: {error}") from error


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
  <meta name="theme-color" content="#101322">
  <title>{{ title }} · MusicGame</title>
  <style>
    :root {
      color-scheme: dark;
      font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      --bg: #101322;
      --surface: rgba(28, 32, 53, .88);
      --surface-raised: #252a46;
      --border: rgba(255, 255, 255, .1);
      --text: #f8f8ff;
      --muted: #a7abc5;
      --accent: #a78bfa;
      --accent-strong: #7c3aed;
      --accent-soft: rgba(167, 139, 250, .14);
    }
    * { box-sizing: border-box; }
    body { background: var(--bg); color: var(--text); margin: 0; min-height: 100vh; overflow-x: hidden; }
    body::before { background: radial-gradient(circle at 15% 10%, rgba(124, 58, 237, .28), transparent 32rem), radial-gradient(circle at 90% 85%, rgba(37, 99, 235, .16), transparent 28rem); content: ""; inset: 0; pointer-events: none; position: fixed; z-index: -1; }
    main { margin: 0 auto; max-width: 48rem; min-height: 100svh; padding: 1.5rem max(1rem, env(safe-area-inset-right)) max(1.5rem, env(safe-area-inset-bottom)) max(1rem, env(safe-area-inset-left)); }
    .site-header { align-items: center; display: flex; justify-content: space-between; margin-bottom: clamp(2.5rem, 9vw, 5rem); }
    .brand { align-items: center; color: var(--text); display: inline-flex; font-size: 1rem; font-weight: 800; gap: .7rem; letter-spacing: -.02em; text-decoration: none; }
    .brand-mark { align-items: center; background: linear-gradient(135deg, #c4b5fd, #7c3aed); border-radius: .8rem; box-shadow: 0 .5rem 1.5rem rgba(124, 58, 237, .3); display: inline-flex; height: 2.5rem; justify-content: center; width: 2.5rem; }
    .brand-mark svg { height: 1.35rem; width: 1.35rem; }
    .eyebrow { color: var(--muted); font-size: .68rem; font-weight: 800; letter-spacing: .16em; }
    .card { backdrop-filter: blur(1.2rem); background: var(--surface); border: 1px solid var(--border); border-radius: 1.5rem; box-shadow: 0 1.5rem 5rem rgba(0, 0, 0, .22); padding: clamp(1.5rem, 6vw, 3rem); text-align: center; width: 100%; }
    h1 { font-size: clamp(2.25rem, 9vw, 4.5rem); letter-spacing: -.065em; line-height: .98; margin: 0 0 1.1rem; overflow-wrap: anywhere; }
    h2 { font-size: clamp(1.5rem, 5vw, 2rem); letter-spacing: -.04em; margin: 0; }
    p { color: var(--muted); font-size: clamp(1rem, 3vw, 1.1rem); line-height: 1.6; margin: .75rem 0; }
    .lead { margin: 0 auto; max-width: 28rem; }
    .section-label { color: var(--accent); font-size: .7rem; font-weight: 800; letter-spacing: .15em; margin: 0 0 .65rem; text-transform: uppercase; }
    form { margin-top: 2.25rem; }
    .field { margin: 0 auto 1.1rem; max-width: 28rem; text-align: left; }
    label { color: var(--muted); display: block; font-size: .78rem; font-weight: 800; letter-spacing: .04em; margin: 0 0 .45rem; text-transform: uppercase; }
    select { appearance: none; background: var(--surface-raised) url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='16' height='16' fill='none' stroke='%23a7abc5' stroke-linecap='round' stroke-linejoin='round' stroke-width='2'%3E%3Cpath d='m4 6 4 4 4-4'/%3E%3C/svg%3E") no-repeat right 1rem center; border: 1px solid var(--border); border-radius: .8rem; color: var(--text); font: inherit; font-size: 1rem; min-height: 3.4rem; padding: .75rem 2.75rem .75rem 1rem; width: 100%; }
    select:focus { border-color: var(--accent); box-shadow: 0 0 0 .2rem var(--accent-soft); outline: none; }
    button { background: linear-gradient(135deg, #a78bfa, #7c3aed); border: 0; border-radius: .8rem; box-shadow: 0 .7rem 1.5rem rgba(124, 58, 237, .25); color: white; cursor: pointer; font: inherit; font-size: 1rem; font-weight: 800; min-height: 3.4rem; padding: .85rem 1.5rem; transition: box-shadow .2s, transform .2s; width: min(100%, 28rem); }
    button:hover { box-shadow: 0 1rem 2rem rgba(124, 58, 237, .4); transform: translateY(-2px); }
    button:focus-visible { outline: 3px solid #ddd6fe; outline-offset: 3px; }
    a { color: var(--accent); }
    .back-link { display: inline-block; font-size: .9rem; font-weight: 700; margin-top: 1.5rem; text-decoration: none; }
    .back-link:hover { color: var(--text); }
    .status-pill { background: var(--accent-soft); border: 1px solid rgba(167, 139, 250, .25); border-radius: 99rem; color: #ddd6fe; display: inline-flex; font-size: .72rem; font-weight: 800; letter-spacing: .1em; margin-bottom: 1.4rem; padding: .45rem .8rem; text-transform: uppercase; }
    .status-pill::before { background: #86efac; border-radius: 50%; content: ""; height: .45rem; margin: .2rem .45rem 0 0; width: .45rem; }
    .details { border-collapse: collapse; margin: 1.75rem 0; table-layout: fixed; text-align: left; width: 100%; }
    .details th, .details td { border-bottom: 1px solid var(--border); overflow-wrap: anywhere; padding: .85rem 0; vertical-align: top; }
    .details th { color: var(--muted); font-size: .72rem; letter-spacing: .08em; text-transform: uppercase; width: 30%; }
    .details td { font-weight: 700; }
    .cover { background: var(--surface-raised); border: 1px solid var(--border); border-radius: 1rem; display: block; margin: 1.5rem auto 2rem; max-height: 24rem; max-width: 100%; object-fit: cover; padding: .35rem; }
    .error { background: rgba(248, 113, 113, .1); border: 1px solid rgba(248, 113, 113, .25); border-radius: .75rem; color: #fecaca; padding: .8rem 1rem; }
    @media (max-width: 30rem) {
      .site-header { margin-bottom: 2.5rem; }
      .eyebrow { display: none; }
      .card { border-radius: 1.1rem; }
      .details th, .details td { padding: .7rem .35rem; }
    }
  </style>
</head>
<body><main>
<header class="site-header">
  <a class="brand" href="/" aria-label="MusicGame home">
    <span class="brand-mark" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="white" stroke-linecap="round" stroke-linejoin="round" stroke-width="2"><path d="M9 18V5l10-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="16" cy="16" r="3"/></svg></span>
    <span>MusicGame</span>
  </a>
  <span class="eyebrow">Lyrion edition</span>
</header>
<section class="card">
  {% if error %}<p class="error" role="alert">{{ error }}</p>{% endif %}
  {{ content|safe }}
</section></main></body>
</html>
"""

REVEAL_PAGE = """
<span class="status-pill">Round complete</span>
<h1>The answer</h1><p>{{ playlist_name }}</p><table class="details">
  <tr><th>Title</th><td>{{ track.title or "Unknown" }}</td></tr>
  <tr><th>Artist</th><td>{{ track.artist or "Unknown" }}</td></tr>
  <tr><th>Album</th><td>{{ track.album or "Unknown" }}</td></tr>
  <tr><th>Year</th><td>{{ track.year or "Unknown" }}</td></tr>
</table>
<img class="cover" src="{{ cover_url }}" alt="Album cover">
<form action="/next" method="post">
  <input type="hidden" name="playlist_id" value="{{ playlist_id }}">
  <input type="hidden" name="player_id" value="{{ player_id }}">
  <button type="submit">Play another song</button>
</form>
<a class="back-link" href="/">Change player or song collection</a>
"""

INDEX_PAGE = """
<p class="section-label">Ready when you are</p>
<h1>Start a round</h1>
<p class="lead">Play a song and let everyone guess the title, artist, and year.</p>
<form action="/next" method="post">
  <div class="field"><label for="player">Choose a player</label>
    <select id="player" name="player_id" required>
      {% if not players %}<option value="">No players available</option>{% endif %}
      {% for player in players %}
        <option value="{{ player.id }}"{% if player.id == default_player_id %} selected{% endif %}>{{ player.name }}</option>
      {% endfor %}
    </select>
  </div>
  <div class="field"><label for="playlist">Song collection</label>
    <select id="playlist" name="playlist_id">
      <option value="">All songs</option>
      {% for playlist in playlists %}
        <option value="{{ playlist.id }}">{{ playlist.name }}</option>
      {% endfor %}
    </select>
  </div>
  <button type="submit">Play first song</button>
</form>
"""

NOW_PLAYING_PAGE = """
<span class="status-pill">Now playing</span>
<h1>Make your guess</h1>
<p>{{ playlist_name }}</p>
<p class="lead">Listen closely, then reveal the answer when your team is ready.</p>
<form action="/reveal" method="post">
  <button type="submit">Reveal answer</button>
</form>
<a class="back-link" href="/">Change player or song collection</a>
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

    @app.get("/cover/<cover_id>/cover.jpg")
    def cover(cover_id: str) -> Response:
        try:
            image, content_type = game.client.cover_image(cover_id)
        except RuntimeError as error:
            return Response(str(error), status=502, content_type="text/plain")
        return Response(image, content_type=content_type)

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
