"""Sign in to the web app like a browser would, then open a customer page: `make smoke`.

    1. GET /                       → oauth2-proxy: "not signed in", redirect to Keycloak
    2. GET Keycloak's login page   → a form
    3. POST user + password        → Keycloak redirects back to /oauth2/callback with a code
    4. oauth2-proxy swaps the code for tokens, sets its cookie, redirects to /
    5. GET /customers/C0754        → web gets the user's token from oauth2-proxy, sends it to crm-api

Standard library only. Usage: python3 scripts/signin.py USER PASSWORD [BASE_URL]
"""

from __future__ import annotations

import html
import re
import socket
import sys
import urllib.parse
import urllib.request
from http.cookiejar import Cookie, CookieJar, DefaultCookiePolicy

# Browsers and curl send *.localhost to your own machine; Python asks the system resolver, which
# may not. Do what the browser does.
_resolve = socket.getaddrinfo


def _getaddrinfo(host: str, *args: object, **kwargs: object) -> list:
    return _resolve("127.0.0.1" if str(host).endswith(".localhost") else host, *args, **kwargs)  # type: ignore[arg-type]


socket.getaddrinfo = _getaddrinfo  # type: ignore[assignment]


class LocalhostIsSecure(DefaultCookiePolicy):
    """Keycloak marks its cookies `Secure`. Browsers send those to http://*.localhost too (a "secure context")."""

    def return_ok_secure(self, cookie: Cookie, request: urllib.request.Request) -> bool:
        """Like a browser: on *.localhost, plain HTTP counts as secure."""
        host = urllib.parse.urlsplit(request.get_full_url()).hostname or ""
        return host == "localhost" or host.endswith(".localhost") or super().return_ok_secure(cookie, request)


def sign_in(user: str, password: str, base: str = "http://localhost:8080") -> urllib.request.OpenerDirector:
    """Return an opener holding the signed-in session cookie."""
    browser = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar(LocalhostIsSecure())))
    login_page = browser.open(f"{base}/", timeout=10)  # redirected to Keycloak
    if "auth.localhost" not in login_page.url:
        raise SystemExit(f"expected a redirect to the sign-in page, got {login_page.url}")
    form = re.search(r'<form[^>]+id="kc-form-login"[^>]+action="([^"]+)"', login_page.read().decode())
    if not form:
        raise SystemExit("no login form on the sign-in page")
    data = urllib.parse.urlencode({"username": user, "password": password}).encode()
    landed = browser.open(html.unescape(form.group(1)), data=data, timeout=10)  # → callback → /
    if "auth.localhost" in landed.url:
        raise SystemExit(f"sign-in failed for {user} (wrong password?)")
    return browser


def main() -> None:
    """Sign in, open one customer page, print what a person would check."""
    user, password = sys.argv[1], sys.argv[2]
    base = sys.argv[3] if len(sys.argv) > 3 else "http://localhost:8080"
    browser = sign_in(user, password, base)
    page = browser.open(f"{base}/customers/C0754", timeout=60).read().decode()
    name = re.search(r"<h1>([^<]+)<", page)
    risk = re.search(r'class="pill (\w+)"', page)
    shown = re.search(r'class="user">\s*([^<\s]+)', page)
    print(f"signed in as {user}")
    print(f"customer page: {name.group(1).strip() if name else '?'}, churn risk {risk.group(1) if risk else '?'}")
    print(f"header says: {shown.group(1) if shown else '?'} · Sign out")


if __name__ == "__main__":
    main()
