import unittest

from place import plan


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


def keys_for(panes, workspaces, tab_numbers):
    tabs = {tab: "" for tab in tab_numbers}
    tokens, _space = plan(panes, workspaces, tabs, tab_numbers, "local")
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


if __name__ == "__main__":
    unittest.main()
