import unittest
from typing import get_args
from unittest.mock import patch

from requests import Response, Session, Timeout

from vinted import __version__
from vinted.exceptions import (
    HTTPError,
    InvalidResponseError,
    InvalidUrlException,
    RateLimitExceededException,
    TransportError,
)
from vinted.models.other import Domain
from vinted.transport import GuestTransport

URL = "https://api.vinted.pl/svc-catalogue/items"


def response(status=200, data=b'{"items":[]}', **headers):
    result = Response()
    result.status_code = status
    result._content = data
    result.headers.update(headers)
    return result


class TransportTests(unittest.TestCase):
    def setUp(self):
        self.transport = GuestTransport()
        self.addCleanup(self.transport.close)
        self.session = self.transport.session
        self.session.cookies.set("access_token_web", "guest", domain=".vinted.pl")

    def test_standalone_client_identifies_itself_for_home_and_catalog(self):
        self.transport.clear_guest_session()
        with patch.object(self.session, "send", return_value=response()) as send:
            self.transport.json(URL)
        self.assertEqual(len(send.call_args_list), 2)
        for call in send.call_args_list:
            request = call.args[0]
            self.assertEqual(
                request.headers["User-Agent"],
                f"vinted-api-wrapper/{__version__} (+https://github.com/Pawikoski/vinted-api-wrapper)",
            )

    def test_external_client_retains_its_own_identity(self):
        with Session() as session:
            session.headers["User-Agent"] = "ExampleClient/2.0"
            transport = GuestTransport(session=session)
            with patch.object(session, "send", return_value=response()) as send:
                transport.get(URL)
            self.assertEqual(send.call_args.args[0].headers["User-Agent"], "ExampleClient/2.0")
            self.assertEqual(session.headers["User-Agent"], "ExampleClient/2.0")

    def test_marketplace_is_independent_of_preferred_language(self):
        for domain in get_args(Domain):
            with self.subTest(domain=domain), Session() as session:
                transport = GuestTransport(domain=domain, language="en-US", session=session)
                with patch.object(session, "send", return_value=response()) as send:
                    transport.json(f"https://api.vinted.{domain}/svc-catalogue/items")
                home, catalog = (c.args[0] for c in send.call_args_list)
                self.assertNotIn("Locale", home.headers)
                self.assertEqual(catalog.headers["Accept-Language"], "en-US")
                expected = {"co.uk": "GB", "com": "US"}.get(domain, domain.upper())
                self.assertEqual(catalog.headers["Locale"].split("-")[1], expected)

    def test_guest_lifecycle_and_headers(self):
        self.transport.clear_guest_session()
        with patch.object(self.session, "get", return_value=response()) as get:
            self.assertEqual(self.transport.json(URL), {"items": []})
            self.assertEqual(get.call_args_list[0].args, ("https://www.vinted.pl/",))
            self.assertEqual(get.call_args.kwargs["headers"]["Accept"], "application/json")
            self.assertEqual(get.call_args.kwargs["timeout"], (5, 20))
            self.assertFalse(get.call_args.kwargs["allow_redirects"])

    def test_external_session_is_not_closed(self):
        with Session() as session, patch.object(session, "close") as close:
            GuestTransport(session=session).close()
            close.assert_not_called()

    def test_limited_or_rejected_requests_are_not_repeated(self):
        for status, error in [
            (429, RateLimitExceededException),
            (403, HTTPError),
            (401, HTTPError),
        ]:
            with patch.object(
                self.session, "get", return_value=response(status, **{"Retry-After": "45"})
            ) as get:
                with self.assertRaises(error) as seen:
                    self.transport.json(URL)
                self.assertEqual((seen.exception.status, seen.exception.retry_after), (status, 45))
                self.assertEqual(get.call_count, 1)

    def test_refusal_reports_the_failed_step_without_leaking_input_or_retrying(self):
        for operation, replies in [
            ("home", [response(403)]),
            ("catalog", [response(), response(403)]),
        ]:
            with (
                self.subTest(operation=operation),
                patch.object(self.session, "get", side_effect=replies) as get,
                self.assertRaises(HTTPError) as caught,
            ):
                self.transport.clear_guest_session()
                self.transport.json(URL + "?search_text=private")
            self.assertEqual(get.call_count, len(replies))
            self.assertEqual(caught.exception.operation, operation)
            self.assertIn(operation, str(caught.exception))
            self.assertNotIn("private", str(caught.exception))

    def test_rate_limit_reports_the_resource_without_its_id(self):
        for path, operation in [
            ("/items/123-private", "item"),
            ("/member/123", "member"),
            ("/api/v2/wardrobe/123/items", "wardrobe"),
            ("/unknown/123", "request"),
        ]:
            with (
                self.subTest(path=path),
                patch.object(self.session, "get", return_value=response(429)),
                self.assertRaises(RateLimitExceededException) as caught,
            ):
                self.transport.get(self.transport.origin + path)
            self.assertEqual(caught.exception.operation, operation)
            self.assertNotIn("123", str(caught.exception))

    def test_expired_guest_only_retried_once(self):
        self.session.cookies.set("theme", "dark", domain=".vinted.pl")

        def get(url, **kwargs):
            if url == "https://www.vinted.pl/":
                self.assertFalse(self.transport.has_guest_session())
                self.session.cookies.set("access_token_web", "new", domain=".vinted.pl")
                return response()
            return response(401)

        with (
            patch.object(self.session, "get", side_effect=get) as fetch,
            self.assertRaises(HTTPError),
        ):
            self.transport.json(URL)
        self.assertEqual(fetch.call_count, 3)
        self.assertEqual(self.session.cookies["theme"], "dark")

    def test_unrelated_redirect_is_never_followed(self):
        with patch.object(
            self.session, "get", return_value=response(302, Location="https://example.org")
        ) as get:
            with self.assertRaises(InvalidUrlException):
                self.transport.json(URL)
            get.assert_called_once()

    def test_unrecognized_responses_are_not_an_empty_search(self):
        for data in (b"<html>", b"[]", b'{"code":100}', b'{"error":true}'):
            with patch.object(self.session, "get", return_value=response(data=data)):
                with self.assertRaises(InvalidResponseError):
                    self.transport.json(URL)

    def test_transport_error_is_redacted(self):
        with patch.object(self.session, "get", side_effect=Timeout("private URL")):
            with self.assertRaises(TransportError) as caught:
                self.transport.json(URL)
        self.assertNotIn("private", str(caught.exception))
