import io
import unittest
from unittest.mock import patch

from utils.shuffle_lines import shuffle_lines


class ShuffleLinesTests(unittest.TestCase):
    @patch("utils.shuffle_lines.random.shuffle", side_effect=lambda lines: lines.reverse())
    def test_writes_all_lines_in_shuffled_order(self, _shuffle):
        source = io.StringIO("first\nsecond\nthird\n")
        destination = io.StringIO()

        shuffle_lines(source, destination)

        self.assertEqual(destination.getvalue(), "third\nsecond\nfirst\n")

    def test_preserves_line_endings(self):
        source = io.StringIO("first\r\nsecond\r\n")
        destination = io.StringIO()

        shuffle_lines(source, destination)

        self.assertCountEqual(destination.getvalue().splitlines(), ["first", "second"])
        self.assertEqual(destination.getvalue().count("\r\n"), 2)


if __name__ == "__main__":
    unittest.main()
