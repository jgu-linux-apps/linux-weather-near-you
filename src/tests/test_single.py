"""Single instance: a later launch hands its activation token to the running copy and exits
(needs PySide6, skipped without it). Uses a socket in a temporary folder, never the real one."""
import os
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.dirname(HERE)
sys.path.insert(0, SRC)

try:
    from PySide6.QtCore import QCoreApplication
    from PySide6.QtNetwork import QLocalServer  # noqa: F401
except ImportError:  # pragma: no cover
    QCoreApplication = None

from weathernear import single  # noqa: E402

CLIENT = ("import sys; sys.path.insert(0, sys.argv[1]); from weathernear import single; "
          "from PySide6.QtCore import QCoreApplication; app = QCoreApplication([]); "
          "sys.exit(0 if single.activate_running(sys.argv[2]) else 3)")


@unittest.skipIf(QCoreApplication is None, "PySide6 not installed")
class SingleInstanceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QCoreApplication.instance() or QCoreApplication([])

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "wny.sock")

    def tearDown(self):
        self.tmp.cleanup()

    def _launch_second(self, token):
        env = dict(os.environ, XDG_ACTIVATION_TOKEN=token, QT_QPA_PLATFORM="offscreen")
        env.pop("DESKTOP_STARTUP_ID", None)
        proc = subprocess.Popen([sys.executable, "-c", CLIENT, SRC, self.path], env=env)
        deadline = time.time() + 10
        while proc.poll() is None and time.time() < deadline:
            self.app.processEvents()
            time.sleep(0.01)
        for _ in range(20):                     # let the server handle what arrived last
            self.app.processEvents()
        return proc.wait(1)

    def test_no_running_copy(self):
        t = time.time()
        self.assertFalse(single.activate_running(self.path))
        self.assertLess(time.time() - t, 1.0)    # the first launch is not slowed down

    def test_second_launch_activates_first(self):
        got = []
        server = single.Server(got.append, self.path)
        try:
            self.assertEqual(self._launch_second("dock-token-1"), 0)
            self.assertEqual(self._launch_second(""), 0)
        finally:
            server.close()
        self.assertEqual(got, ["dock-token-1", ""])

    def test_leftover_socket_is_replaced(self):
        first = single.Server(lambda _t: None, self.path)
        first.server.close()                    # a crashed run may leave the socket file behind
        open(self.path, "a").close()
        got = []
        server = single.Server(got.append, self.path)
        try:
            self.assertTrue(server.server.isListening())
            self.assertEqual(self._launch_second("t2"), 0)
        finally:
            server.close()
        self.assertEqual(got, ["t2"])

    def test_socket_in_runtime_dir(self):
        old = os.environ.get("XDG_RUNTIME_DIR")
        os.environ["XDG_RUNTIME_DIR"] = self.tmp.name
        try:
            self.assertEqual(single.socket_path(), os.path.join(self.tmp.name, single.SOCKET_NAME))
        finally:
            if old is None:
                os.environ.pop("XDG_RUNTIME_DIR")
            else:
                os.environ["XDG_RUNTIME_DIR"] = old


if __name__ == "__main__":
    unittest.main()
