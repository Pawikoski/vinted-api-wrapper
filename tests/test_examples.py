"""Run the published examples against a tiny synthetic marketplace."""

import io
import json
import re
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

from requests import Response


def public_page(url, **kwargs):
    path = urlsplit(url).path
    response = Response()
    response.status_code = 200
    if path == "/":
        response._content = b"<html></html>"
    elif path == "/svc-catalogue/items":
        response._content = json.dumps(
            {
                "items": [
                    {
                        "id": 42,
                        "title": "Sample boots",
                        "url": "/items/42-boots",
                        "price": {"amount": "40.00", "currency_code": "PLN"},
                    }
                ]
            }
        ).encode()
    elif path == "/items/42-boots":
        response._content = json.dumps(
            {
                "item_id": "42",
                "is_closed": False,
                "plugins": [
                    {"type": "description", "data": {"item_id": "42", "description": "Blue"}}
                ],
            }
        ).encode()
    else:
        raise AssertionError("Unexpected example request")
    return response


class ReadmeTests(unittest.TestCase):
    def test_examples(self):
        text = (Path(__file__).resolve().parents[1] / "README.md").read_text(encoding="utf-8")
        snippets = re.findall(r"```python\n(.*?)```", text, re.S)
        self.assertGreaterEqual(len(snippets), 6)
        for index, code in enumerate(snippets):
            with (
                self.subTest(index=index),
                patch("requests.Session.get", side_effect=public_page) as get,
                redirect_stdout(io.StringIO()),
            ):
                exec(compile(code, "README.md", "exec"), {})
                if "parse_catalog(" in code:
                    get.assert_not_called()
