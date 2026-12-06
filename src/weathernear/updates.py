"""Update checks for QML (App.updates): state, a daily timer, the one-time notification per version,
download in a worker thread, install through pkexec (QProcess, so the UI stays responsive) and a
restart into the new version.

States: idle · checking · latest (manual check found nothing) · available · downloading ·
installing · installed · error. The logic of talking to GitHub lives in updater.py.
"""
import logging
import os
import sys
import time

from PySide6.QtCore import Property, QCoreApplication, QObject, QProcess, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices

from . import notify, updater
from .paths import cache_dir
from .version import VERSION

log = logging.getLogger(__name__)

DAY = 24 * 3600
FIRST_CHECK_MS = 20 * 1000          # after start-up, when the forecast has had its turn
TICK_MS = 60 * 60 * 1000            # look every hour whether a day has passed since the last check


class Updates(QObject):
    changed = Signal()
    _checked = Signal(object)           # (release|None, error|None, manual) from a worker
    _progress = Signal(float)
    _downloaded = Signal(object)        # (path|None, error|None)

    def __init__(self, settings, pool, translate, parent=None, check=None, download=None,
                 start_process=None, notifier=None):
        super().__init__(parent)
        self.settings = settings
        self.pool = pool
        self.t = translate
        self._check = check or updater.check
        self._download = download or updater.download
        self._start_process = start_process
        self._notify = notifier or notify.send
        self._state = "idle"
        self._rel = None
        self._progress_v = 0.0
        self._error = ""
        self._proc = None
        self._installed = False             # the new version is on disk; this process is the old one
        self._checked.connect(self._on_checked)
        self._progress.connect(self._on_progress)
        self._downloaded.connect(self._on_downloaded)
        self.timer = QTimer(self, interval=TICK_MS)
        self.timer.timeout.connect(self.tick)
        self.first = QTimer(self, singleShot=True, interval=FIRST_CHECK_MS)
        self.first.timeout.connect(self.tick)
        self._stopped = False

    def start(self):
        self._stopped = False
        self.timer.start()
        self.first.start()

    def stop(self):
        """On shutdown: no more checks (the worker pool is going away)."""
        self._stopped = True
        self.timer.stop()
        self.first.stop()

    # ---- checking ------------------------------------------------------------------------
    @Slot()
    def tick(self):
        """Automatic check: on, nothing in progress, and a day since the last one."""
        if self._stopped or not self.settings.get("update_check") or self._state in ("checking", "downloading", "installing"):
            return
        last = self.settings.get("update_last_check") or 0
        if time.time() - last < DAY - 600:
            return
        self._begin_check(False)

    @Slot()
    def checkNow(self):
        if self._state in ("checking", "downloading", "installing"):
            return
        self._begin_check(True)

    def _begin_check(self, manual):
        self._set("checking")

        def work():
            try:
                return self._check(VERSION), None, manual
            except Exception as e:  # noqa: BLE001 - offline, rate limit, bad JSON: one message
                return None, str(e), manual
        fut = self.pool.submit(work)
        fut.add_done_callback(lambda f: self._checked.emit(f.result()))

    def _on_checked(self, result):
        rel, err, manual = result
        self.settings.set("update_last_check", int(time.time()))
        if err:
            log.info("update check failed: %s", err)
            # an automatic check that fails stays silent; a manual one says so
            self._error = self.t("upd.err.check") if manual else ""
            self._set("error" if manual else ("available" if self._rel else "idle"))
            return
        if not rel:
            self._rel = None
            self._set("latest" if manual else "idle")
            return
        self._rel = rel
        self._set("available")
        if self.settings.get("update_notified") != rel["version"]:
            self.settings.set("update_notified", rel["version"])
            self._notify(self.t("upd.notify.title"), self.t("upd.notify.body").format(v=rel["version"]))

    # ---- installing ----------------------------------------------------------------------
    @Slot()
    def install(self):
        if not self._rel or self._installed or self._state in ("downloading", "installing"):
            return
        if not updater.installable(self._rel):
            self.openPage()
            return
        self._progress_v = 0.0
        self._set("downloading")
        rel = dict(self._rel)
        dest = os.path.join(cache_dir(), "updates")

        def work():
            try:
                return self._download(rel, dest, progress=self._progress.emit), None
            except Exception as e:  # noqa: BLE001
                return None, str(e)
        fut = self.pool.submit(work)
        fut.add_done_callback(lambda f: self._downloaded.emit(f.result()))

    def _on_progress(self, p):
        self._progress_v = max(0.0, min(1.0, p))
        self.changed.emit()

    def _on_downloaded(self, result):
        path, err = result
        if err:
            log.warning("update download failed: %s", err)
            self._error = self.t("upd.err.download")
            self._set("error")
            return
        self._set("installing")
        cmd = updater.install_command(path)
        if self._start_process:                       # tests
            self._start_process(cmd, self._on_install_finished)
            return
        self._proc = QProcess(self)
        self._proc.finished.connect(lambda code, _status: self._on_install_finished(code))
        self._proc.errorOccurred.connect(lambda _e: self._on_install_finished(-1))
        self._proc.start(cmd[0], cmd[1:])

    def _on_install_finished(self, code):
        if self._state != "installing":
            return
        if code == 0:
            self._installed = True
            self._set("installed")
            return
        # pkexec: 126 = the user dismissed the password dialog, 127 = not authorised
        self._error = self.t("upd.err.cancelled") if code in (126, 127) else self.t("upd.err.install")
        self._set("error")

    @Slot()
    def restart(self):
        """Start the new version and quit this one. The new process waits a moment so this one has
        released the single-instance socket."""
        exe = "/usr/bin/linux-weather-near-you"
        if not os.path.exists(exe):
            exe = os.path.abspath(sys.argv[0])
        QProcess.startDetached("/bin/sh", ["-c", f'sleep 1.5; exec "{exe}"'])
        QCoreApplication.quit()

    @Slot()
    def openPage(self):
        page = (self._rel or {}).get("page") or updater.REPO_URL + "/releases"
        QDesktopServices.openUrl(QUrl(page))

    @Slot()
    def dismiss(self):
        """Hide the banner for this session (the menu still offers the update)."""
        if self._state in ("latest", "error"):
            self._set("available" if self._rel else "idle")
        elif self._state in ("available", "installed"):
            self._set("dismissed")

    # ---- QML -----------------------------------------------------------------------------
    def _set(self, state):
        self._state = state
        if state != "error":
            self._error = ""
        self.changed.emit()

    @Property(str, notify=changed)
    def state(self):
        return self._state

    @Property(str, notify=changed)
    def version(self):
        return (self._rel or {}).get("version", "")

    @Property(str, notify=changed)
    def current(self):
        return VERSION

    @Property(str, notify=changed)
    def notes(self):
        return (self._rel or {}).get("notes", "")

    @Property(float, notify=changed)
    def progress(self):
        return self._progress_v

    @Property(str, notify=changed)
    def error(self):
        return self._error

    @Property(bool, notify=changed)
    def hasUpdate(self):
        return self._rel is not None

    @Property(bool, notify=changed)
    def installed(self):
        return self._installed

    @Property(bool, notify=changed)
    def auto(self):
        return bool(self.settings.get("update_check"))

    @Slot(bool)
    def setAuto(self, on):
        self.settings.set("update_check", bool(on))
        self.changed.emit()
        if on:
            self.tick()
