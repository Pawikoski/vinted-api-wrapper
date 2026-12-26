"""Parse public item pages, including their HTML and React Flight representations."""

import json
import re
from dataclasses import dataclass, field
from html import unescape
from urllib.parse import parse_qsl, urlencode, urlsplit

from .exceptions import InvalidResponseError

COMPONENT_HEADERS = {"Accept": "text/x-component", "RSC": "1"}
_FLIGHT_SCRIPT = re.compile(
    r"<script\b[^>]*>\s*self\.__next_f\.push\((\[.*?\])\);?\s*</script>", re.S
)
_LOCATION = re.compile(
    r"""<div\b[^>]*\sdata-testid=["']profile-location-info--content["'][^>]*>(.*?)</div>""", re.S
)


@dataclass
class ItemDetails:
    """Public item fields. Missing fields are empty. Price excludes fees and shipping."""

    id: str
    description: str = ""
    attributes: dict[str, str] = field(default_factory=dict)
    photos: list[str] = field(default_factory=list)
    seller_id: str = ""
    location: str = ""
    title: str = ""
    price: str = ""
    currency_code: str = ""


@dataclass(frozen=True)
class ItemState:
    """Shipping is None when the page does not confirm whether shipping is available."""

    active: bool
    shipping: bool | None = None


def component_url(url: str) -> str:
    """Request a Flight response, preserving the pagination anchor on later pages."""
    parts = urlsplit(url)
    params = parse_qsl(parts.query, keep_blank_values=True)
    first = next((v for k, v in params if k == "page"), "1") == "1"
    params = [(k, v) for k, v in params if k != "_rsc" and not (k == "time" and first)]
    query = (urlencode(params) + "&" if params else "") + "_rsc"
    return parts._replace(query=query, fragment="").geturl()


def decode_component(content: bytes, content_type: str) -> str:
    """Recover the same Flight text from a component response or HTML script chunks."""
    body = content.decode("utf-8", errors="replace")
    if "text/html" not in content_type.lower():
        return body
    chunks = []
    for match in _FLIGHT_SCRIPT.finditer(body):
        try:
            packet = json.loads(match[1])
        except ValueError:
            continue
        if len(packet) == 2 and packet[0] == 1 and isinstance(packet[1], str):
            chunks.append(packet[1])
    return "".join(chunks)


def profile_location(content: bytes) -> str:
    """Read only the location explicitly labelled on the public profile."""
    match = _LOCATION.search(content.decode("utf-8", errors="replace"))
    return unescape(re.sub(r"<[^>]*>", "", match[1])).strip() if match else ""


def _records(component, *fields, skip_plugins=False):
    # Flight also includes non-JSON rows such as module references and raw text.
    for line in component.split("\n"):
        if not any(field in line for field in fields):
            continue
        try:
            row = json.loads(re.sub(r"^[0-9a-fA-F]+:", "", line))
        except (ValueError, RecursionError):
            continue
        stack = [row]
        while stack:
            obj = stack.pop()
            if isinstance(obj, dict):
                yield obj
                for key in reversed(obj):
                    if not (skip_plugins and key == "plugins"):
                        stack.append(obj[key])
            elif isinstance(obj, list):
                stack.extend(reversed(obj))


def item_plugins(component: str) -> list:
    """Extract item plugins without decoding unrelated parts of the page."""
    for match in re.finditer(r'"plugins"\s*:\s*(?=\[)', component):
        try:
            return json.JSONDecoder().raw_decode(component, match.end())[0]
        except (ValueError, RecursionError):
            continue
    raise InvalidResponseError("Missing or unreadable item plugins.", reason="missing_plugins")


def _matching_plugins(plugins, item_id):
    for plugin in plugins:
        if isinstance(plugin, dict):
            data = plugin.get("data")
            if isinstance(data, dict) and str(data.get("item_id")) == item_id:
                yield plugin.get("type"), data


def plugin_seller(plugins: list, item_id: str) -> str:
    """Return a positive public seller ID for the requested item, if given."""
    for kind, data in _matching_plugins(plugins, item_id):
        if kind == "user_info_header":
            seller = str(data.get("seller_id"))
            if re.fullmatch(r"[1-9][0-9]{0,30}", seller):
                return seller
    return ""


def _text(value):
    return value if isinstance(value, str) and value != "$undefined" else ""


def _dict_rows(rows):
    if isinstance(rows, list):
        yield from (row for row in rows if isinstance(row, dict))


def _area(photo):
    width, height = photo.get("width"), photo.get("height")
    return width * height if isinstance(width, int) and isinstance(height, int) else 0


