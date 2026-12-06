"""Update checks: GitHub release parsing, the verified download, the install command and the Qt
state machine (weathernear/updates.py). No network: get_json, the opener, dpkg-deb and pkexec are
fakes."""
import hashlib
import io
import os
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from weathernear import http, updater  # noqa: E402
from weathernear.version import PKG, REPO_URL, VERSION  # noqa: E402

# the functions themselves (qtapp swaps updater.check/download for offline stubs in Qt tests)
CHECK, DOWNLOAD = updater.check, updater.download
DATA = b"!<arch>\n" + b"x" * 200_000
DIGEST = hashlib.sha256(DATA).hexdigest()


def release(tag="v9.9.9", digest="sha256:" + DIGEST, url=None, size=len(DATA)):
    v = tag.lstrip("v")
    name = f"{PKG}_{v}_all.deb"
    return {"tag_name": tag, "html_url": f"{REPO_URL}/releases/tag/{tag}", "body": "notes",
            "assets": [{"name": "other.txt", "browser_download_url": "x"},
                       {"name": name, "size": size, "digest": digest,
                        "browser_download_url": url or f"{REPO_URL}/releases/download/{tag}/{name}"}]}


def getter(data=None, exc=None):
    calls = []

    def get_json(url, **kw):
        calls.append(url)
        if exc:
            raise exc
        return data
    get_json.calls = calls
    return get_json


class Resp(io.BytesIO):
    def __init__(self, data, final):
        super().__init__(data)
        self.final = final

    def geturl(self):
        return self.final


def opener(data=DATA, final=None):
    def open_(req, timeout=None):
        return Resp(data, final or req.full_url)
    return open_


class FakeRun:
    def __init__(self, out, code=0):
        self.out, self.code = out, code

    def __call__(self, cmd, **kw):
        class R:
            pass
        r = R()
        r.returncode, r.stdout = self.code, self.out
        return r


class Check(unittest.TestCase):
    def test_versions(self):
        self.assertTrue(updater.newer("0.1.10", "0.1.9"))
        self.assertFalse(updater.newer("0.1.8", "0.1.8"))
        self.assertFalse(updater.newer("0.1.7", "0.1.8"))

    def test_newer_release(self):
        g = getter(release())
        rel = CHECK("0.1.8", get_json=g)
        self.assertEqual(g.calls, [updater.API_LATEST])
        self.assertEqual(rel["version"], "9.9.9")
        self.assertEqual(rel["digest"], DIGEST)
        self.assertEqual(rel["size"], len(DATA))
        self.assertTrue(rel["url"].startswith(updater.DOWNLOAD_PREFIX))
        self.assertTrue(updater.installable(rel))

    def test_same_or_older_is_none(self):
        self.assertIsNone(CHECK("9.9.9", get_json=getter(release())))
        self.assertIsNone(CHECK("0.1.8", get_json=getter(release("v0.1.2"))))
        self.assertIsNone(CHECK("0.1.8", get_json=getter(release("nightly"))))

    def test_no_release_yet(self):
        self.assertIsNone(CHECK("0.1.8", get_json=getter(exc=http.ApiError(404))))
        with self.assertRaises(http.ApiError):
            CHECK("0.1.8", get_json=getter(exc=http.ApiError(500)))

    def test_without_digest_or_foreign_url_not_installable(self):
        self.assertFalse(updater.installable(CHECK("0.1.8", get_json=getter(release(digest=None)))))
        rel = CHECK("0.1.8", get_json=getter(release(url="https://evil.example/x.deb")))
        self.assertIsNone(rel["url"])
        self.assertFalse(updater.installable(rel))
        self.assertTrue(rel["page"].startswith(REPO_URL))     # still offers the release page

    def test_install_command_uses_pkexec_apt(self):
        cmd = updater.install_command("x.deb")
        self.assertEqual(cmd[:4], ["pkexec", "/usr/bin/apt-get", "install", "-y"])
        self.assertTrue(os.path.isabs(cmd[4]))


