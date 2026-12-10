"""Track workspace and agent quiet periods without polling or changing native state.

Adapted from testy-cool/herdr-sidebar-config. Credit and the MIT notice are
in README.md. A workspace with a working, blocked, or done agent stays awake.
"""

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class InactivityResult:
    state: dict
    inactive_ids: frozenset[str]
    inactive_pane_ids: frozenset[str]
    next_deadline: float | None


def _timestamp(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
        and value >= 0
    )


def update_inactivity(workspace_ids, panes, previous=None, *, now, timeout=600.0):
    """Return JSON-safe state, dimmed IDs, and the next one-shot wake deadline.

    ``now`` and ``next_deadline`` are Unix wall timestamps so saved state remains
    useful across short-lived refresh processes and restarts. The caller should
    schedule one wake at the deadline, then obtain a fresh snapshot and call this
    function again. Agent-status events call it immediately. No callback is
    needed once every quiet workspace and agent is inactive.

    With no valid saved state, quiet workspaces and agents start their period at
    the first observation. A backwards clock jump restarts the period rather than
    trusting future timestamps.

    An idle or unknown agent keeps its bright color until that pane is focused.
    Focusing it marks the stretch as seen, and the line goes gray. A new session
    starts unseen again. The heading stays bright while any agent still needs a
    look. An empty workspace still dims after the timeout.
    """
    if not _timestamp(now):
        raise ValueError("now must be a finite, nonnegative Unix timestamp")
    if not _timestamp(timeout) or timeout <= 0:
        raise ValueError("timeout must be positive and finite")
    now = float(now)
    workspace_ids = set(workspace_ids)
    previous = previous if isinstance(previous, dict) else {}
    observed_at = previous.get("observed_at")
    old_quiet = previous.get("quiet_since")
    old_panes = previous.get("pane_quiet_since")
    if (
        previous.get("version") != 1
        or not _timestamp(observed_at)
        or observed_at > now
        or not isinstance(old_quiet, dict)
    ):
        old_quiet = {}
        old_panes = {}
    if not isinstance(old_panes, dict):
        old_panes = {}

    # Blocked and unseen-done still need the heading. Only a workspace with
    # nothing but idle or unknown agents can dim, and only once each of those
    # agents has been focused.
    awake = {
        pane.get("workspace_id")
        for pane in panes
        if pane.get("agent") and pane.get("agent_status") in {"working", "blocked", "done"}
    }
    pane_quiet_since = {}
    inactive_pane_ids = set()
    unseen_workspaces = set()
    quiet_agent_workspaces = set()
    for pane in panes:
        pane_id = pane.get("pane_id")
        if (not pane_id or pane.get("workspace_id") not in workspace_ids
                or not pane.get("agent")
                or pane.get("agent_status", "unknown") not in {"idle", "unknown"}):
            continue
        session = pane.get("agent_session")
        session = session if isinstance(session, dict) else {}
        identity = [pane["agent"], pane.get("terminal_id"), session.get("kind"), session.get("value")]
        old = old_panes.get(pane_id)
        same = isinstance(old, dict) and old.get("identity") == identity
        start = old.get("since") if same else None
        if not _timestamp(start) or start > now or (_timestamp(observed_at) and start > observed_at):
            start = now
            seen = bool(pane.get("focused"))
        else:
            seen = bool(old.get("seen")) or bool(pane.get("focused"))
        pane_quiet_since[pane_id] = {"since": float(start), "identity": identity, "seen": seen}
        quiet_agent_workspaces.add(pane["workspace_id"])
        if seen:
            inactive_pane_ids.add(pane_id)
        else:
            unseen_workspaces.add(pane["workspace_id"])

    quiet_since = {}
    inactive_ids = set()
    deadlines = []
    for workspace_id in sorted(workspace_ids - awake):
        start = old_quiet.get(workspace_id)
        if not _timestamp(start) or start > now or (_timestamp(observed_at) and start > observed_at):
            start = now
        quiet_since[workspace_id] = float(start)
        if workspace_id in unseen_workspaces:
            continue
        if workspace_id in quiet_agent_workspaces:
            inactive_ids.add(workspace_id)
            continue
        deadline = start + timeout
        if now >= deadline:
            inactive_ids.add(workspace_id)
        else:
            deadlines.append(deadline)

    return InactivityResult(
        state={"version": 1, "observed_at": now, "quiet_since": quiet_since,
               "pane_quiet_since": pane_quiet_since},
        inactive_ids=frozenset(inactive_ids),
        inactive_pane_ids=frozenset(inactive_pane_ids),
        next_deadline=min(deadlines, default=None),
    )
