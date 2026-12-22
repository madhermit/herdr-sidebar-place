"""Task lines for the agent sidebar.

Label heuristics are adapted from testy-cool/herdr-sidebar-config. Credit and
the MIT notice are in README.md. Logos, tab rows, and tree guides are not
published: the layout is one heading, one task line, and a blank between groups.
"""
import json
import os
from pathlib import Path
import re
import tomllib
import unicodedata

from activity_titles import activity_title

# Herdr ui.status_indicators. Dots is the default: working, blocked, and done
# share a mark and are told apart by color. Symbols gives each state a shape.
DOTS = {"working": "●", "blocked": "●", "done": "●", "idle": "○", "unknown": "·"}
SYMBOLS = {"working": "◐", "blocked": "×", "done": "✓", "idle": "○", "unknown": "·"}
# A braille blank occupies a terminal cell but survives metadata trimming.
BLANK = "\u2800"
# Herdr keeps this many characters of a token.
TOKEN_WIDTH = 80
HISTORY = {
    "codex": (".codex/history.jsonl", "session_id", "text"),
    "claude": (".claude/history.jsonl", "sessionId", "display"),
}
VAGUE = re.compile(
    r"^(yes|okay|ok|go ahead|go on|continue|nice|thank|where we at|are you still|"
    r"how(?:'s| is) it going|also i like)\b",
    re.I,
)
BRANDED_DIRECTORY = re.compile(r"^(?:π|pi|omp|codex|claude)?\s*[-–—>:·|]?\s*(.+?)\s*$", re.I)
TASK_KEYS = tuple(
    [f"hs_{state}" for state in DOTS]
    + [f"hs_{state}_dim" for state in DOTS]
    + ["hs_gap"]
)


def _task_text(value):
    if not isinstance(value, str):
        return None
    for raw in value.splitlines():
        text = re.sub(r"\s+", " ", raw).strip().lstrip("#>*- ")
        text = re.sub(r"^(?:\[Image #\d+\]\s*)+", "", text, flags=re.I)
        if not text or text.startswith(("AGENTS.md instructions", "<environment_context", "<INSTRUCTIONS", "<skill")):
            continue
        if VAGUE.match(text):
            continue
        text = re.sub(r"^(?:can|could|would) (?:you|we) (?:please )?", "", text, flags=re.I)
        return text[:96].rstrip(" ,.;:-")
    return None


def _reverse_history(path, max_bytes=512 * 1024):
    try:
        with path.open("rb") as stream:
            end = stream.seek(0, os.SEEK_END)
            start = max(0, end - max_bytes)
            stream.seek(start)
            data = stream.read()
    except OSError:
        return
    if start:
        data = data.split(b"\n", 1)[-1]
    for raw in reversed(data.splitlines()):
        yield raw.decode("utf-8", "replace")


def latest_history_task(pane):
    source = HISTORY.get(pane.get("agent"))
    session = pane.get("agent_session") or {}
    session_id = session.get("value") if isinstance(session, dict) else None
    if not source or not session_id:
        return None
    relative_path, session_key, text_key = source
    for line in _reverse_history(Path.home() / relative_path):
        try:
            record = json.loads(line)
        except (json.JSONDecodeError, TypeError):
            continue
        if not isinstance(record, dict) or record.get(session_key) != session_id:
            continue
        text = _task_text(record.get(text_key))
        if text:
            return text
    return None


def _names_own_directory(text, pane):
    cwd = pane.get("cwd") or pane.get("foreground_cwd") or ""
    if not cwd:
        return False
    base = re.split(r"[/\\]", cwd.rstrip("/\\"))[-1]
    if not base:
        return False
    match = BRANDED_DIRECTORY.match(text)
    return bool(match) and match.group(1).lower() == base.lower()


