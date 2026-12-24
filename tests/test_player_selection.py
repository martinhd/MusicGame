import unittest
from unittest.mock import patch

from server import LyrionClient, Settings, create_app


class PlayerSelectionTests(unittest.TestCase):
    def setUp(self):
        self.players = [
            {"playerid": "first", "name": "Kitchen"},
            {"playerid": "second", "name": "Living room"},
        ]
        self.calls = []
        self.request_patch = patch.object(LyrionClient, "request", self.lyrion_request)
        self.request_patch.start()
        self.addCleanup(self.request_patch.stop)
        self.app = create_app(Settings("http://localhost:9000/jsonrpc.js", "second", 10))
        self.client = self.app.test_client()

    def lyrion_request(self, params):
        self.calls.append(params)
        command = params[1]
        if command == ["players", 0, 99999]:
            return {"result": {"players_loop": self.players}}
        if command == ["playlists", 0, 99999]:
            return {"result": {"playlists_loop": []}}
        if command == ["titles", 0, 99999, "tags:agAlyuc"]:
            return {"result": {"titles_loop": [
                {"title": "Song", "year": 2000, "genre": "Pop", "url": "file:///song"}
            ]}}
        if command == ["playlist", "play", "file:///song"]:
            return {"result": {}}
        raise AssertionError(f"Unexpected request: {params}")

    def test_player_choices_and_configured_default(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'<option value="first">Kitchen</option>', response.data)
        self.assertIn(b'<option value="second" selected>Living room</option>', response.data)

    def test_selection_persists_and_can_change_with_cached_songs(self):
        response = self.client.post("/next", data={"player_id": "first"})
        self.assertEqual(response.status_code, 200)
        response = self.client.post("/reveal")
        self.assertIn(b'name="player_id" value="first"', response.data)
        self.assertIn(b'href="/">Change player or song collection</a>', response.data)
        self.assertEqual(self.client.post("/next", data={"player_id": "first"}).status_code, 200)
        self.assertEqual(self.client.post("/next", data={"player_id": "second"}).status_code, 200)
        plays = [call[0] for call in self.calls if call[1][0:2] == ["playlist", "play"]]
        self.assertEqual(plays, ["first", "first", "second"])
        self.assertEqual(sum(call[1][0] == "titles" for call in self.calls), 1)

    def test_disappeared_or_missing_player_cannot_start(self):
        self.players.clear()
        self.assertIn(b"No players available", self.client.get("/").data)
        self.assertEqual(self.client.post("/next", data={"player_id": "first"}).status_code, 400)
        self.assertEqual(self.client.post("/next").status_code, 400)
        self.assertFalse(any(call[1][0] == "playlist" for call in self.calls))

    def test_missing_field_uses_configured_player(self):
        self.assertEqual(self.client.post("/next").status_code, 200)
        self.assertIn(["second", ["playlist", "play", "file:///song"]], self.calls)

    def test_missing_field_without_configured_player_uses_first(self):
        app = create_app(Settings("http://localhost:9000/jsonrpc.js", None, 10))
        self.assertEqual(app.test_client().post("/next").status_code, 200)
        self.assertIn(["first", ["playlist", "play", "file:///song"]], self.calls)

    def test_player_list_errors_are_visible(self):
        with patch.object(LyrionClient, "players", side_effect=RuntimeError("Connection failed")):
            response = self.client.get("/")
            self.assertEqual(response.status_code, 503)
            self.assertIn(b"Connection failed", response.data)
            self.assertEqual(self.client.post("/next", data={"player_id": "first"}).status_code, 503)

    def test_cover_url_uses_musicgame_proxy(self):
        client = LyrionClient(Settings("http://localhost:9000/jsonrpc.js", None, 10))
        self.assertEqual(
            client.cover_url({"coverid": "833bed84"}),
            "/cover/833bed84/cover.jpg",
        )


if __name__ == "__main__":
    unittest.main()
