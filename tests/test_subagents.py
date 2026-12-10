import unittest

from inactivity import update_inactivity
from subagents import (
    promote_subagent_panes,
    recheck_deadline,
    status_line_above_prompt,
    subagents_still_running,
)

PROMPT = """
  some older scrollback
  ◎ 1 command · 2 monitors · 1 loop · 1 subagent still running
  ╭──────────────────────────────────────╮
  │ ❯                                    │
  ╰─────────────────────────── Grok 4.7 ─╯

  Shift+Tab:mode  │  Ctrl+.:shortcuts
"""


class SubagentLineTests(unittest.TestCase):
    def test_status_line_above_the_prompt_counts(self):
        self.assertTrue(subagents_still_running(PROMPT))
        self.assertIn("subagent", status_line_above_prompt(PROMPT))

    def test_subagent_count_without_other_work(self):
        text = PROMPT.replace(
            "◎ 1 command · 2 monitors · 1 loop · 1 subagent still running",
            "◎ 2 subagents still running",
        )
        self.assertTrue(subagents_still_running(text))

    def test_commands_monitors_and_loops_do_not_count(self):
        text = PROMPT.replace(
            "◎ 1 command · 2 monitors · 1 loop · 1 subagent still running",
            "◎ 1 command · 2 monitors · 1 loop still running",
        )
        self.assertFalse(subagents_still_running(text))
        waiting = PROMPT.replace(
            "◎ 1 command · 2 monitors · 1 loop · 1 subagent still running",
            "◎ 1 command still running · send a message to interrupt",
        )
        self.assertFalse(subagents_still_running(waiting))

    def test_a_quote_in_the_scrollback_does_not_count(self):
        text = (
            "  ◎ 1 subagent still running\n"
            "  one\n  two\n  three\n  four\n  five\n"
            + PROMPT.replace(
                "  ◎ 1 command · 2 monitors · 1 loop · 1 subagent still running\n",
                "",
            )
        )
        self.assertFalse(subagents_still_running(text))

    def test_quit_prompt_does_not_count(self):
        text = PROMPT.replace(
            "◎ 1 command · 2 monitors · 1 loop · 1 subagent still running",
            "Subagents are still running. Stop them?",
        )
        self.assertFalse(subagents_still_running(text))

    def test_missing_prompt_frame_does_not_count(self):
        self.assertFalse(subagents_still_running("◎ 1 subagent still running\n"))

    def test_promote_keeps_the_seen_flag_for_later(self):
        pane = {
            "workspace_id": "w1",
            "pane_id": "w1:p1",
            "agent": "grok",
            "agent_status": "idle",
            "focused": False,
            "agent_session": {"kind": "id", "value": "session-1"},
        }
        seen = update_inactivity(["w1"], [dict(pane, focused=True)], now=1000)
        promoted, inactive_ids, inactive_panes = promote_subagent_panes(
            [pane], seen.inactive_ids, seen.inactive_pane_ids, {"w1:p1"},
        )
        self.assertEqual(promoted[0]["agent_status"], "working")
        self.assertFalse(inactive_ids)
        self.assertFalse(inactive_panes)
        self.assertTrue(seen.state["pane_quiet_since"]["w1:p1"]["seen"])
        later = update_inactivity(["w1"], [pane], seen.state, now=1010)
        self.assertEqual(later.inactive_pane_ids, {"w1:p1"})
        self.assertEqual(later.inactive_ids, {"w1"})

    def test_recheck_only_while_busy(self):
        self.assertIsNone(recheck_deadline(1000, None, set()))
        self.assertEqual(recheck_deadline(1000, 5000, set()), 5000)
        self.assertEqual(recheck_deadline(1000, None, {"w1:p1"}), 1003)
        self.assertEqual(recheck_deadline(1000, 1001, {"w1:p1"}), 1001)


if __name__ == "__main__":
    unittest.main()
