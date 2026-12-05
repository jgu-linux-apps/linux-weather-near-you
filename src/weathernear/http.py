"""Small blocking HTTP client (stdlib only) for worker threads.

Every failure becomes one of the typed errors below, so the UI can tell the user what happened
(no internet, the service limited us, the service answered with nonsense) instead of a traceback.
"""
import email.utils
import json
import socket
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request

from .version import USER_AGENT

TIMEOUT = 15


class HttpError(Exception):
    kind = "error"


class NetworkError(HttpError):
    """No connection, DNS failure, timeout, TLS problem."""
    kind = "offline"


class RateLimited(HttpError):
    """HTTP 429 (or 503 with Retry-After): wait `retry_after` seconds."""
    kind = "rate_limited"

    def __init__(self, retry_after, message=""):
        super().__init__(message or f"rate limited, retry after {retry_after}s")
        self.retry_after = retry_after


class ApiError(HttpError):
    """The service answered with an error status (4xx/5xx) and maybe a reason."""
    kind = "api"

    def __init__(self, status, reason=""):
        super().__init__(f"HTTP {status}: {reason}" if reason else f"HTTP {status}")
        self.status = status
        self.reason = reason


class InvalidData(HttpError):
    """The body is not the JSON we expect."""
    kind = "invalid"


class Response:
    def __init__(self, status, data, headers):
        self.status = status          # 200 or 304
        self.data = data              # parsed JSON, None on 304
        self.headers = headers


def _retry_after(value, default=60):
    if not value:
        return default
    try:
        return max(1, int(value))
    except ValueError:
        when = email.utils.parsedate_to_datetime(value)
        if when is None:
            return default
        return max(1, int(when.timestamp() - time.time()))


def get_bytes(url, params=None, headers=None, timeout=TIMEOUT, opener=None, accept="*/*"):
    """GET url?params and return Response with the raw body in `data`. Raises HttpError subclasses."""
    if params:
        url = f"{url}?{urllib.parse.urlencode(params, safe=',:')}"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": accept, **(headers or {})})
    open_ = opener or urllib.request.urlopen
    try:
        with open_(req, timeout=timeout) as resp:
            body = resp.read()
            hdrs = dict(resp.headers.items())
            status = resp.status
    except urllib.error.HTTPError as e:
        with e:                      # the error object holds the open response: close it
            hdrs = dict(e.headers.items()) if e.headers else {}
            if e.code == 304:
                return Response(304, None, hdrs)
            if e.code == 429 or (e.code == 503 and "Retry-After" in hdrs):
                raise RateLimited(_retry_after(hdrs.get("Retry-After"))) from None
            reason = ""
            try:
                payload = json.loads(e.read() or b"{}")
                reason = str(payload.get("reason") or payload.get("error") or "")
            except (ValueError, AttributeError, OSError):
                pass
            raise ApiError(e.code, reason) from None
    except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError, ssl.SSLError) as e:
        raise NetworkError(str(getattr(e, "reason", e))) from None
    except OSError as e:
        raise NetworkError(str(e)) from None
    return Response(status, body, hdrs)


def get_json(url, params=None, headers=None, timeout=TIMEOUT, opener=None):
    """GET url?params and return Response with parsed JSON. Raises HttpError subclasses."""
    if params:
        url = f"{url}?{urllib.parse.urlencode(params, safe=',')}"
    res = get_bytes(url, None, headers, timeout, opener, accept="application/json")
    if res.status == 304:
        return res
    try:
        data = json.loads(res.data)
    except ValueError:
        raise InvalidData("response is not JSON") from None
    return Response(res.status, data, res.headers)