class Download(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.rel = CHECK("0.1.8", get_json=getter(release()))
        self.ok_deb = FakeRun(f"Package: {PKG}\nVersion: 9.9.9\n")
        self._verify = updater.verify_deb
        updater.verify_deb = lambda path, v, run=None: self._verify(path, v, run=self.ok_deb)

    def tearDown(self):
        updater.verify_deb = self._verify
        self.tmp.cleanup()

    def files(self):
        return sorted(os.listdir(self.tmp.name))

    def test_verified_download(self):
        seen = []
        path = DOWNLOAD(self.rel, self.tmp.name, progress=seen.append, opener=opener())
        self.assertEqual(os.path.basename(path), f"{PKG}_9.9.9_all.deb")
        with open(path, "rb") as f:
            self.assertEqual(f.read(), DATA)
        self.assertAlmostEqual(seen[-1], 1.0)
        self.assertEqual(self.files(), [os.path.basename(path)])

    def test_github_storage_redirect_is_fine(self):
        DOWNLOAD(self.rel, self.tmp.name, opener=opener(final="https://release-assets.githubusercontent.com/a"))

    def test_bad_checksum_leaves_nothing(self):
        with self.assertRaisesRegex(updater.UpdateError, "checksum"):
            DOWNLOAD(self.rel, self.tmp.name, opener=opener(DATA[:-1] + b"y"))
        self.assertEqual(self.files(), [])

    def test_wrong_size(self):
        with self.assertRaises(updater.UpdateError):
            DOWNLOAD(self.rel, self.tmp.name, opener=opener(DATA[:-10]))
        with self.assertRaises(updater.UpdateError):
            DOWNLOAD(self.rel, self.tmp.name, opener=opener(DATA + b"z"))
        self.assertEqual(self.files(), [])

    def test_redirect_elsewhere_refused(self):
        with self.assertRaisesRegex(updater.UpdateError, "address"):
            DOWNLOAD(self.rel, self.tmp.name, opener=opener(final="https://evil.example/x.deb"))
        self.assertEqual(self.files(), [])

    def test_wrong_package_refused(self):
        self.ok_deb = FakeRun("Package: something-else\nVersion: 9.9.9\n")
        with self.assertRaisesRegex(updater.UpdateError, "wrong package"):
            DOWNLOAD(self.rel, self.tmp.name, opener=opener())
        self.assertEqual(self.files(), [])

    def test_verify_deb(self):
        v = self._verify
        self.assertIsNone(v("x", "9.9.9", run=FakeRun(f"Package: {PKG}\nVersion: 9.9.9\n")))
        self.assertEqual(v("x", "9.9.9", run=FakeRun(f"Package: {PKG}\nVersion: 9.9.8\n")), "wrong version")
        self.assertEqual(v("x", "9.9.9", run=FakeRun("", code=2)), "not a Debian package")

    def test_network_error_wrapped(self):
        def broken(req, timeout=None):
            raise OSError("no route")
        with self.assertRaisesRegex(updater.UpdateError, "download failed"):
            DOWNLOAD(self.rel, self.tmp.name, opener=broken)


try:
    from PySide6.QtCore import QEventLoop
except ImportError:  # pragma: no cover
    QEventLoop = None


class SyncPool:
    """Runs the work at once; the Qt signals still deliver the result through the event loop."""
    def submit(self, fn):
        from concurrent.futures import Future
        f = Future()
        f.set_result(fn())
        return f


@unittest.skipIf(QEventLoop is None, "PySide6 not installed")
class States(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import qtapp
        cls.app = qtapp.app()

    def setUp(self):
        from weathernear.config import Settings
        from weathernear.updates import Updates
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["WNY_HOME"] = self.tmp.name
        self.settings = Settings(os.path.join(self.tmp.name, "settings.json"))
        self.rel = CHECK(VERSION, get_json=getter(release()))
        self.answer = self.rel
        self.checks = 0
        self.notes = []
        self.procs = []
        self.dl_error = None

        def check(current):
            self.checks += 1
            if isinstance(self.answer, Exception):
                raise self.answer
            return self.answer

        def download(rel, dest, progress=None):
            if self.dl_error:
                raise updater.UpdateError(self.dl_error)
            progress(0.5)
            return os.path.join(dest, "x.deb")
        self.u = Updates(self.settings, SyncPool(), lambda k: k, check=check, download=download,
                         start_process=lambda cmd, done: self.procs.append((cmd, done)),
                         notifier=lambda t, b: self.notes.append((t, b)))

    def tearDown(self):
        self.tmp.cleanup()
        os.environ.pop("WNY_HOME", None)

    def spin(self):
        for _ in range(5):
            self.app.processEvents(QEventLoop.AllEvents, 10)

    def test_auto_check_once_a_day_and_notifies_once(self):
        self.u.tick()
        self.spin()
        self.assertEqual(self.checks, 1)
        self.assertEqual(self.u.state, "available")
        self.assertTrue(self.u.hasUpdate)
        self.assertEqual(self.u.version, "9.9.9")
        self.assertEqual(self.notes, [("upd.notify.title", "upd.notify.body")])
        self.u.tick()                                   # same day: no second request
        self.spin()
        self.assertEqual(self.checks, 1)
        self.settings.set("update_last_check", int(time.time()) - 2 * 86400)
        self.u.tick()
        self.spin()
        self.assertEqual(self.checks, 2)
        self.assertEqual(len(self.notes), 1)            # the same version is announced once

    def test_auto_off_never_checks(self):
        self.u.setAuto(False)
        self.u.tick()
        self.spin()
        self.assertEqual(self.checks, 0)
        self.assertFalse(self.settings.get("update_check"))
        self.u.checkNow()                               # a manual check still works
        self.spin()
        self.assertEqual(self.checks, 1)

    def test_manual_check_latest_and_error(self):
        self.answer = None
        self.u.checkNow()
        self.spin()
        self.assertEqual(self.u.state, "latest")
        self.u.dismiss()
        self.assertEqual(self.u.state, "idle")
        self.answer = http.NetworkError("offline")
        self.u.checkNow()
        self.spin()
        self.assertEqual(self.u.state, "error")
        self.assertEqual(self.u.error, "upd.err.check")

    def test_failed_auto_check_is_silent(self):
        self.answer = http.NetworkError("offline")
        self.u.tick()
        self.spin()
        self.assertEqual(self.u.state, "idle")
        self.assertEqual(self.notes, [])

    def test_install_flow_and_restart_offer(self):
        self.u.checkNow()
        self.spin()
        self.u.install()
        self.spin()
        self.assertEqual(self.u.state, "installing")
        self.assertAlmostEqual(self.u.progress, 0.5)
        cmd, done = self.procs[0]
        self.assertEqual(cmd[0], "pkexec")
        self.assertTrue(cmd[-1].endswith("x.deb"))
        done(0)
        self.assertEqual(self.u.state, "installed")
        self.u.dismiss()
        self.assertEqual(self.u.state, "dismissed")
        self.assertTrue(self.u.installed)               # the ☰ menu now offers a restart
        self.u.install()                                # never a second install of the same version
        self.assertEqual(self.procs[1:], [])

    def test_password_dialog_cancelled(self):
        self.u.checkNow()
        self.spin()
        self.u.install()
        self.spin()
        self.procs[0][1](126)
        self.assertEqual(self.u.state, "error")
        self.assertEqual(self.u.error, "upd.err.cancelled")
        self.u.dismiss()
        self.assertEqual(self.u.state, "available")

    def test_bad_download_never_installs(self):
        self.dl_error = "checksum mismatch"
        self.u.checkNow()
        self.spin()
        self.u.install()
        self.spin()
        self.assertEqual(self.u.state, "error")
        self.assertEqual(self.u.error, "upd.err.download")
        self.assertEqual(self.procs, [])


if __name__ == "__main__":
    unittest.main()
