"""XDG locations. WNY_HOME (tests) redirects config and cache into one folder."""
import os

from .version import PKG


def _base(env, fallback):
    override = os.environ.get("WNY_HOME")
    if override:
        return os.path.join(override, env.lower())
    return os.environ.get(env) or os.path.expanduser(fallback)


def config_dir():
    return os.path.join(_base("XDG_CONFIG_HOME", "~/.config"), PKG)


def cache_dir():
    return os.path.join(_base("XDG_CACHE_HOME", "~/.cache"), PKG)


def autostart_dir():
    return os.path.join(_base("XDG_CONFIG_HOME", "~/.config"), "autostart")


def data_root():
    """Folder holding qml/ and icons/: the source tree or /usr/share/linux-weather-near-you."""
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return here


def write_atomic(path, text):
    """Write via a temp file + rename so a crash never leaves half a file."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.tmp-{os.getpid()}"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
