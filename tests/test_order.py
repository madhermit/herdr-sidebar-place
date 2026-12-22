import unittest

from place import plan, show_kanban_state
from rows import TOKEN_WIDTH, changed_tokens


def pane(workspace, pane_id, tab, status="idle", seq=1):
    return {
        "workspace_id": workspace,
        "pane_id": pane_id,
        "tab_id": tab,
        "agent": "grok",
        "agent_status": status,
        "state_change_seq": seq,
        "cwd": None,
        "focused": False,
    }


def keys_for(panes, workspaces, tab_numbers, machine="local"):
    tabs = {tab: "" for tab in tab_numbers}
    tokens, _space = plan(panes, workspaces, tabs, tab_numbers, machine)
    return {pane["pane_id"]: tokens[pane["pane_id"]]["hs_place_key"] for pane in panes}


class RepoOrderTests(unittest.TestCase):
    def test_a_working_repo_stays_in_alphabetical_order(self):
        workspaces = [
            {"workspace_id": "w1", "label": "sigfiling"},
            {"workspace_id": "w2", "label": "first-app"},
            {"workspace_id": "w3", "label": "Omarchy"},
        ]
        panes = [
            pane("w1", "w1:p1", "t1"),
            pane("w2", "w2:p1", "t2", status="working", seq=99),
            pane("w3", "w3:p1", "t3"),
        ]
        tab_numbers = {"t1": 1, "t2": 2, "t3": 3}
        got = keys_for(panes, workspaces, tab_numbers)
        self.assertLess(got["w2:p1"], got["w3:p1"])
        self.assertLess(got["w3:p1"], got["w1:p1"])

    def test_a_repo_comes_before_a_workspace_named_after_it(self):
        workspaces = [
            {"workspace_id": "w2", "label": "ibc-tool batch 12-08 21:30"},
            {"workspace_id": "w1", "label": "ibc-tool"},
            {"workspace_id": "w3", "label": "ibc-tool-old"},
        ]
        panes = [pane("w2", "w2:p1", "t2"), pane("w1", "w1:p1", "t1"), pane("w3", "w3:p1", "t3")]
        got = keys_for(panes, workspaces, {"t1": 1, "t2": 2, "t3": 3})
        self.assertLess(got["w1:p1"], got["w2:p1"])
        self.assertLess(got["w2:p1"], got["w3:p1"])

    def test_status_does_not_change_repo_order(self):
        workspaces = [
            {"workspace_id": "w1", "label": "sigfiling"},
            {"workspace_id": "w2", "label": "first-app"},
        ]
        idle = [pane("w1", "w1:p1", "t1"), pane("w2", "w2:p1", "t2")]
        working = [pane("w1", "w1:p1", "t1", status="working", seq=40), pane("w2", "w2:p1", "t2")]
        tab_numbers = {"t1": 1, "t2": 2}
        self.assertEqual(
            keys_for(idle, workspaces, tab_numbers),
            keys_for(working, workspaces, tab_numbers),
        )

    def test_agents_inside_a_repo_keep_tab_order(self):
        workspaces = [{"workspace_id": "w1", "label": "Omarchy"}]
        panes = [
            pane("w1", "w1:p2", "t2"),
            pane("w1", "w1:p1", "t1"),
        ]
        tab_numbers = {"t1": 1, "t2": 2}
        got = keys_for(panes, workspaces, tab_numbers)
        self.assertLess(got["w1:p1"], got["w1:p2"])

    def test_the_order_stays_in_the_part_of_the_key_that_herdr_keeps(self):
        long_name = "first-app batch 12-18 with a very long name for its tickets"
        workspaces = [
            {"workspace_id": "w3", "label": "first-app"},
            {"workspace_id": "w1P", "label": "first-app"},
            {"workspace_id": "w1Q", "label": long_name},
            {"workspace_id": "w1R", "label": long_name},
        ]
        tab_numbers = {"t1": 1, "t2": 2, "t12": 112}
        panes = [
            pane(workspace, f"{workspace}:p{tab}", tab)
            for tab in ("t12", "t2", "t1") for workspace in ("w3", "w1P", "w1Q", "w1R")
        ]
        keys = keys_for(panes, workspaces, tab_numbers, machine="Hunters-MacBook-Air.local")
        self.assertLessEqual(max(map(len, keys.values())), TOKEN_WIDTH)
        order = [pane_id for pane_id, _key in sorted(keys.items(), key=lambda item: item[1])]
        self.assertEqual(order, [
            f"{workspace}:p{tab}" for workspace in ("w1P", "w3", "w1Q", "w1R") for tab in ("t1", "t2", "t12")
        ])

    def test_two_long_machine_names_do_not_mix(self):
        workspaces = [{"workspace_id": "w1", "label": "first-app"}]
        air, pro = (
            keys_for([pane("w1", "w1:p1", "t1")], workspaces, {"t1": 1}, machine=f"Hunters-MacBook-{kind}.local")["w1:p1"]
            for kind in ("Air", "Pro")
        )
        self.assertNotEqual(air.split("/")[0], pro.split("/")[0])

    def test_a_value_that_herdr_cut_is_no_change(self):
        title = "● " + "a" * 200
        self.assertEqual(changed_tokens({"hs_idle": title[:80]}, {"hs_idle": title}), {})
        self.assertEqual(changed_tokens({"hs_idle": "● old"}, {"hs_idle": "● new"}), {"hs_idle": "● new"})


class KanbanStateTests(unittest.TestCase):
    def test_the_board_state_shows_when_the_screen_shows_no_state(self):
        def shown(status, state, agent="claude"):
            one = dict(pane("w1", "w1:p1", "t1", status), agent=agent, tokens={"kanban_state": state})
            return show_kanban_state([one])[0]["agent_status"]
        self.assertEqual(shown("idle", "blocked"), "blocked")
        self.assertEqual(shown("done", "working"), "working")
        # The agent works again before its token goes, and a dialog on the screen wins.
        self.assertEqual(shown("working", "blocked"), "working")
        self.assertEqual(shown("blocked", "working"), "blocked")
        self.assertEqual(shown("idle", None), "idle")
        # The token of a Claude that exited says nothing of the next agent in the pane.
        self.assertEqual(shown("idle", "blocked", agent="grok"), "idle")


if __name__ == "__main__":
    unittest.main()
