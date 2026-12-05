"""One QApplication (offscreen) shared by every Qt test module: mixing QCoreApplication and
QApplication in one process crashes when a window is opened later."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")


def offline_lightning():
    """Tests never call EUMETSAT: the default lightning monitor's network access fails like offline.
    Tests that need lightning give the Backend their own monitor."""
    from weathernear import http, lightning

    def no_net(*a, **k):
        raise http.NetworkError("offline (test)")
    lightning.Monitor.__init__.__defaults__ = (no_net,)


def app():
    offline_lightning()
    from PySide6.QtWidgets import QApplication
    a = QApplication.instance() or QApplication([])
    a.setQuitOnLastWindowClosed(False)
    return a
