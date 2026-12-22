import re
import unittest
from pathlib import Path

from place import HEADING_KEYS, PLACE_KEY, SPACE, SPACE_DIM
from rows import TASK_KEYS

LAYOUT = Path(__file__).resolve().parent.parent / "sidebar-layout.toml"


class LayoutTests(unittest.TestCase):
    def test_the_layout_draws_each_token_that_the_plugin_publishes(self):
        drawn = set(re.findall(r'token = "\$(\w+)"', LAYOUT.read_text(encoding="utf-8")))
        published = {*HEADING_KEYS, *TASK_KEYS, SPACE, SPACE_DIM}
        # PLACE_KEY is only for the sort. The claude-kanban plugin publishes board.
        self.assertEqual(drawn - {"board"}, published - {PLACE_KEY})
