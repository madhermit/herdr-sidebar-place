"""Wake once when the next workspace or agent goes quiet. No animation."""
import os
from pathlib import Path
import sys
import time

from support import PLUGIN_ID, Lock, WakeListener, api, spawn_detached, wake


def ensure_timer(state, start=True):
    # Probe only: the scheduler takes the lock itself. A probe racing a
    # starting scheduler is harmless; the extra scheduler fails to lock and exits.
    timer = Lock(state / "deadline.lock")
    try:
        if not timer.acquire(blocking=False):
            wake(state)
            return
    finally:
        timer.close()
    if start:
        spawn_detached([sys.executable, str(Path(__file__).resolve())], state / "deadline.log")


def _enabled():
    plugins = api("plugin.list", {"plugin_id": PLUGIN_ID})["plugins"]
    return any(item["plugin_id"] == PLUGIN_ID and item["enabled"] for item in plugins)


def run():
    from place import read_state, refresh

    state = Path(os.environ["HERDR_PLUGIN_STATE_DIR"])
    timer = Lock(state / "deadline.lock")
    if not timer.acquire(blocking=False):
        return
    with WakeListener(state) as listener:
        while True:
            with Lock(state / "refresh.lock"):
                deadline = read_state(state / "activity.json").get("next_deadline")
                if deadline is None:
                    listener.close()
                    timer.release()
                    return
                delay = max(0, deadline - time.time())
            if delay > 0:
                listener.wait(delay)
                continue
            # A disabled plugin must not put tokens back after uninstall.
            if not _enabled():
                return
            refresh()


if __name__ == "__main__":
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        run()
    except (OSError, RuntimeError, ValueError) as error:
        print(f"Sidebar scheduler stopped: {error}", file=sys.stderr)
