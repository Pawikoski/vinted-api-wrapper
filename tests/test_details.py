"""Offline tests for synthetic item, gallery and public profile responses."""

import json
import unittest

from vinted.details import (
    ItemState,
    component_url,
    decode_component,
    item_plugins,
    parse_details,
    parse_state,
    plugin_seller,
    profile_location,
)
from vinted.exceptions import InvalidResponseError


def plugin(kind, item_id=42, **fields):
    return {"type": kind, "data": {"item_id": item_id, **fields}}


class ComponentTests(unittest.TestCase):
    def test_request_url_retains_later_page_anchor_and_repeated_parameters(self):
        url = "https://www.vinted.pl/items/42"
        self.assertEqual(component_url(url), url + "?_rsc")
        self.assertEqual(component_url(url + "?_rsc=old&time=4#top"), url + "?_rsc")
        self.assertEqual(
            component_url(url + "?page=2&time=4&a=1&a=2&_rsc"),
            url + "?page=2&time=4&a=1&a=2&_rsc",
        )

    def test_html_script_chunks_reassemble_the_original_component(self):
        body = "a4:" + json.dumps(
            {"plugins": [plugin("description", description="A&B — 50%")]}, ensure_ascii=False
        )
        html = "<script>self.__next_f.push([invalid])</script>"
        for packet in [[0], [1, body[:10]], [2, "ignore"], [1, body[10:]]]:
            html += f'<script nonce="xyz">self.__next_f.push({json.dumps(packet)});</script>'
        self.assertEqual(decode_component(html.encode(), "Text/HTML; charset=UTF-8"), body)
        self.assertEqual(decode_component(body.encode(), "text/x-component"), body)
        self.assertEqual(parse_details(body, "42").description, "A&B — 50%")

    def test_profile_location_only_uses_the_labelled_field(self):
        html = '<div>Other</div><div data-testid="profile-location-info--content">'
        html += "<span>Łódź</span> &amp; area </div>"
        self.assertEqual(profile_location(html.encode()), "Łódź & area")
        self.assertEqual(profile_location(b"<div>Other</div>"), "")


