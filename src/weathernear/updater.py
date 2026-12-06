"""New versions from the app's GitHub releases (same scheme as Savanna Browser's updater).

check()    asks api.github.com for the latest release (once a day by default; GitHub sees the
           IP address and the User-Agent, nothing else: no location, no settings);
download() fetches the release's .deb only from this repository's release-download address,
           checks its size and the SHA-256 digest GitHub publishes with the asset (no digest →
           no install: the user gets the release page instead), then the package's own
           Package/Version fields (dpkg-deb);
install_command() is `pkexec apt-get install` – the system (polkit) asks for the password,
           never this app.
No Qt here: the Qt side (weathernear/updates.py) runs these in a worker thread.
"""
import hashlib
import os
import re
import subprocess
import urllib.request

from . import http
from .version import PKG, REPO_URL, USER_AGENT

API_LATEST = "https://api.github.com/repos/jgu-linux-apps/linux-weather-near-you/releases/latest"
DOWNLOAD_PREFIX = REPO_URL + "/releases/download/"
_VERSION = re.compile(r"^\d+\.\d+\.\d+$")
_DIGEST = re.compile(r"^sha256:([0-9a-f]{64})$")
CHUNK = 64 * 1024


class UpdateError(Exception):
    pass


def parse(v):
    return tuple(int(x) for x in v.split("."))


def newer(a, b):
    """True when version a is newer than b ("0.1.10" > "0.1.9")."""
    return parse(a) > parse(b)


def check(current, get_json=None):
    """The latest release if it is newer than `current`, else None.
    Returns {version, url, size, digest (hex or None), page, notes}."""
    get_json = get_json or http.get_json
    try:
        rel = get_json(API_LATEST, headers={"Accept": "application/vnd.github+json"}, timeout=15)
    except http.ApiError as e:
        if e.status == 404:                   # no release published (yet)
            return None
        raise
    rel = getattr(rel, "data", rel)
    version = str(rel.get("tag_name") or "").lstrip("v")
    if not _VERSION.match(version) or not newer(version, current):
        return None
    name = f"{PKG}_{version}_all.deb"
    asset = next((a for a in rel.get("assets") or [] if a.get("name") == name), None)
    page = str(rel.get("html_url") or f"{REPO_URL}/releases/tag/v{version}")
    if not page.startswith(REPO_URL + "/releases"):
        page = f"{REPO_URL}/releases/tag/v{version}"
    out = {"version": version, "page": page, "notes": str(rel.get("body") or "")[:4000],
           "url": None, "size": 0, "digest": None}
    if asset:
        url = str(asset.get("browser_download_url") or "")
        if url.startswith(DOWNLOAD_PREFIX):
            out["url"] = url
            out["size"] = int(asset.get("size") or 0)
            m = _DIGEST.match(str(asset.get("digest") or ""))
            out["digest"] = m.group(1) if m else None
    return out


def installable(rel):
    """Only a release with a .deb from our own release address and a published digest is installed
    by the app; otherwise the user is sent to the release page."""
    return bool(rel and rel.get("url") and rel.get("digest") and rel.get("size"))


def download(rel, dest_dir, progress=None, opener=None, cancelled=None):
    """Download the release .deb into dest_dir, verify it and return its path."""
    if not installable(rel):
        raise UpdateError("not installable")
    os.makedirs(dest_dir, exist_ok=True)
    dest = os.path.join(dest_dir, f"{PKG}_{rel['version']}_all.deb")
    part = dest + ".part"
    req = urllib.request.Request(rel["url"], headers={"User-Agent": USER_AGENT})
    open_ = opener or urllib.request.urlopen
    h = hashlib.sha256()
    got = 0
    try:
        with open_(req, timeout=30) as resp, open(part, "wb") as f:
            final = getattr(resp, "geturl", lambda: rel["url"])()
            # GitHub redirects to its asset storage; anything else is suspicious
            if not (final.startswith("https://") and (final.startswith(DOWNLOAD_PREFIX)
                    or ".githubusercontent.com/" in final)):
                raise UpdateError("unexpected download address")
            while True:
                if cancelled and cancelled():
                    raise UpdateError("cancelled")
                chunk = resp.read(CHUNK)
                if not chunk:
                    break
                f.write(chunk)
                h.update(chunk)
                got += len(chunk)
                if got > rel["size"]:
                    raise UpdateError("file larger than announced")
                if progress:
                    progress(got / rel["size"])
        if got != rel["size"]:
            raise UpdateError("incomplete download")
        if h.hexdigest() != rel["digest"]:
            raise UpdateError("checksum mismatch")
        os.replace(part, dest)
    except UpdateError:
        _rm(part)
        raise
    except Exception as e:  # noqa: BLE001 - network/disk: one message for the banner
        _rm(part)
        raise UpdateError(f"download failed: {e}") from e
    problem = verify_deb(dest, rel["version"])
    if problem:
        _rm(dest)
        raise UpdateError(problem)
    return dest


def verify_deb(path, version, run=None):
    """None when the file is our package in the expected version, else what is wrong."""
    run = run or subprocess.run
    try:
        res = run(["dpkg-deb", "-f", path, "Package", "Version"], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as e:
        return f"cannot read package: {e}"
    if res.returncode != 0:
        return "not a Debian package"
    fields = dict(line.split(": ", 1) for line in res.stdout.splitlines() if ": " in line)
    if fields.get("Package") != PKG:
        return "wrong package"
    if fields.get("Version") != version:
        return "wrong version"
    return None


def install_command(path):
    return ["pkexec", "/usr/bin/apt-get", "install", "-y", os.path.abspath(path)]


def _rm(p):
    try:
        os.remove(p)
    except OSError:
        pass
