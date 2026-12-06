"""Qt bootstrap: application, fonts, system light/dark, QML engine."""
import argparse
import logging
import os
import signal
import sys

from .version import APP_ID, APP_NAME, VERSION


ICON_HELPER = "/usr/lib/linux-weather-near-you/icon-watch.sh"


def _start_icon_helper():
    """The dock/menu icon follows light/dark through a small helper started at login; start it now
    too if it is not running (first run after installing, no re-login needed)."""
    if not os.path.exists(ICON_HELPER):
        return
    for pid in os.listdir("/proc"):
        if pid.isdigit():
            try:
                with open(f"/proc/{pid}/cmdline", "rb") as f:
                    if ICON_HELPER.encode() in f.read():
                        return
            except OSError:
                continue
    import subprocess
    subprocess.Popen([ICON_HELPER], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="linux-weather-near-you")
    ap.add_argument("--version", action="version", version=f"{APP_NAME} {VERSION}")
    ap.add_argument("--debug", action="store_true")
    # development: save a picture of the window after a few seconds and quit (UI checks without a screen grab)
    ap.add_argument("--screenshot", metavar="PNG", help=argparse.SUPPRESS)
    ap.add_argument("--page", choices=("now", "h48", "d14", "map", "storm"), help=argparse.SUPPRESS)
    ap.add_argument("--map-layer", choices=("precip", "temp", "wind", "clouds", "storm"), help=argparse.SUPPRESS)
    ap.add_argument("--map-time", type=float, help=argparse.SUPPRESS)
    ap.add_argument("--wait", type=float, default=6.0, help=argparse.SUPPRESS)
    ap.add_argument("--dialog", choices=("location", "loccard", "menu", "settings", "about"), help=argparse.SUPPRESS)
    ap.add_argument("--sky", choices=("sun", "clouds", "rain", "storm", "snow", "fog", "night"), help=argparse.SUPPRESS)
    args, qt_args = ap.parse_known_args(argv if argv is not None else sys.argv[1:])
    logging.basicConfig(level=logging.DEBUG if args.debug else logging.INFO,
                        format="%(levelname)s %(name)s: %(message)s")

    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")   # our own Aurora look, no native style
    from PySide6.QtCore import QTimer, QUrl, Qt
    from PySide6.QtGui import QFontDatabase, QGuiApplication, QIcon
    from PySide6.QtQml import QQmlApplicationEngine
    from PySide6.QtQuick import QQuickWindow  # noqa: F401 - root object is then wrapped as QQuickWindow
    from PySide6.QtWidgets import QApplication   # widgets: needed by QSystemTrayIcon

    from .backend import Backend
    from .paths import data_root

    QGuiApplication.setDesktopFileName(APP_ID)
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication([sys.argv[0], *qt_args])
    app.setQuitOnLastWindowClosed(False)      # the window may hide to the tray; quitting is explicit
    app.setApplicationName("linux-weather-near-you")
    app.setApplicationDisplayName("Linux Weather Near You")
    app.setApplicationVersion(VERSION)
    app.setOrganizationName("JGu")
    from . import single
    if not args.screenshot and single.activate_running():
        logging.info("already running: asked that window to come to the front")
        return 0
    root = data_root()
    app.setWindowIcon(QIcon(os.path.join(root, "icons", "hicolor", "scalable", "apps", "linux-weather-near-you.svg")))

    fonts_dir = os.path.join(root, "fonts")
    if os.path.isdir(fonts_dir):
        for name in sorted(os.listdir(fonts_dir)):
            if name.lower().endswith((".ttf", ".otf")):
                QFontDatabase.addApplicationFont(os.path.join(fonts_dir, name))

    from .system import System
    system = System(root)
    backend = Backend()
    engine = QQmlApplicationEngine()
    from .mapimages import FieldProvider
    engine.addImageProvider("wnyfield", FieldProvider(backend))
    ctx = engine.rootContext()
    ctx.setContextProperty("App", backend)
    ctx.setContextProperty("System", system)
    engine.load(QUrl.fromLocalFile(os.path.join(root, "qml", "Main.qml")))
    if not engine.rootObjects():
        logging.error("QML failed to load")
        return 1
    backend.start()
    app.aboutToQuit.connect(backend.shutdown)
    if not args.screenshot:
        _start_icon_helper()
    win = engine.rootObjects()[0]
    if args.page:
        win.setProperty("page", args.page)
    if args.dialog:
        win.setProperty("devDialog", args.dialog)
    if args.sky:
        win.setProperty("devSky", args.sky)
    if args.map_layer or args.map_time is not None:
        from PySide6.QtCore import QObject as _QO
        mv = win.findChild(_QO, "mapView")
        if mv is not None:
            if args.map_layer:
                mv.setProperty("mapLayer", args.map_layer)
            if args.map_time is not None:
                mv.setProperty("tt", args.map_time)
    system.watch(win)
    if args.debug:                      # rendering cost check: frames drawn per 5 s
        frames = [0]
        win.frameSwapped.connect(lambda: frames.__setitem__(0, frames[0] + 1))

        def report():
            logging.debug("frames in the last 5 s: %d (animating=%s: app=%s system=%s exposed=%s visibility=%s)",
                          frames[0], win.property("animating"), backend.animations, system.animations,
                          system.exposed, win.visibility())
            frames[0] = 0
        fps_timer = QTimer(app, interval=5000)
        fps_timer.timeout.connect(report)
        fps_timer.start()

    from .tray import Tray
    tray = Tray(backend)
    if not args.screenshot:             # development pictures never touch the real dock icon
        from .dockicon import DockIcon
        family = "Outfit" if "Outfit" in QFontDatabase.families() else "Ubuntu Sans"
        dock = DockIcon(backend, system, family)
        dock.update()
        app.aboutToQuit.connect(dock.restore)

    def show_window(token=None):
        """Bring the window to the front, also when other windows cover it. On Wayland only a
        valid activation token (from the panel click or a later dock launch) may raise a window."""
        token = token or tray.take_activation_token()
        if token:
            os.environ["XDG_ACTIVATION_TOKEN"] = token     # Qt's Wayland plugin uses and clears it
        elif win.isVisible() and not win.isActive():
            win.hide()                                     # no token: a freshly mapped window goes on top
        win.show()
        if win.visibility() == win.Visibility.Minimized:
            win.showNormal()
        win.raise_()
        win.requestActivate()

    def toggle_window():
        if win.isVisible() and win.isExposed():
            win.hide()
        else:
            show_window()
    tray.showWindow.connect(show_window)
    tray.toggleWindow.connect(toggle_window)
    tray.quitRequested.connect(app.quit)
    if not args.screenshot:             # a later launch (dock, menu) shows this window instead
        instance = single.Server(lambda token: show_window(token or None))
        app.aboutToQuit.connect(instance.close)
    app.aboutToQuit.connect(tray.hide)
    if args.screenshot:
        def shot():
            try:
                win.grabWindow().save(args.screenshot)
            finally:
                app.quit()
        QTimer.singleShot(int(args.wait * 1000), shot)
    signal.signal(signal.SIGINT, lambda *_: app.quit())
    return app.exec()
