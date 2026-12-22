"""Herdr CLI, socket calls, and the scheduler's lock and wake channel."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
import tempfile

PLUGIN_ID = "madhermit.sidebar-place"


def herdr_binary():
    binary = os.environ.get("HERDR_BIN_PATH", "")
    # A replaced server binary keeps its old path, with " (deleted)" appended.
    if binary and Path(binary).is_file():
        return binary
    return "herdr"


def herdr(*args):
    try:
        proc = subprocess.run(
            [herdr_binary(), *args], capture_output=True, text=True, timeout=15,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise RuntimeError(f"Could not run Herdr: {error}") from error
    if proc.returncode:
        raise RuntimeError(proc.stderr.strip() or proc.stdout.strip() or "Herdr command failed")
    if not proc.stdout.strip():
        return {}
    return json.loads(proc.stdout)


def connect(path, timeout):
    client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        client.settimeout(timeout)
        client.connect(path)
    except BaseException:
        client.close()
        raise
    return client


def api(method, params):
    path = os.environ.get("HERDR_SOCKET_PATH")
    if not path:
        raise RuntimeError("Herdr did not provide this session's socket path.")
    request = {"id": "place", "method": method, "params": params}
    with connect(path, timeout=2) as client:
        client.sendall((json.dumps(request) + "\n").encode())
        response = bytearray()
        while b"\n" not in response:
            data = client.recv(65536)
            if not data:
                raise RuntimeError("Herdr closed the request without a reply.")
            response.extend(data)
            if len(response) > 4 * 1024 * 1024:
                raise RuntimeError("Herdr reply exceeded the display request limit.")
    reply = json.loads(response.split(b"\n", 1)[0])
    if "error" in reply:
        raise RuntimeError(f"{method}: {reply['error'].get('message', reply['error'])}")
    return reply["result"]


def report_metadata(kind, target, source, changes):
    """Send token updates. Herdr caps how many tokens one request may carry."""
    items = list(changes.items())
    for start in range(0, len(items), 16):
        args = [kind, "report-metadata", target, "--source", source]
        for key, value in items[start:start + 16]:
            if value is None:
                args += ["--clear-token", key]
            else:
                args += ["--token", f"{key}={value}"]
        herdr(*args)


class Lock:
    def __init__(self, path):
        self._fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o666)

    def acquire(self, blocking=True):
        try:
            fcntl.flock(self._fd, fcntl.LOCK_EX | (0 if blocking else fcntl.LOCK_NB))
        except BlockingIOError:
            return False
        return True

    def release(self):
        fcntl.flock(self._fd, fcntl.LOCK_UN)

    def close(self):
        if self._fd is not None:
            os.close(self._fd)
            self._fd = None

    def __enter__(self):
        self.acquire()
        return self

    def __exit__(self, *exc):
        self.close()


def _address(state):
    key = hashlib.sha256(str(Path(state).resolve()).encode()).hexdigest()[:20]
    return str(Path(tempfile.gettempdir()) / f"hs-place-{os.getuid()}-{key}.sock")


class WakeListener:
    def __init__(self, state):
        self._path = Path(_address(state))
        self._socket = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        try:
            self._path.unlink(missing_ok=True)
            self._socket.bind(str(self._path))
            self._path.chmod(0o600)
        except BaseException:
            self._socket.close()
            raise

    def wait(self, timeout):
        """Return True when woken, False when ``timeout`` seconds passed."""
        self._socket.settimeout(timeout)
        try:
            self._socket.recv(128)
        except socket.timeout:
            return False
        return True

    def close(self):
        if self._socket.fileno() != -1:
            self._path.unlink(missing_ok=True)
            self._socket.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def wake(state):
    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as client:
        try:
            client.setblocking(False)
            client.sendto(b"refresh", _address(state))
        except OSError:
            pass


def spawn_detached(argv, log):
    with open(log, "a", encoding="utf-8") as stream:
        return subprocess.Popen(
            argv, stdin=subprocess.DEVNULL, stdout=stream, stderr=stream, start_new_session=True,
        )
