import unittest
from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit

from vinted.exceptions import HTTPError, InvalidResponseError
from vinted.marketplace import Marketplace, parse_member_items
from vinted.models.items import DetailedItem
from vinted.models.users import DetailedUser


class FixtureClient(Marketplace):
    domain = "pl"
    base_url = "https://www.vinted.pl"
    api_url = base_url + "/api/v2"

    def __init__(self):
        self._json = Mock()
        self._get = Mock()


class MarketplaceTests(unittest.TestCase):
    def setUp(self):
        self.client = FixtureClient()
        self.read = self.client._json

    def params(self):
        return parse_qs(urlsplit(self.read.call_args.args[0]).query)

    def test_user_info_keeps_nested_photo_and_ignores_new_keys(self):
        self.read.return_value = {
            "user": {
                "id": "42",
                "login": "member",
                "extra_key": 1,
                "photo": {"url": "photo", "thumbnails": [{"url": "thumb"}]},
            }
        }
        user = self.client.user_info(42, localize=True).user
        self.assertIsInstance(user, DetailedUser)
        self.assertEqual(user.id, 42)
        self.assertEqual(user.photo.thumbnails[0].url, "thumb")
        self.assertIsNone(user.city)
        self.read.assert_called_once_with("https://www.vinted.pl/api/v2/users/42?localize=true")

    def test_search_users_paging_and_query_encoding(self):
        self.read.return_value = {"users": [{"id": 13}], "pagination": {"current_page": 2}}
        result = self.client.search_users("A+B & C", page=2)
        self.assertEqual(result.users[0].id, 13)
        self.assertEqual(result.pagination.current_page, 2)
        self.assertEqual(
            self.params(), {"page": ["2"], "per_page": ["36"], "search_text": ["A+B & C"]}
        )

    def test_public_items_retain_prices_and_paging(self):
        self.read.return_value = {
            "items": [
                {"id": 31, "price": "22.00"},
                {"id": 34, "price": {"amount": "5.60", "currency_code": "EUR"}},
            ]
        }
        result = self.client.user_items(42, page=3, order="price_low_to_high")
        self.assertEqual(
            urlsplit(self.client._json.call_args.args[0]).path, "/api/v2/wardrobe/42/items"
        )
        self.assertIsInstance(result.items[0], DetailedItem)
        self.assertEqual(result.items[0].price, "22.00")
        self.assertEqual(result.items[1].price.currency_code, "EUR")
        self.assertEqual(self.params()["page"], ["3"])
        self.assertEqual(self.params()["order"], ["price_low_to_high"])

    def test_detailed_wardrobe_retains_availability_and_unknown_values(self):
        self.read.return_value = {
            "items": [
                {"id": 31, "is_sold": True, "is_visible": False},
                {"id": 32, "is_sold": False, "is_visible": True},
                {"id": 33},
            ]
        }
        items = self.client.user_items(42).items
        self.assertEqual(
            [(item.is_sold, item.is_visible) for item in items],
            [(True, False), (False, True), (None, None)],
        )

    def test_reviews_empty_summary_and_suggestions(self):
        self.read.return_value = {"user_feedbacks": [{"id": 89, "rating": 5, "user": {"id": 42}}]}
        result = self.client.user_feedbacks(25, by="system")
        self.assertEqual(result.user_feedbacks[0].user.id, 42)
        self.assertEqual(self.params()["by"], ["system"])
        self.read.return_value = {"code": 0}
        self.assertIsNone(self.client.user_feedbacks_summary(42).user_feedback_summary)
        self.read.return_value = {"user_feedback_summary": {"feedback_count": 40}}
        self.assertEqual(
            self.client.user_feedbacks_summary(42).user_feedback_summary.feedback_count, 40
        )
        self.read.return_value = {"search_suggestions": [{"title": "Hiking boots"}]}
        self.assertEqual(
            self.client.search_suggestions("hik").search_suggestions[0].title, "Hiking boots"
        )

    def test_catalog_categories_and_filter_options(self):
        self.read.return_value = {
            "dtos": {
                "catalogs": [{"id": 3, "title": "Shoes", "catalogs": [{"id": 5, "title": "Boots"}]}]
            }
        }
        self.assertEqual(self.client.catalogs_list()[0].catalogs[0].title, "Boots")
        self.read.return_value = {
            "filters": [
                {
                    "code": "color",
                    "options": [{"id": 11, "title": "Green", "options": [{"id": 18}]}],
                }
            ]
        }
        result = self.client.catalog_filters(query="linen", brand_ids=[2, 3])
        self.assertEqual(result.filters[0].options[0].options[0].id, 18)
        self.assertEqual(self.params()["brand_ids"], ["2,3"])
        self.assertNotIn("catalog_ids", self.params())

    def test_invalid_identity_and_malformed_collections_fail(self):
        for data in (
            {},
            {"user": {}},
            {"user": {"id": 8}},
            {"user": {"id": True}},
            {"error": True},
        ):
            self.read.return_value = data
            with self.subTest(data=data), self.assertRaises(InvalidResponseError):
                self.client.user_info(1)
        for data in ({}, {"users": None}, {"users": [{"id": []}]}, {"users": [], "code": 100}):
            self.read.return_value = data
            with self.subTest(data=data), self.assertRaises(InvalidResponseError):
                self.client.search_users("a")
        self.read.return_value = {"users": []}
        self.assertEqual(self.client.search_users("a").users, [])

    def test_string_seller_id_is_accepted(self):
        self.read.return_value = {"user": {"id": 9}}
        self.assertEqual(self.client.user_info("9").user.id, 9)
        self.read.return_value = {"items": []}
        self.assertEqual(self.client.user_items("9").items, [])

    def test_invalid_input_never_reaches_transport(self):
        for argument in ("../users", -4, True, 0, None):
            with self.subTest(argument=argument), self.assertRaises(ValueError):
                self.client.user_info(argument)
        with self.assertRaises(ValueError):
            self.client.user_items(2, page=0)
        with self.assertRaises(ValueError):
            self.client.user_feedbacks(2, by="other")
        self.read.assert_not_called()

    def test_json_access_error_is_propagated_without_using_html(self):
        self.read.side_effect = HTTPError("Unavailable", status=403)
        with self.assertRaises(HTTPError):
            self.client.user_items(42)
        self.read.assert_called_once()
        self.client._get.assert_not_called()


