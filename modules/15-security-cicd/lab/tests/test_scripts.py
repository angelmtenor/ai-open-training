"""The sign-in script's two browser habits."""

import socket
import sys
import urllib.request
from http.cookiejar import Cookie
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import signin


def cookie(secure=True) -> Cookie:
    return Cookie(
        0, "k", "v", None, False, "auth.localhost", True, False, "/", True, secure, None, False, None, None, {}
    )


def test_secure_cookies_go_to_localhost_over_http_like_in_a_browser():
    policy = signin.LocalhostIsSecure()
    assert policy.return_ok_secure(cookie(), urllib.request.Request("http://auth.localhost:8080/realms/acme"))
    assert not policy.return_ok_secure(cookie(), urllib.request.Request("http://example.com/"))


def test_dot_localhost_resolves_to_this_machine():
    assert socket.getaddrinfo("auth.localhost", 80)[0][4][0] in {"127.0.0.1", "::1"}
