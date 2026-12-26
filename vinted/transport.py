"""Small, synchronous HTTP transport for public marketplace data."""

from email.utils import parsedate_to_datetime
from time import time
from typing import get_args
from urllib.parse import urljoin, urlsplit

import requests

from ._version import __version__
from .exceptions import (
    HTTPError,
    InvalidResponseError,
    InvalidUrlException,
    RateLimitExceededException,
    TransportError,
)
from .models.other import Domain

# The marketplace and the preferred language for display are independent.
_MARKET_LOCALES: dict[Domain, str] = {
    "at": "de-AT",
    "be": "fr-BE",
    "co.uk": "en-GB",
    "com": "en-US",
    "cz": "cs-CZ",
    "de": "de-DE",
    "dk": "da-DK",
    "es": "es-ES",
    "fi": "fi-FI",
    "fr": "fr-FR",
    "gr": "el-GR",
    "hr": "hr-HR",
    "hu": "hu-HU",
    "it": "it-IT",
    "lt": "lt-LT",
    "lu": "fr-LU",
    "nl": "nl-NL",
    "pl": "pl-PL",
    "pt": "pt-PT",
    "ro": "ro-RO",
    "se": "sv-SE",
    "sk": "sk-SK",
}


def _operation(url: str) -> str:
    """Describe the failed request without exposing search terms, URLs or IDs."""
    path = urlsplit(url).path
    if path in ("", "/"):
        return "home"
    if path == "/svc-catalogue/items":
        return "catalog"
    if path.startswith("/items/"):
        return "item"
    if path.startswith("/member/"):
        return "member"
    if path.startswith("/api/v2/wardrobe/"):
        return "wardrobe"
    return "request"


def _retry_after(value: str) -> int:
    try:
        return max(0, int(value))
    except ValueError:
        try:
            return max(0, int(parsedate_to_datetime(value).timestamp() - time()))
        except (ValueError, TypeError, OverflowError):
            return 0


class GuestTransport:
    """One anonymous HTTP session. Use one client per thread.

    A caller may supply a dedicated guest session and override get() to add
    metrics or local caching. External sessions remain owned by the caller.
    """

    def __init__(
        self,
        domain: Domain = "pl",
        language: str = "en-US",
        proxy: str | None = None,
        *,
        timeout: float | tuple[float, float] = (5, 20),
        session: requests.Session | None = None,
    ):
        if domain not in get_args(Domain):
            raise InvalidUrlException("Unknown marketplace domain.")
        self.host = f"vinted.{domain}"
        self.origin = f"https://www.{self.host}"
        self.timeout = timeout
        self._owned = session is None
        self.session = requests.Session() if session is None else session
        if self._owned:
            self.session.headers.update(
                {
                    "User-Agent": f"vinted-api-wrapper/{__version__} (+https://github.com/Pawikoski/vinted-api-wrapper)"
                }
            )
        self.language = language
        self.locale = _MARKET_LOCALES[domain]
        self.update_proxy(proxy)

    def update_proxy(self, proxy: str | None) -> None:
        self.proxies = {"http": proxy, "https": proxy} if proxy else {}

    def close(self) -> None:
        if self._owned:
            self.session.close()

    def _validate(self, url: str) -> None:
        try:
            parts = urlsplit(url)
            if (
                parts.scheme == "https"
                and parts.hostname in {self.host, f"www.{self.host}", f"api.{self.host}"}
                and parts.username is None
                and parts.password is None
                and parts.port in (None, 443)
                and "\\" not in url
                and not any(c.isspace() for c in url)
            ):
                return
        except ValueError:
            pass
        raise InvalidUrlException("Expected an HTTPS URL on the selected marketplace.")

    def get(self, url: str, *, headers: dict | None = None) -> requests.Response:
        """Fetch public data, following only redirects on this marketplace."""
        for _ in range(5):
            self._validate(url)
            request_headers = {"Accept-Language": self.language, **(headers or {})}
            if urlsplit(url).hostname == f"api.{self.host}":
                request_headers.setdefault("Locale", self.locale)
            try:
                response = self.session.get(
                    url,
                    headers=request_headers,
                    timeout=self.timeout,
                    proxies=self.proxies.copy(),
                    allow_redirects=False,
                )
            except requests.RequestException as exc:
                raise TransportError(f"Request failed ({type(exc).__name__}).") from None
            if response.is_redirect:
                url = urljoin(url, response.headers["Location"])
                continue
            if not 200 <= response.status_code < 300:
                error = RateLimitExceededException if response.status_code == 429 else HTTPError
                operation = _operation(url)
                raise error(
                    f"Vinted returned HTTP {response.status_code} ({operation}).",
                    status=response.status_code,
                    retry_after=_retry_after(response.headers.get("Retry-After", "")),
                    operation=operation,
                )
            return response
        raise TransportError("Too many redirects.")

    def _cookies(self):
        for cookie in self.session.cookies:
            if cookie.domain.lstrip(".") in {self.host, f"www.{self.host}"} and cookie.name in {
                "access_token_web",
                "refresh_token_web",
            }:
                yield cookie

    def has_guest_session(self) -> bool:
        return any(
            cookie.name == "access_token_web"
            and cookie.domain.lstrip(".") == self.host
            and not cookie.is_expired()
            for cookie in self._cookies()
        )

    def has_guest_cookies(self) -> bool:
        return any(self._cookies())

    def clear_guest_session(self) -> None:
        for cookie in list(self._cookies()):
            self.session.cookies.clear(cookie.domain, cookie.path, cookie.name)

    def _start_guest_session(self) -> None:
        self.clear_guest_session()
        self.get(self.origin + "/")

    def json(self, url: str) -> dict:
        """Read a JSON object. Renew a cached, expired guest session at most once."""
        self._validate(url)
        cached = self.has_guest_session()
        if not cached:
            self._start_guest_session()
        headers = {"Accept": "application/json"}
        try:
            response = self.get(url, headers=headers)
        except HTTPError as exc:
            if not cached or exc.status != 401 or exc.retry_after:
                raise
            self._start_guest_session()
            if not self.has_guest_session():
                raise
            response = self.get(url, headers=headers)
        try:
            data = response.json()
        except ValueError:
            raise InvalidResponseError("Expected a JSON response.", reason="json") from None
        if (
            not isinstance(data, dict)
            or data.get("error")
            or data.get("code") not in (0, "0", None)
        ):
            raise InvalidResponseError(
                "The service returned an error or invalid response.", reason="catalog"
            )
        return data