CARD = """
<div data-testid="grid-item"><div data-testid="product-item-id-51">
<a data-testid="product-item-id-51--overlay-link" href="/items/51-boots"></a>
<img data-testid="product-item-id-51--image--img" src="https://images1.vinted.net/1.webp"
     alt="Boots, red, marka: Example, stan: Dobry, 55 zł">
<div data-testid="product-item-id-51--summary">
  <span data-testid="product-item-id-51--price-text">55,00&nbsp;zł</span>
  <span data-testid="total-combined-price">60,10 zł</span>
  <p data-testid="product-item-id-51--description-subtitle">Dobry</p>
</div></div></div>
"""


class WardrobeTests(unittest.TestCase):
    def test_visible_member_grid_excludes_recommendations_and_duplicates(self):
        html = f"<main>{CARD}{CARD}</main><aside>{CARD.replace('51', '41')}</aside>"
        (item,) = parse_member_items(html, "42").items
        self.assertEqual((item.title, item.user.id), ("Boots, red", 42))
        self.assertEqual(item.url, "https://www.vinted.pl/items/51-boots")
        self.assertEqual(item.item_box.second_line, "Dobry")
        self.assertEqual((item.price.amount, item.price.currency_code), ("55.00", "PLN"))
        self.assertEqual(item.total_item_price.amount, "60.10")
        self.assertEqual(item.photo.url, "https://images1.vinted.net/1.webp")

    def test_dynamic_wardrobe_cards_use_public_item_data(self):
        client = FixtureClient()
        row = {
            "id": 13,
            "user_id": 42,
            "title": "Boots",
            "path": "/items/13-boots",
            "price": {"amount": "18.95", "currency_code": "EUR"},
            "photos": [{"url": "https://images.vinted.net/1"}],
        }
        client._json.return_value = {
            "items": [
                row,
                row,
                dict(row, is_reserved=True, id=14),
                dict(row, is_closed=True, id=15),
            ]
        }
        (item,) = client.member_items("42").items
        self.assertEqual(
            (item.title, item.id, item.user.id, item.price.amount), ("Boots", 13, 42, "18.95")
        )
        self.assertEqual(item.photo.url, "https://images.vinted.net/1")
        self.assertEqual(urlsplit(client._json.call_args.args[0]).path, "/api/v2/wardrobe/42/items")
        client._get.assert_not_called()

    def test_wrong_owner_or_invalid_wardrobe_does_not_count_as_empty(self):
        client = FixtureClient()
        for row in (None, {"user_id": 5}, {"user": {"id": 43}, "user_id": 42}):
            client._json.return_value = {"items": [row]}
            for method in (client.member_items, client.user_items):
                with self.assertRaises(InvalidResponseError):
                    method(42)
        client._json.return_value = {"items": []}
        self.assertEqual(client.member_items(42).items, [])

    def test_reserved_sold_and_mismatched_cards_are_excluded(self):
        for invalid in (
            CARD.replace("--image--img", "--reserved"),
            CARD.replace("--image--img", "--sold"),
            CARD.replace("/items/51", "/items/77"),
            CARD.replace("/items/", "https://example.org/items/"),
        ):
            with self.subTest(invalid=invalid):
                self.assertEqual(parse_member_items(invalid, 42).items, [])

    def test_unsupported_page_and_wrong_profile_raise_errors(self):
        for content in ("<h1>Forbidden</h1>", '<link rel="canonical" href="/member/99">' + CARD):
            with self.subTest(content=content), self.assertRaises(InvalidResponseError):
                parse_member_items(content, 42)
