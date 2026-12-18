import unittest
from types import SimpleNamespace

from anony.core.playlists import (
    bounded_tracks,
    document_to_track,
    track_to_document,
    valid_playlist_name,
)


class PlaylistHelpersTests(unittest.TestCase):
    def test_playlist_name_validation(self):
        self.assertTrue(valid_playlist_name("RoadTrip_2026"))
        self.assertTrue(valid_playlist_name("mix-1"))
        self.assertFalse(valid_playlist_name(""))
        self.assertFalse(valid_playlist_name("two words"))
        self.assertFalse(valid_playlist_name("x" * 21))
        self.assertFalse(valid_playlist_name("../unsafe"))

    def test_track_round_trip(self):
        source = SimpleNamespace(
            id="abc123", title="Test Song", url="https://youtube.com/watch?v=abc123",
            duration="03:20", duration_sec=200, thumbnail="https://img.test/cover.jpg",
            video=False,
        )
        document = track_to_document(source)
        restored = document_to_track(document, SimpleNamespace)
        self.assertEqual(restored.id, "abc123")
        self.assertEqual(restored.title, "Test Song")
        self.assertEqual(restored.duration_sec, 200)
        self.assertFalse(restored.video)

    def test_track_limits(self):
        tracks = [{"id": str(i)} for i in range(5)]
        self.assertEqual(len(bounded_tracks(tracks, 3)), 3)
        self.assertEqual(bounded_tracks(tracks, 0), [])
        self.assertEqual(len(bounded_tracks(tracks, 99)), 5)


if __name__ == "__main__":
    unittest.main()
