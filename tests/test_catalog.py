import unittest
from urllib.parse import parse_qs, urlsplit

from vinted.catalog import catalog_endpoint, catalog_url, item_url, parse_catalog
from vinted.exceptions import InvalidResponseError, InvalidUrlException
from vinted.utils import parse_url_to_params


class CatalogURLTests(unittest.TestCase):
    def test_existing_attribute_name_is_not_overwritten(self):
        link = "https://www.vinted.pl/catalog?attribute_ids%5Bbrand%5D=13"
        self.assertEqual(
            parse_qs(urlsplit(catalog_url(link)).query)["attribute_ids[brand]"], ["13"]
        )

    def test_public_filters_category_and_order(self):
        link = (
            "https://www.vinted.pl/catalog/15-clothes?brand_ids[]=44&price_from=0"
            "&price_to=80&currency=PLN&material_ids[]=9&size_ids[]=43&size_ids[]=42"
            "&time=11&page=2&per_page=24&order=relevance&search_id=42"
            "&_rsc&catalog_from=recent&global_search_session_id=5&fbclid=1&gclid=2&utm_source=web"
        )
        self.assertEqual(
            catalog_url(link),
            "https://api.vinted.pl/svc-catalogue/items?page=1&per_page=96&search_text=&price_from=0"
            "&price_to=80&currency=PLN&order=newest_first&attribute_ids%5Bcatalog%5D=15"
            "&attribute_ids%5Bbrand%5D=44&attribute_ids%5Bstatus%5D=&attribute_ids%5Bmaterial%5D=9"
            "&attribute_ids%5Bsize%5D=43,42",
        )

    def test_decode_once_and_preserve_repeated_filters(self):
        link = (
            "https://vinted.co.uk/catalog/33-shoes?search_text=A%2BB+%26+caf%C3%A9"
            "&catalog[]=5&catalog%5B%5D=6&status[]=1&status[]=2&custom_ids=7&custom_ids=8"
        )
        self.assertEqual(
            parse_url_to_params(link),
            {
                "search_text": "A+B & café",
                "catalog_ids": "5,6",
                "status_ids": "1,2",
                "custom_ids": "7,8",
            },
        )
        url = catalog_url(link, domain="co.uk", query="replaced", order="price_low_to_high", page=2)
        self.assertTrue(url.startswith("https://api.vinted.co.uk/svc-catalogue/items?page=2&"))
        self.assertIn("search_text=A%2BB+%26+caf%C3%A9&order=price_low_to_high", url)
        self.assertIn("attribute_ids%5Bcatalog%5D=5,6", url)

    def test_legacy_filter_names_and_extra_attributes(self):
        url = catalog_url(
            query="book",
            per_page=20,
            price_from=0,
            price_to=19.95,
            currency="EUR",
            catalog_ids=5,
            size_ids=[4, 5],
            brand_ids=[32],
            status_ids=2,
            color_ids=3,
            patterns_ids=[9, 8],
            material_ids=7,
            video_game_platform_ids=[1, 2],
            country_ids=["FR", "DE"],
            season_ids=[3, 4],
            include_bundles="yes",
        )
        params = parse_qs(urlsplit(url).query)
        self.assertEqual(
            params,
            {
                "search_text": ["book"],
                "page": ["1"],
                "per_page": ["20"],
                "price_from": ["0"],
                "price_to": ["19.95"],
                "currency": ["EUR"],
                "order": ["newest_first"],
                "attribute_ids[catalog]": ["5"],
                "attribute_ids[brand]": ["32"],
                "attribute_ids[status]": ["2"],
                "attribute_ids[size]": ["4,5"],
                "attribute_ids[color]": ["3"],
                "attribute_ids[patterns]": ["9,8"],
                "attribute_ids[material]": ["7"],
                "attribute_ids[video_game_platform]": ["1,2"],
                "attribute_ids[country]": ["FR,DE"],
                "attribute_ids[season]": ["3,4"],
                "include_bundles": ["yes"],
            },
        )

    def test_reject_invalid_urls_and_parameters(self):
        for url in (
            "http://www.vinted.pl/catalog",
            "https://vinted.pl.example.org/catalog",
            "https://a@www.vinted.pl/catalog",
            "https://vinted.pl:8000/catalog",
            "https://www.vinted.fr/catalog",
            "https://www.vinted.pl/items/8",
            "https://api.vinted.pl/svc-catalogue/items/1",
            "https://[bad/catalog",
            "https://api.vinted.pl/svc-catalogue/items?search_text=\n",
        ):
            with self.subTest(url=url), self.assertRaises(InvalidUrlException):
                catalog_url(url)
        for kwargs in (
            {"domain": "pl.example.org"},
            {"page": True},
            {"per_page": -5},
            {"order": "wrong"},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                catalog_url(**kwargs)

    def test_item_identity(self):
        self.assertEqual(item_url(17, "fr"), ("https://www.vinted.fr/items/17", "17"))
        self.assertEqual(item_url("17"), ("https://www.vinted.pl/items/17", "17"))
        self.assertEqual(
            item_url("/items/17-hat?ref=grid"),
            ("https://www.vinted.pl/items/17-hat?ref=grid", "17"),
        )
        for item in (True, -3, 0, "0", "7.0", "١", "/items/4/page", "https://vinted.fr/items/9"):
            with self.subTest(item=item), self.assertRaises(InvalidUrlException):
                item_url(item)


class CatalogParsingTests(unittest.TestCase):
    def test_details_and_fees_are_preserved(self):
        product = {
            "id": "17",
            "title": "  Blue hat  ",
            "url": "/items/17-hat",
            "price": {"amount": "7.50", "currency_code": "EUR"},
            "service_fee": {"amount": 1.5, "currency_code": "EUR"},
            "total_item_price": {"amount": "9.00", "currency_code": "EUR"},
            "user": {"id": "3", "login": "shop", "photo": {"url": "avatar.jpg"}},
            "photos": [{"url": "photo.jpg", "thumbnails": [{"url": "small.jpg"}]}],
            "item_box": {"second_line": "Very good"},
            "search_tracking_params": {"score": 1.2},
            "new_field": "ignored",
        }
        page = parse_catalog(
            {
                "items": [product],
                "dominant_brand": {"id": 8, "title": "Example"},
                "search_tracking_params": {"search_session_id": "sample"},
            },
            catalog_endpoint("fr"),
            domain="fr",
        )
        self.assertEqual(page.code, 0)
        self.assertEqual(page.dominant_brand.title, "Example")
        self.assertEqual(page.search_tracking_params.search_session_id, "sample")
        (item,) = page.items
        self.assertEqual(
            (item.id, item.title, item.url), (17, "Blue hat", "https://www.vinted.fr/items/17-hat")
        )
        self.assertEqual((item.price.amount, item.price.currency_code), ("7.50", "EUR"))
        self.assertEqual((item.service_fee.amount, item.total_item_price.amount), ("1.5", "9.00"))
        self.assertEqual((item.user.id, item.user.photo.url), (3, "avatar.jpg"))
        self.assertEqual((item.photo.url, item.photo.thumbnails[0].url), ("photo.jpg", "small.jpg"))
        self.assertEqual(item.item_box.second_line, "Very good")
        self.assertEqual(item.search_tracking_params.score, 1.2)
        self.assertNotIn("photo", product)

    def test_brand_and_size_are_read_from_the_item_box(self):
        def parse(*rows):
            payload = {"items": [dict(id=i, title="Hat", url=f"/items/{i}", **row) for i, row in enumerate(rows, 1)]}
            return parse_catalog(payload, catalog_endpoint("fr"), domain="fr").items

        sized, condition_only, explicit, empty = parse(
            {"item_box": {"first_line": "Example", "second_line": "M · Very good"}},
            {"item_box": {"first_line": "Example", "second_line": "Very good"}},
            {"brand_title": "Kept", "size_title": "L", "item_box": {"first_line": "Other", "second_line": "S · Good"}},
            {"item_box": {"first_line": "", "second_line": ""}},
        )
        self.assertEqual((sized.brand_title, sized.size_title), ("Example", "M"))
        self.assertEqual((condition_only.brand_title, condition_only.size_title), ("Example", None))
        self.assertEqual((explicit.brand_title, explicit.size_title), ("Kept", "L"))
        self.assertEqual((empty.brand_title, empty.size_title), (None, None))

    def test_missing_fields_and_scalar_price(self):
        item, other = parse_catalog(
            {
                "items": [
                    {
                        "title": "Gloves",
                        "url": "/items/7",
                        "user": None,
                        "photos": None,
                        "price": None,
                    },
                    {"title": "Scarf", "url": "/items/9", "price": "8.00", "currency": "GBP"},
                ]
            },
            catalog_url(),
        ).items
        self.assertEqual((item.id, item.user, item.photo, item.price), (7, None, None, None))
        self.assertEqual((other.price.amount, other.price.currency_code), ("8.00", "GBP"))

    def test_ordinary_placement_wins_without_reordering(self):
        ad = {
            "id": 17,
            "title": "Hat",
            "url": "/items/17",
            "content_source": "catalog_promoted_items",
        }
        organic = dict(ad, title="Blue hat", content_source="catalog")
        second = dict(ad, url="/items/19", id="19", content_source="search_promoted_items")
        for rows in ([ad, second, organic], [organic, second, ad]):
            page = parse_catalog({"items": [*rows, second]}, catalog_url())
            self.assertEqual([(i.id, i.title) for i in page.items], [(17, "Blue hat"), (19, "Hat")])
            self.assertEqual(page.promoted_ids, frozenset({"19"}))
            self.assertTrue(page.items[1].promoted)

    def test_pagination_reuses_server_time_and_preserves_filters(self):
        url = catalog_endpoint() + "?page=1&brand=4,7&search_text=&time=9"

        def page(current, url, **fields):
            return parse_catalog(
                {
                    "items": [],
                    "pagination": {
                        "current_page": current,
                        "total_pages": 3,
                        **fields,
                    },
                },
                url,
            )

        first = page(1, url, time=10)
        self.assertEqual(first.pagination.time, 10)
        self.assertEqual(
            first.next_url, catalog_endpoint() + "?brand=4%2C7&search_text=&page=2&time=10"
        )
        self.assertEqual(catalog_url(first.next_url), first.next_url)
        next_url = page(2, first.next_url).next_url
        self.assertEqual(next_url, catalog_endpoint() + "?brand=4%2C7&search_text=&time=10&page=3")
        self.assertIsNone(page(3, next_url).next_url)

    def test_distinguish_empty_catalog_from_errors(self):
        self.assertEqual(parse_catalog({"items": []}, catalog_url()).items, [])
        for payload, reason in (
            (None, "catalog"),
            ({}, "catalog"),
            ({"items": [], "error": True}, "catalog"),
            ({"items": [], "pagination": {"current_page": "wrong"}}, "catalog"),
            ({"items": [None]}, "product"),
            ({"items": [{"title": "Bag", "url": "/items/5", "price": []}]}, "product"),
            ({"items": [{"id": 4, "title": "Bag", "url": "/items/5"}]}, "identity"),
            ({"items": [{"title": " ", "url": "/items/5"}]}, "identity"),
            ({"items": [{"title": "Bag", "url": "https://example.org/items/5"}]}, "identity"),
        ):
            with self.subTest(payload=payload), self.assertRaises(InvalidResponseError) as caught:
                parse_catalog(payload, catalog_url())
            self.assertEqual(caught.exception.reason, reason)
