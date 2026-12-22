#!/usr/bin/env python3
"""Sidebar headings, task lines, and activity order for this Herdr setup.

The project name is hs_place. The machine word is hs_place_machine, so the
layout can dim it. Herdr inserts " · " between them. Spaces stay the workspace
name only: the machines list already shows the machine above those rows.

Agents whose cwd is outside a git checkout, in a workspace that also has
agents inside a repo, share one heading per machine ("no repo" plus the
machine word). A workspace whose agents are all outside git keeps its own
name, so Omarchy does not collapse into that bucket.

Every agent pane gets hs_place_key. This plugin sorts the agent list on it.
The machine word comes first, so one server's repos stay together. Inside a
machine the repos are alphabetical and do not move when an agent is working.
Agents inside a repo stay in tab order.

Task marks follow ui.status_indicators. A workspace stays bright while any
agent is working, blocked, or done, or while an idle agent has not been
focused. A Grok prompt line that still counts subagents is shown as working.
The last agent of each group publishes a braille blank so the next heading
has a gap, including the last group on this server.
"""
import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

if sys.version_info < (3, 11):
    sys.exit(f"Sidebar place needs Python 3.11 or later. This python3 is {sys.version.split()[0]}.")

import tomllib

from inactivity import update_inactivity
from rows import TASK_KEYS, DOTS, changed_tokens, desired_rows, indicator_marks
from subagents import promote_subagent_panes, recheck_deadline, subagents_still_running
from support import PLUGIN_ID, Lock, api, herdr, report_metadata

PLACE = "hs_place"
PLACE_DIM = "hs_place_dim"
PLACE_MACHINE = "hs_place_machine"
PLACE_KEY = "hs_place_key"
KANBAN_STATE = "kanban_state"
# Herdr keeps 80 characters of a token. The parts of the sort key must fit in it.
MACHINE_WIDTH = 16
NAME_WIDTH = 40
SPACE = "hs_space_place"
SPACE_DIM = "hs_space_place_dim"
NO_REPO = "no repo"
HEADING_KEYS = (PLACE, PLACE_DIM, PLACE_MACHINE, PLACE_KEY)


def machine_label():
    path = Path(os.environ.get("HERDR_PLUGIN_CONFIG_DIR", "")) / "config.toml"
    if path.is_file():
        value = tomllib.loads(path.read_text(encoding="utf-8")).get("machine_label")
        if isinstance(value, str) and value.strip():
            return value.strip().replace("/", "-")
    return os.uname().nodename.replace("/", "-")


def quiet_timeout():
    path = Path(os.environ.get("HERDR_PLUGIN_CONFIG_DIR", "")) / "config.toml"
    try:
        value = tomllib.loads(path.read_text(encoding="utf-8")).get("inactive_after_seconds", 600)
    except (OSError, tomllib.TOMLDecodeError):
        return 600.0
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
        return 600.0
    return float(value)


def heading_tokens(name, machine, dimmed):
    """Project name, plus the machine word when this pane owns the heading."""
    tokens = {PLACE: None, PLACE_DIM: None, PLACE_MACHINE: None}
    if dimmed:
        tokens[PLACE_DIM] = name
    else:
        tokens[PLACE] = name
    if machine:
        tokens[PLACE_MACHINE] = machine
    return tokens


def repo_root(cwd):
    """Directory that contains this cwd's .git, or None.

    A .git file (linked worktree) counts. git itself is not invoked, so a
    safe.directory rejection is not treated as "no repo".
    """
    if not isinstance(cwd, str) or not cwd.startswith("/"):
        return None
    candidate = Path(cwd)
    while True:
        git = candidate / ".git"
        if git.is_dir() or git.is_file():
            return candidate
        if candidate.parent == candidate:
            return None
        candidate = candidate.parent


def no_repo_ids(panes):
    """Agents that leave a repo workspace. All-scratch workspaces stay intact."""
    by_workspace = {}
    for pane in panes:
        if pane.get("agent"):
            by_workspace.setdefault(pane.get("workspace_id"), []).append(pane)
    stray = set()
    for members in by_workspace.values():
        if not any(repo_root(pane.get("cwd")) for pane in members):
            continue
        for pane in members:
            if repo_root(pane.get("cwd")) is None:
                stray.add(pane["pane_id"])
    return stray


