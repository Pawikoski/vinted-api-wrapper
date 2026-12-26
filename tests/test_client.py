import json
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from requests import Response

from vinted import (
    HTTPError,
    InvalidResponseError,
    InvalidUrlException,
    ItemState,
    Vinted,
)

LINK = "https://www.vinted.pl/items/41-boots"


def catalog(page, ids):
    return {
        "items": [{"title": f"Item {i}", "url": f"/items/{i}"} for i in ids],
        "pagination": {"current_page": page, "total_pages": 2, "time": 900},
    }


def component(data=None):
    if data is None:
        data = {
            "plugins": [
                {"type": "description", "data": {"item_id": "41", "description": "Unworn"}},
                {"type": "user_info_header", "data": {"item_id": "41", "seller_id": 93}},
                {
                    "type": "make_offer",
                    "data": {"item_id": "41", "photos": [{"url": "https://images.vinted.net/1"}]},
                },
            ],
            "item_id": "41",
            "is_closed": False,
        }
    response = Response()
    response._content = ("2:" + json.dumps(data)).encode()
    return response


class ClientTests(unittest.TestCase):
    def setUp(self):
        self.client = Vinted()
        self.addCleanup(self.client.close)

    def test_lazy_creation_and_close(self):
        with patch("requests.Session.get") as get, patch("requests.Session.close") as close:
            with Vinted(domain="co.uk") as client:
                self.assertEqual(client.base_url, "https://www.vinted.co.uk")
                get.assert_not_called()
            close.assert_called_once()

    def test_bounded_lazy_iteration(self):
        with patch.object(
            self.client.transport, "json", side_effect=[catalog(1, [1, 2]), catalog(2, [2, 3])]
        ) as get:
            items = self.client.iter_items(query="boots", brand_ids=[2, 3], max_pages=2)
            get.assert_not_called()
            self.assertEqual(next(items).id, 1)
            get.assert_called_once()
            self.assertEqual([i.id for i in items], [2, 3])
            params = parse_qs(urlsplit(get.call_args.args[0]).query)
            self.assertEqual(params["page"], ["2"])
            self.assertEqual(params["time"], ["900"])
            self.assertEqual(params["attribute_ids[brand]"], ["2,3"])
            self.assertEqual(params["search_text"], ["boots"])

    def test_stop_if_pagination_does_not_advance(self):
        with patch.object(self.client.transport, "json", return_value=catalog(1, [1])) as get:
            self.assertEqual(len(list(self.client.iter_pages())), 1)
            with self.assertRaises(InvalidResponseError):
                list(self.client.iter_pages(max_pages=4))
            self.assertEqual(get.call_count, 3)

    def test_legacy_and_new_detail_interfaces(self):
        with patch.object(self.client.transport, "get", return_value=component()) as get:
            self.assertEqual(self.client.item_details(LINK).seller_id, "93")
            self.assertEqual(get.call_args.args[0], LINK + "?_rsc")
            info = self.client.item_info(41)
            self.assertFalse(info.item.is_closed)
            self.assertEqual(info.item.user.id, 93)
            self.assertEqual(info.item.photos[0].url, "https://images.vinted.net/1")
            self.assertEqual(self.client.item_state(41), ItemState(True))
            self.assertEqual(self.client.fetch_offer_description(LINK), "Unworn")
            self.assertEqual(self.client.seller_id(41), "93")
            self.assertEqual(get.call_count, 5)

    def test_profile_lookup_is_opt_in(self):
        profile = Response()
        profile._content = b'<div data-testid="profile-location-info--content">Leeds</div>'
        with patch.object(self.client.transport, "get", side_effect=[component(), profile]) as get:
            self.assertEqual(self.client.item_details(41, include_location=True).location, "Leeds")
            self.assertEqual(get.call_args.args, ("https://www.vinted.pl/member/93",))

    def test_http_failure_is_never_an_empty_page(self):
        for status in (403, 404, 410, 429):
            with patch.object(
                self.client.transport, "get", side_effect=HTTPError("Error", status=status)
            ) as get:
                if status in (404, 410):
                    self.assertEqual(self.client.item_state(LINK), ItemState(False))
                else:
                    with self.assertRaises(HTTPError):
                        self.client.item_state(LINK)
                get.assert_called_once()

    def test_incomplete_cached_component_can_recover_once(self):
        self.client.transport.session.cookies.set("access_token_web", "guest", domain=".vinted.pl")
        with patch.object(
            self.client.transport, "get", side_effect=[component({}), component()]
        ) as get:
            self.assertEqual(self.client.item_details(41).description, "Unworn")
            self.assertEqual(get.call_count, 2)

    def test_bad_input_rejected_before_fetching(self):
        with patch.object(self.client.transport, "get") as get:
            with self.assertRaises(InvalidUrlException):
                self.client.fetch_offer_description("https://example.org/items/12")
            with self.assertRaises(InvalidUrlException):
                self.client.search(url="https://www.vinted.fr/catalog")
            with self.assertRaises(ValueError):
                list(self.client.iter_items(max_pages=0))
            get.assert_not_called()