class ItemTests(unittest.TestCase):
    def test_details_check_item_identity_and_keep_localized_attributes(self):
        rows = [
            plugin("description", 43, description="Another item"),
            plugin("user_info_header", 43, seller_id=999),
            plugin("description", "42", description="With original box"),
            plugin(
                "user_info_header",
                seller_id=321,
                user_info=[{"key": "location", "text": "Bristol"}],
            ),
            plugin(
                "attributes",
                attributes=[
                    {"code": "brand", "data": {"title": " Brand ", "value": " A   B "}},
                    {"code": "color", "data": {"title": "Kolor", "value": "Biały"}},
                    {"code": "size", "data": {"title": "Size", "value": "$undefined"}},
                    {"code": "upload_date", "data": {"title": "Listed", "value": "Today"}},
                    {"data": None},
                ],
            ),
            plugin(
                "make_offer",
                title="Game",
                price={"amount": "7.20", "currency_code": "GBP"},
                total_item_price={"amount": "8.42", "currency_code": "GBP"},
            ),
        ]
        component = "21:" + json.dumps({"plugins": rows})
        plugins = item_plugins(component)
        self.assertEqual(plugin_seller(plugins, "42"), "321")
        item = parse_details(component, "42", plugins)
        self.assertEqual((item.id, item.seller_id, item.location), ("42", "321", "Bristol"))
        self.assertEqual((item.title, item.price, item.currency_code), ("Game", "7.20", "GBP"))
        self.assertEqual(item.description, "With original box")
        self.assertEqual(item.attributes, {"Brand": "A B", "Kolor": "Biały"})

    def test_photos_prefer_original_then_largest_thumbnail_and_deduplicate(self):
        first, second = "https://images.vinted.net/1", "https://images.vinted.net/2"
        rows = [
            plugin("make_offer", 43, photos=[{"url": first + "/other"}]),
            plugin(
                "make_offer",
                photos=[
                    {"id": 1, "url": first, "thumbnails": [{"url": first + "/small"}]},
                    {"id": 1, "url": first + "/alternate"},
                    {
                        "id": 2,
                        "thumbnails": [
                            {"width": 80, "height": 80, "url": second + "/small"},
                            {"width": 300, "height": 100, "url": second},
                        ],
                    },
                    {"id": 3, "url": second},
                    {"url": "http://example.org/a"},
                    None,
                ],
            ),
        ]
        item = parse_details(json.dumps({"plugins": rows}), "42")
        self.assertEqual(item.photos, [first, second])

    def test_alternate_gallery_excludes_other_items_and_seller_images(self):
        url = "https://images.vinted.net/1"
        component = json.dumps(
            {
                "plugins": [
                    plugin(
                        "user_info_header", seller_id="unknown", photos=[{"url": url + "/avatar"}]
                    )
                ],
                "other": {"item_id": "43", "photos": [{"url": url + "/other"}]},
                "gallery": {"photos": [{"url": url}], "item_id": "42"},
            }
        )
        item = parse_details(component, "42")
        self.assertEqual(item.photos, [url])
        self.assertEqual(item.seller_id, "")

    def test_partial_gallery_after_description_excludes_avatar(self):
        component = (
            'x:{"plugins":[{"type":"description","data":{"item_id":"42","description":"Example"}},'
        )
        component += '{"type":"user_info_header","data":{"item_id":"42","photos":[{"url":"https://images.vinted.net/avatar"}]}}],'
        component += '"gallery":{"item_id":"42","photos":[{"url":"https://images.vinted.net/1"}]}'
        self.assertEqual(parse_details(component, 42).photos, ["https://images.vinted.net/1"])
        self.assertTrue(parse_state('1:{"item_id":"42","is_closed":false}', 42).active)

    def test_gallery_in_fragment(self):
        component = 'x:{"plugins":[],"gallery":{"item_id":"42","photos":[{"url":"https://images.vinted.net/1"}]}'
        self.assertEqual(parse_details(component, "42").photos, ["https://images.vinted.net/1"])

    def test_missing_plugins_and_mismatched_details_are_distinct_errors(self):
        for component in ("", 'f1:{"plugins":null}', '{"plugins":[42'):
            with self.assertRaises(InvalidResponseError) as error:
                item_plugins(component)
            self.assertEqual(error.exception.reason, "missing_plugins")
        with self.assertRaises(InvalidResponseError) as error:
            parse_details(json.dumps({"plugins": [plugin("description", 43)]}), "42")
        self.assertEqual(error.exception.reason, "missing_details")


class ItemStateTests(unittest.TestCase):
    def test_delivery_terms_are_independent_of_item_availability(self):
        for services, expected in [
            ({"isPickUpOnly": True}, False),
            ({"shipping": {"type": "shipping"}}, True),
            ({"isPickUpOnly": False, "shipping": None}, False),
            ({"isPickUpOnly": False}, None),
            ({"shipping": None}, None),
            ({"shipping": {"type": "unknown"}}, None),
            (None, None),
        ]:
            with self.subTest(services=services):
                component = 'b5:["$",{"item_id":"43","is_closed":true}]\n'
                component += 'a2:["$",{"data":{"item_id":42,"is_closed":false}}]\n'
                component += "97:" + json.dumps(["$", {"pricingServices": {"services": services}}])
                self.assertEqual(parse_state(component, "42"), ItemState(True, expected))
                self.assertEqual(parse_state(component, "43"), ItemState(False))

    def test_availability_requires_matching_id_and_boolean_flag(self):
        for value in ("false", 0, None):
            component = 'a:{"item_id":"43","is_closed":false}\n'
            component += "e1:" + json.dumps({"item_id": "42", "is_closed": value})
            with self.assertRaises(InvalidResponseError) as error:
                parse_state(component, "42")
            self.assertEqual(error.exception.reason, "missing_state")