def place_key(machine, heading, pane, tab_numbers, index):
    """Machine, then repo name. Status is not part of the key.

    Agents in one repo keep tab order. The workspace id keeps two repos that
    share a name from mixing, and keeps the no-repo agents in a stable order.
    A key that Herdr cuts loses these parts, and each refresh writes it again.
    """
    # Spaces pad the name: a space sorts before each other character of a name,
    # so "ibc-tool" comes before "ibc-tool batch" and "ibc-tool-old".
    name = (heading or "").casefold().replace("/", " ")[:NAME_WIDTH].ljust(NAME_WIDTH)
    tab = f"{int(tab_numbers.get(pane.get('tab_id')) or 0):04d}"
    workspace = pane.get("workspace_id") or ""
    if len(machine) > MACHINE_WIDTH:
        # Two long names can start with the same characters.
        machine = machine[:MACHINE_WIDTH - 5] + hashlib.sha256(machine.encode()).hexdigest()[:5]
    return f"{machine}/{name}/{workspace}/{tab}/{index:04d}"


def plan(panes, workspaces, tabs, tab_numbers, machine, inactive_ids=frozenset(),
         inactive_pane_ids=frozenset(), status_marks=None):
    """Return (pane tokens, workspace tokens) for one server snapshot."""
    names = {workspace["workspace_id"]: workspace["label"] for workspace in workspaces}
    stray = no_repo_ids(panes)
    indexed = {pane["pane_id"]: index for index, pane in enumerate(panes)}
    inactive_ids = set(inactive_ids)
    keys = {}
    grouped = {}
    for pane in panes:
        if not pane.get("agent") or pane.get("workspace_id") not in names:
            continue
        if pane["pane_id"] in stray:
            group = ("norepo",)
            label = NO_REPO
        else:
            group = ("ws", pane["workspace_id"])
            label = names[pane["workspace_id"]]
        key = place_key(machine, label, pane, tab_numbers, indexed[pane["pane_id"]])
        keys[pane["pane_id"]] = key
        grouped.setdefault(group, {"label": label, "panes": []})["panes"].append(pane)

    heading_ids = set()
    gap_ids = set()
    heading_label = {}
    heading_dim = {}
    for group, info in grouped.items():
        ordered = sorted(info["panes"], key=lambda item: keys[item["pane_id"]])
        head, tail = ordered[0], ordered[-1]
        heading_ids.add(head["pane_id"])
        gap_ids.add(tail["pane_id"])
        heading_label[head["pane_id"]] = info["label"]
        if group[0] == "norepo":
            wids = {item.get("workspace_id") for item in info["panes"]}
            heading_dim[head["pane_id"]] = bool(wids) and wids <= inactive_ids
        else:
            heading_dim[head["pane_id"]] = group[1] in inactive_ids

    rows = desired_rows(
        panes, workspaces, tabs, inactive_ids=inactive_ids, inactive_pane_ids=inactive_pane_ids,
        heading_ids=heading_ids, gap_ids=gap_ids, status_marks=status_marks or DOTS,
    )
    pane_tokens = {}
    for pane in panes:
        pid = pane["pane_id"]
        wanted = {key: None for key in HEADING_KEYS}
        wanted.update(rows[pid])
        if pid in keys:
            wanted[PLACE_KEY] = keys[pid]
        if pid in heading_label:
            wanted.update(heading_tokens(heading_label[pid], machine, heading_dim[pid]))
        pane_tokens[pid] = wanted

    space_tokens = {}
    for workspace in workspaces:
        text = workspace["label"]
        dimmed = workspace["workspace_id"] in inactive_ids
        space_tokens[workspace["workspace_id"]] = {
            SPACE: None if dimmed else text,
            SPACE_DIM: text if dimmed else None,
        }
    return pane_tokens, space_tokens