def task_label(pane, tabs):
    tokens = pane.get("tokens") or {}
    if tokens.get("hs_title"):
        return tokens["hs_title"]
    saved = pane.get("saved_context")
    if isinstance(saved, dict) and saved.get("title") and not saved.get("detached"):
        return saved["title"]
    native = activity_title(pane)
    if native:
        return native
    if pane.get("agent_status") == "working":
        task = latest_history_task(pane)
        if task:
            return task[:1].upper() + task[1:]
    raw = pane.get("terminal_title_stripped") or ""
    parts = [p.strip().rstrip(".… ") for p in raw.split(" | ")]
    candidates = [p for p in parts if p and not p.startswith(("[", "~/", "/", "<"))
                  and not re.match(r"^[A-Za-z]:[/\\]", p)
                  and not _names_own_directory(p, pane)]
    # Claude's named session is more durable than its transient prompt snippets.
    if candidates and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+){2,}", candidates[0]):
        return candidates[0].replace("-", " ").capitalize()
    for text in reversed(candidates):
        if not VAGUE.match(text):
            text = re.sub(r"^(?:can|could|would) (?:you|we) (?:please )?", "", text, flags=re.I)
            return text[:1].upper() + text[1:]
    # A herdr agent name is chosen by whoever started the agent and says which
    # one this is; a tab label is usually automatic-rename's program name
    # ("agent"), which every agent tab shares.
    name = pane.get("name") or pane.get("label")
    if name:
        return name
    tab = re.sub(r"^\[\d+\]\s*", "", tabs.get(pane.get("tab_id"), ""))
    if tab and tab not in {"main", "shell"} and not re.fullmatch(r"(?:💤\s*)?\d+", tab):
        return tab.replace("-", " ")
    return {"agy": "AGY session", "codex": "Codex session", "claude": "Claude session"}.get(
        pane.get("agent"), f"{pane.get('agent', 'Agent')} session")


def indicator_marks():
    """Marks for this machine's ui.status_indicators. Missing config means dots."""
    path = Path.home() / ".config" / "herdr" / "config.toml"
    try:
        ui = tomllib.loads(path.read_text(encoding="utf-8")).get("ui") or {}
    except (OSError, tomllib.TOMLDecodeError):
        return DOTS
    return SYMBOLS if ui.get("status_indicators") == "symbols" else DOTS


def stored(value):
    """The token value as Herdr keeps it, so that a long title is not a change."""
    if value is None:
        return None
    text = "".join(char for char in value.strip() if unicodedata.category(char) != "Cc")
    return text[:TOKEN_WIDTH].strip() or None


def changed_tokens(existing, desired):
    wanted = {key: stored(value) for key, value in desired.items()}
    return {key: value for key, value in wanted.items() if existing.get(key) != value}


def desired_rows(panes, workspaces, tabs, inactive_ids=frozenset(), inactive_pane_ids=frozenset(),
                 heading_ids=None, gap_ids=None, status_marks=None):
    """One status token per agent. The heading agent's task is not padded.

    Herdr indents a continuation line by two columns. Sibling tasks are a
    first line, so two braille blanks land them in the heading task's column.
    With no place-key order, a gap sits before the next workspace in this
    list and not after the last one. Callers that know the visual order pass
    gap_ids, one per group, including the last group.
    """
    names = {workspace["workspace_id"]: workspace["label"] for workspace in workspaces}
    seen = set()
    previous = None
    result = {}
    inactive_ids = set(inactive_ids)
    inactive_pane_ids = set(inactive_pane_ids)
    for pane in panes:
        values = {key: None for key in TASK_KEYS}
        if pane.get("agent"):
            workspace = pane.get("workspace_id")
            first = workspace not in seen
            if first:
                seen.add(workspace)
            if gap_ids is None:
                if first and names.get(workspace) and previous is not None:
                    result[previous]["hs_gap"] = BLANK
            elif pane["pane_id"] in gap_ids:
                values["hs_gap"] = BLANK
            status = pane.get("agent_status", "unknown")
            if status not in DOTS:
                status = "unknown"
            marks = status_marks or DOTS
            label = task_label(pane, tabs)
            pad = BLANK * 2 if heading_ids is not None and pane["pane_id"] not in heading_ids else ""
            values[f"hs_{status}"] = pad + marks[status] + " " + label
            dim_agent = workspace in inactive_ids or pane["pane_id"] in inactive_pane_ids
            if dim_agent:
                key = f"hs_{status}"
                values[key + "_dim"] = values[key]
                values[key] = None
            previous = pane["pane_id"]
        result[pane["pane_id"]] = values
    return result
