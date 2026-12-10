"""Notice Grok subagents that keep running after the prompt returns.

Herdr's Grok rules leave that pane idle on purpose. The TUI still draws one
status line just above the prompt, for example a fisheye, a few counts, and
"still running". Only a subagent count changes the sidebar. A background
command, monitor, or loop on that same line does not.
"""

import re

# Look again while the line is up. Herdr does not emit a status change when
# the count drops, so the sidebar would otherwise stay yellow.
RECHECK_SECONDS = 3.0

_BOX_TOP = re.compile(r"^\s*╭")
_STATUS_LINE = re.compile(
    r"(?im)^[ \t]*(?:\u25ce[ \t]+)?"
    r"(?:[1-9]\d*[ \t]+(?:commands?|monitors?|loops?|subagents?)"
    r"[ \t]*(?:[·|][ \t]*)?)+"
    r"still[ \t]+running\b"
)
_SUBAGENT_COUNT = re.compile(r"(?i)\b([1-9]\d*)[ \t]+subagents?\b")


def status_line_above_prompt(visible):
    """The few lines above Grok's prompt frame. Empty when the frame is absent."""
    lines = (visible or "").splitlines()
    for index, line in enumerate(lines):
        if _BOX_TOP.match(line):
            above = [item for item in lines[:index] if item.strip()]
            return "\n".join(above[-4:])
    return ""


def subagents_still_running(visible):
    """True when the prompt status line counts at least one subagent."""
    region = status_line_above_prompt(visible)
    if not region or not _SUBAGENT_COUNT.search(region):
        return False
    return _STATUS_LINE.search(region) is not None


def promote_subagent_panes(panes, inactive_ids, inactive_pane_ids, busy_ids):
    """Show busy panes as working and keep their heading bright.

    The saved quiet record is left alone, so a pane that was already seen
    goes gray again once the subagents finish.
    """
    busy_ids = set(busy_ids)
    if not busy_ids:
        return list(panes), set(inactive_ids), set(inactive_pane_ids)
    workspaces = {
        pane.get("workspace_id")
        for pane in panes
        if pane.get("pane_id") in busy_ids
    }
    promoted = []
    for pane in panes:
        if pane.get("pane_id") in busy_ids:
            pane = dict(pane)
            pane["agent_status"] = "working"
        promoted.append(pane)
    return promoted, set(inactive_ids) - workspaces, set(inactive_pane_ids) - busy_ids


def recheck_deadline(now, existing, busy, delay=RECHECK_SECONDS):
    if not busy:
        return existing
    soon = now + delay
    if existing is None:
        return soon
    return min(existing, soon)