def read_state(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def load_snapshot():
    snapshot = herdr("api", "snapshot")["result"]["snapshot"]
    agents = {agent["pane_id"]: agent for agent in snapshot["agents"]}
    panes = []
    for pane in snapshot["panes"]:
        merged = dict(pane)
        merged.update(agents.get(pane["pane_id"], {}))
        panes.append(merged)
    return snapshot, panes


def _visible_tail(pane_id):
    result = api("pane.read", {
        "pane_id": pane_id,
        "source": "visible",
        "lines": 24,
        "format": "text",
        "strip_ansi": True,
    })
    read = result.get("read") if isinstance(result, dict) else None
    if not isinstance(read, dict):
        return ""
    return read.get("text") or ""


def running_subagent_panes(panes):
    """Grok panes whose prompt line still counts subagents. Reads can fail."""
    found = set()
    for pane in panes:
        if pane.get("agent") != "grok":
            continue
        if pane.get("agent_status") in {"working", "blocked"}:
            continue
        pane_id = pane.get("pane_id")
        if not pane_id:
            continue
        try:
            visible = _visible_tail(pane_id)
        except (OSError, RuntimeError, ValueError):
            continue
        if subagents_still_running(visible):
            found.add(pane_id)
    return found


def show_kanban_state(panes):
    """Panes with the state that Herdr cannot see on the screen.

    The claude-kanban plugin publishes it: blocked when an answer ends on a
    question, working when the agent waits for a background job. A state that
    Herdr sees wins. The token stays when Claude exits, so it says nothing of a
    different agent in the same pane.
    """
    shown = []
    for pane in panes:
        state = (pane.get("tokens") or {}).get(KANBAN_STATE)
        if pane.get("agent") == "claude" and state in {"working", "blocked"} and pane.get("agent_status") not in {"working", "blocked"}:
            pane = dict(pane, agent_status=state)
        shown.append(pane)
    return shown


def apply_view(clear=False):
    source = "plugin:" + os.environ.get("HERDR_PLUGIN_ID", PLUGIN_ID)
    if clear:
        api("agent.view.clear", {"source": source})
        return
    api("agent.view.set", {
        "source": source,
        "label": "alphabetical",
        "sort": [
            {"field": {"token": "hs_place_key"}, "order": "asc"},
            {"field": "tab_order", "order": "asc"},
            {"field": "pane_order", "order": "asc"},
        ],
    })


def plugin_id():
    return os.environ.get("HERDR_PLUGIN_ID", PLUGIN_ID)


def refresh(clear=False, restore_view=False):
    state = Path(os.environ["HERDR_PLUGIN_STATE_DIR"])
    state.mkdir(parents=True, exist_ok=True)
    with Lock(state / "refresh.lock"):
        snapshot, panes = load_snapshot()
        panes = show_kanban_state(panes)
        workspaces = snapshot["workspaces"]
        tabs = {tab["tab_id"]: tab.get("label") or "" for tab in snapshot.get("tabs", [])}
        tab_numbers = {tab["tab_id"]: tab.get("number") or 0 for tab in snapshot.get("tabs", [])}
        now = time.time()
        activity = update_inactivity(
            [workspace["workspace_id"] for workspace in workspaces], panes,
            read_state(state / "activity.json"), now=now, timeout=quiet_timeout(),
        )
        busy = set() if clear else running_subagent_panes(panes)
        if busy:
            panes, inactive_ids, inactive_pane_ids = promote_subagent_panes(
                panes, activity.inactive_ids, activity.inactive_pane_ids, busy,
            )
        else:
            inactive_ids, inactive_pane_ids = activity.inactive_ids, activity.inactive_pane_ids
        deadline = None if clear else recheck_deadline(now, activity.next_deadline, busy)
        if clear:
            pane_tokens = {
                pane["pane_id"]: {key: None for key in (*HEADING_KEYS, *TASK_KEYS)}
                for pane in panes
            }
            space_tokens = {
                workspace["workspace_id"]: {SPACE: None, SPACE_DIM: None}
                for workspace in workspaces
            }
        else:
            pane_tokens, space_tokens = plan(
                panes, workspaces, tabs, tab_numbers, machine_label(),
                inactive_ids=inactive_ids, inactive_pane_ids=inactive_pane_ids,
                status_marks=indicator_marks(),
            )
        saved = dict(activity.state, next_deadline=deadline)
        temporary = state / "activity.tmp"
        temporary.write_text(json.dumps(saved), encoding="utf-8")
        temporary.replace(state / "activity.json")
        source = "plugin:" + plugin_id()
        for pane in panes:
            existing = pane.get("tokens") or {}
            changes = changed_tokens(existing, pane_tokens[pane["pane_id"]])
            if changes:
                report_metadata("pane", pane["pane_id"], source, changes)
        for workspace in workspaces:
            wid = workspace["workspace_id"]
            changes = changed_tokens(workspace.get("tokens") or {}, space_tokens[wid])
            if changes:
                report_metadata("workspace", wid, source, changes)
        view_path = state / "view.json"
        saved_view = read_state(view_path)
        mode = "clear" if clear else "alphabetical"
        if clear or restore_view or saved_view.get("order") != mode:
            apply_view(clear)
            view_path.write_text(
                json.dumps({"order": mode, "sort": None if clear else "hs_place_key"}),
                encoding="utf-8",
            )
        pending = deadline is not None
        if pending or (state / "deadline.lock").exists():
            from schedule import ensure_timer
            ensure_timer(state, start=pending)


def main():
    parser = argparse.ArgumentParser(description="Refresh in-house Herdr sidebar tokens.")
    parser.add_argument("--clear", action="store_true", help="clear this plugin's display tokens")
    parser.add_argument("--restore-view", action="store_true", help="restore alphabetical order on startup")
    args = parser.parse_args()
    if not os.environ.get("HERDR_PLUGIN_STATE_DIR"):
        raise SystemExit("Run through Herdr: herdr plugin action invoke refresh --plugin madhermit.sidebar-place")
    refresh(args.clear, restore_view=args.restore_view)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        main()
    except (RuntimeError, OSError, ValueError, json.JSONDecodeError) as error:
        print(f"Sidebar place: {error}", file=sys.stderr)
        sys.exit(1)