def _photos(rows):
    # A single photo may also have several alternate resolutions.
    by_id = {}
    for row in _dict_rows(rows):
        url = _text(row.get("url"))
        if not url.startswith("https://"):
            choices = (
                t
                for t in _dict_rows(row.get("thumbnails"))
                if _text(t.get("url")).startswith("https://")
            )
            url = max(choices, key=_area, default={}).get("url")
        if url:
            by_id.setdefault(str(row.get("id") or url), url)
    return list(dict.fromkeys(by_id.values()))


def _attributes(rows):
    for row in _dict_rows(rows):
        data = row.get("data")
        if row.get("code") == "upload_date" or not isinstance(data, dict):
            continue
        name = _text(data.get("title")).strip()
        value = " ".join(_text(data.get("value")).split())
        if name and value:
            yield name, value


def _summary(item, data):
    item.title = _text(data.get("item_title") or data.get("title")) or item.title
    price = data.get("item_price", data.get("price"))
    currency = data.get("currency_code") or data.get("currency")
    if isinstance(price, dict):
        currency = price.get("currency_code") or currency
        price = price.get("amount")
    if _text(price) or type(price) in (float, int):
        item.price = str(price)
        item.currency_code = _text(currency)


def parse_details(component: str, item_id: int | str, plugins: list | None = None) -> ItemDetails:
    """Read fields belonging to one item, excluding recommendations and profile photos."""
    item_id = str(item_id)
    if plugins is None:
        plugins = item_plugins(component)
    item = ItemDetails(id=item_id, seller_id=plugin_seller(plugins, item_id))
    matched = False
    for kind, data in _matching_plugins(plugins, item_id):
        if kind == "description":
            item.description = _text(data.get("description"))
        elif kind == "attributes":
            item.attributes.update(_attributes(data.get("attributes")))
        elif kind == "user_info_header":
            for entry in _dict_rows(data.get("user_info")):
                if entry.get("key") == "location":
                    item.location = _text(entry.get("text"))
        elif kind in ("make_offer", "summary", "item_summary", "pricing"):
            _summary(item, data)
            if kind == "make_offer":
                item.photos = _photos(data.get("photos"))
        else:
            continue
        matched = True
    if not item.photos:
        # A closed item may only expose its gallery outside the offer plugin.
        for record in _records(component, '"photos"', skip_plugins=True):
            if str(record.get("item_id")) == item_id:
                item.photos = _photos(record.get("photos"))
                if item.photos:
                    break
    if not item.photos and '"photos"' in component:
        # Some Flight chunks contain a gallery inside a non-JSON row.
        # Exclude plugin data, which may contain the seller's avatar.
        marker = '"item_id":' + json.dumps(item_id) + ',"photos":'
        decoder = json.JSONDecoder()
        cursor = 0
        for match in re.finditer(r'"plugins"\s*:\s*(?=\[)', component):
            try:
                _, cursor = decoder.raw_decode(component, match.end())
                break
            except (ValueError, RecursionError):
                continue
        start = component.find(marker + "[", cursor)
        if start >= 0:
            try:
                rows, _ = decoder.raw_decode(component, start + len(marker))
                item.photos = _photos(rows)
            except (ValueError, RecursionError):
                pass
    if not matched and not item.photos:
        raise InvalidResponseError("No details for the requested item.", reason="missing_details")
    return item


def _shipping(pricing) -> bool | None:
    services = pricing.get("services") if isinstance(pricing, dict) else None
    if isinstance(services, dict):
        if services.get("isPickUpOnly") is True:
            return False
        shipping = services.get("shipping")
        if isinstance(shipping, dict) and shipping.get("type") == "shipping":
            return True
        if services.get("isPickUpOnly") is False and "shipping" in services and shipping is None:
            return False
    return None


def parse_state(component: str, item_id: int | str) -> ItemState:
    """Require an explicit boolean availability flag for the requested item."""
    item_id = str(item_id)
    active = None
    shipping = None
    for data in _records(component, '"is_closed"', '"pricingServices"'):
        if "item_id" in data and str(data["item_id"]) != item_id:
            continue
        if "item_id" in data and type(data.get("is_closed")) is bool:
            active = not data["is_closed"]
            if not active:
                return ItemState(False)
        # Delivery terms can be a separate page-level record.
        if "pricingServices" in data:
            shipping = _shipping(data["pricingServices"])
    if active is None:
        raise InvalidResponseError("Could not confirm item availability.", reason="missing_state")
    return ItemState(active, shipping)
