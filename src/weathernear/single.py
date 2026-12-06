"""One running copy per user session.

A dock or menu launch while the app already runs (often hidden in the tray, so the dock thinks it
is closed) must bring the existing window to the front instead of starting a second app with a
second tray icon. The first copy listens on a private local socket in $XDG_RUNTIME_DIR; a later
copy connects, hands over its Wayland activation token (set by GNOME Shell for the launch, so the
first copy may raise its window) and exits.
"""
import logging
import os

log = logging.getLogger(__name__)

SOCKET_NAME = "linux-weather-near-you.sock"
TIMEOUT_MS = 1500


def socket_path():
    runtime = os.environ.get("XDG_RUNTIME_DIR") or f"/tmp/linux-weather-near-you-{os.getuid()}"
    os.makedirs(runtime, mode=0o700, exist_ok=True)
    return os.path.join(runtime, SOCKET_NAME)


def _launch_token():
    """The activation token GNOME gave this launch (Wayland), or the X11 startup id."""
    return os.environ.get("XDG_ACTIVATION_TOKEN") or os.environ.get("DESKTOP_STARTUP_ID") or ""


def activate_running(path=None):
    """Ask a running copy to show its window. True when one answered (this copy should exit)."""
    from PySide6.QtNetwork import QLocalSocket
    sock = QLocalSocket()
    sock.connectToServer(path or socket_path())
    if not sock.waitForConnected(TIMEOUT_MS):
        return False
    sock.write(b"activate " + _launch_token().encode("ascii", "ignore") + b"\n")
    sock.flush()        # writes it all (so waitForBytesWritten() would report False: nothing left)
    ok = sock.canReadLine() or sock.waitForReadyRead(TIMEOUT_MS)
    reply = bytes(sock.readAll()).strip() if ok else b""
    sock.disconnectFromServer()
    return reply == b"ok"


class Server:
    """Listens for later launches; calls on_activate(token) for each one."""

    def __init__(self, on_activate, path=None):
        from PySide6.QtNetwork import QLocalServer
        self.on_activate = on_activate
        self.path = path or socket_path()
        self.server = QLocalServer()
        self.server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        if not self.server.listen(self.path):
            # nobody answered on it (checked before), so it is a leftover from a crashed run
            QLocalServer.removeServer(self.path)
            if not self.server.listen(self.path):
                log.warning("single instance: cannot listen on %s: %s", self.path, self.server.errorString())
        self.server.newConnection.connect(self._on_connection)

    def _on_connection(self):
        while self.server.hasPendingConnections():
            conn = self.server.nextPendingConnection()
            conn.readyRead.connect(lambda c=conn: self._on_ready(c))
            conn.disconnected.connect(conn.deleteLater)
            if conn.bytesAvailable():
                self._on_ready(conn)

    def _on_ready(self, conn):
        if not conn.canReadLine():
            return
        line = bytes(conn.readLine()).decode("ascii", "ignore").strip()
        cmd, _, token = line.partition(" ")
        if cmd == "activate":
            conn.write(b"ok\n")
            conn.flush()
            self.on_activate(token.strip())

    def close(self):
        self.server.close()
