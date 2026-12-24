import io
import unittest

from utils.remove_hash_lines import remove_hash_lines


class RemoveHashLinesTests(unittest.TestCase):
    def test_removes_only_lines_starting_with_hash(self):
        source = io.StringIO("# comment\nsong.mp3\n  # not a comment\n")
        destination = io.StringIO()

        removed = remove_hash_lines(source, destination)

        self.assertEqual(removed, 1)
        self.assertEqual(destination.getvalue(), "song.mp3\n  # not a comment\n")

    def test_preserves_line_endings_and_empty_input(self):
        source = io.StringIO("# first\r\nsong.mp3\r\n")
        destination = io.StringIO()

        remove_hash_lines(source, destination)

        self.assertEqual(destination.getvalue(), "song.mp3\r\n")


if __name__ == "__main__":
    unittest.main()
