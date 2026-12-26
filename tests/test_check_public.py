import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

from vinted import HTTPError, InvalidResponseError, ItemDetails, catalog_url, parse_catalog
from vinted.check_public import main


class PublicCheckTests(unittest.TestCase):
    def setUp(self):
        stub = patch("vinted.check_public.Vinted")
        self.addCleanup(stub.stop)
        self.constructor = stub.start()
        self.client = self.constructor.return_value.__enter__.return_value
        row = {
            "id": 42,
            "url": "/items/42-private",
            "title": "Private",
            "price": {"amount": "7", "currency_code": "EUR"},
        }
        self.client.search.return_value = parse_catalog(
            {"items": [row]}, catalog_url(domain="fr"), domain="fr"
        )
        self.client.item_details.return_value = ItemDetails("42", title="Private")

    def run_check(self, expected, message):
        output = io.StringIO()
        with redirect_stdout(output), redirect_stderr(output):
            self.assertEqual(main(["--domain", "fr", "--currency", "eur"]), expected)
        self.assertIn(message, output.getvalue())
        self.assertNotIn("private", output.getvalue().lower())

    def test_one_search_and_one_detail_even_when_optional_fields_are_absent(self):
        self.run_check(0, "domain=fr items=1")
        self.constructor.assert_called_once_with(domain="fr")
        self.client.item_details.assert_called_once_with("https://www.vinted.fr/items/42-private")

    def test_403_identifies_the_home_page_and_stops(self):
        self.client.search.side_effect = HTTPError("Private", status=403, operation="home")
        self.run_check(1, "HTTP 403 (home)")
        self.client.search.assert_called_once()
        self.client.item_details.assert_not_called()

    def test_invalid_page_and_market(self):
        self.client.search.return_value.items[0].price.currency_code = "PLN"
        self.run_check(1, "unexpected currency")
        self.client.search.return_value.items.clear()
        self.run_check(1, "no items")
        self.client.item_details.assert_not_called()

    def test_unavailable_details(self):
        for item, message in [
            (ItemDetails("43"), "ID mismatch"),
            (ItemDetails("42"), "no listing data"),
            (ItemDetails("42", currency_code="PLN"), "unexpected currency"),
        ]:
            with self.subTest(message=message):
                self.client.item_details.return_value = item
                self.run_check(1, message)
        self.client.item_details.side_effect = InvalidResponseError("Private")
        self.run_check(1, "InvalidResponseError")
