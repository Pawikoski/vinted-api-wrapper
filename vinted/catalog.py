"""Build search URLs and decode a single page of public catalog listings."""

import re
from typing import get_args
from urllib.parse import parse_qsl, urlencode, urlsplit

from .exceptions import InvalidResponseError, InvalidUrlException
from .models._decode import decode
from .models.base import Pagination
from .models.items import Item
from .models.other import SortOption
from .models.search import DominantBrand, SearchResponse, SearchTrackingParams
from .utils import parse_url_to_params, public_parts, validate_domain

_PROMOTED = ("catalog_promoted_items", "search_promoted_items")
_ID = r"[1-9][0-9]{0,30}"
_Filter = int | str | list[int] | list[str] | tuple[int | str, ...] | None


def catalog_endpoint(domain: str = "pl") -> str:
    return f"https://api.vinted.{validate_domain(domain)}/svc-catalogue/items"


def item_url(item: int | str, domain: str = "pl") -> tuple[str, str]:
    """Resolve an item ID, relative path or marketplace URL to an absolute URL and ID."""
    origin = f"https://www.vinted.{validate_domain(domain)}"
    if type(item) not in (str, int):
        raise InvalidUrlException("Expected an item ID or URL.")
    value = str(item)
    if re.fullmatch(_ID, value):
        return f"{origin}/items/{value}", value
    url = origin + value if value.startswith("/items/") else value
    path = public_parts(url, domain).path.rstrip("/")
    match = re.fullmatch(rf"/items/({_ID})(?:-[^/]+)?", path)
    if not match:
        raise InvalidUrlException("Expected a Vinted item URL.")
    return url, match[1]


def catalog_url(
    url: str | None = None,
    *,
    domain: str = "pl",
    query: str | None = None,
    page: int = 1,
    per_page: int = 96,
    order: SortOption = "newest_first",
    price_from: float | None = None,
    price_to: float | None = None,
    currency: str | None = None,
    catalog_ids: _Filter = None,
    size_ids: _Filter = None,
    brand_ids: _Filter = None,
    status_ids: _Filter = None,
    color_ids: _Filter = None,
    patterns_ids: _Filter = None,
    material_ids: _Filter = None,
    video_game_platform_ids: _Filter = None,
    country_ids: _Filter = None,
    **filters,
) -> str:
    """Build a catalog request from search arguments or a filtered catalog link.

    Link filters take precedence over the same arguments. Paging and sorting are
    controlled by the caller. A previously returned next_url is used verbatim.
    """
    endpoint = catalog_endpoint(domain)
    if isinstance(url, str) and url.partition("?")[0] == endpoint:
        if re.search(r"[\s\\#\x00-\x1f\x7f]", url):
            raise InvalidUrlException("Invalid catalog API URL.")
        return url
    if any(type(n) is not int or n < 1 for n in (page, per_page)):
        raise ValueError("page and per_page must be positive integers.")
    if order not in get_args(SortOption):
        raise ValueError("Unsupported catalog order.")

    params = {
        "page": page,
        "per_page": per_page,
        "search_text": query or "",
        "price_from": price_from,
        "price_to": price_to,
        "currency": currency,
    }
    attributes = {"catalog": "", "brand": "", "status": ""}
    values = {
        "catalog_ids": catalog_ids,
        "size_ids": size_ids,
        "brand_ids": brand_ids,
        "status_ids": status_ids,
        "color_ids": color_ids,
        "patterns_ids": patterns_ids,
        "material_ids": material_ids,
        "video_game_platform_ids": video_game_platform_ids,
        "country_ids": country_ids,
        **filters,
    }
    values = {k: v for k, v in values.items() if v is not None}
    if url is not None:
        values.update(parse_url_to_params(url, domain=domain))
    for key, value in values.items():
        if isinstance(value, (list, tuple)):
            value = ",".join(map(str, value))
        name = key.removesuffix("[]")
        if name != key or name.endswith("_ids") or name == "catalog":
            attributes[name.removesuffix("_ids")] = value
        else:
            params[key] = value
    params["order"] = order
    for name, value in attributes.items():
        params[f"attribute_ids[{name}]"] = value
    return (
        endpoint + "?" + urlencode([(k, v) for k, v in params.items() if v is not None], safe=",")
    )


def _next_url(url: str, pagination: Pagination | None) -> str | None:
    if pagination is None or pagination.current_page >= pagination.total_pages:
        return None
    parts = urlsplit(url)
    pairs = parse_qsl(parts.query, keep_blank_values=True)
    pairs = [(k, v) for k, v in pairs if k != "page" and (k != "time" or pagination.time is None)]
    pairs.append(("page", str(pagination.current_page + 1)))
    if pagination.time is not None:
        pairs.append(("time", str(pagination.time)))
    return parts._replace(query=urlencode(pairs), fragment="").geturl()


def _identity(row: dict, domain: str) -> tuple[str, str, str]:
    link, title = row.get("url"), row.get("title")
    if not isinstance(link, str) or not isinstance(title, str) or not title.strip():
        raise InvalidResponseError("Missing item link or title.", reason="identity")
    try:
        if link.isdecimal():
            raise InvalidUrlException()
        url, identifier = item_url(link, domain)
    except InvalidUrlException:
        raise InvalidResponseError("Invalid item URL.", reason="identity") from None
    if row.get("id") is not None and str(row["id"]) != identifier:
        raise InvalidResponseError("Item ID does not match the URL.", reason="identity")
    return identifier, url, title.strip()


def _listing(row: dict, identifier: str, url: str, title: str, promoted: bool) -> Item:
    data = dict(row, id=int(identifier), url=url, title=title)
    data["promoted"] = promoted or bool(row.get("promoted"))
    for name in ("price", "service_fee", "total_item_price"):
        if type(data.get(name)) in (str, int, float):
            data[name] = {"amount": str(data[name]), "currency_code": row.get("currency")}
    for name in ("photos", "icon_badges"):
        if data.get(name) is None:
            data[name] = []
    try:
        result = decode(Item, data)
    except InvalidResponseError as exc:
        raise InvalidResponseError("Invalid catalog item data.", reason="product") from exc
    if not row.get("photo") and result.photos:
        result.photo = result.photos[0]
    if result.user and result.user.id is not None and result.user.id < 1:
        result.user.id = None
    box = result.item_box
    if box:
        if result.brand_title is None and box.first_line:
            result.brand_title = box.first_line.strip()
        # The catalog formats the second line as "size · condition".
        size, separator, _ = (box.second_line or "").partition(" · ")
        if result.size_title is None and separator and size.strip():
            result.size_title = size.strip()
    return result


def parse_catalog(payload: dict, api_url: str, *, domain: str = "pl") -> SearchResponse:
    """Parse a verified catalog page, preserving the first position of duplicate IDs."""
    api_url = catalog_url(api_url, domain=domain)
    if (
        not isinstance(payload, dict)
        or not isinstance(payload.get("items"), list)
        or payload.get("error")
        or payload.get("code", 0) not in (0, "0")
    ):
        raise InvalidResponseError("Invalid catalog response.", reason="catalog")

    listings = {}
    promoted_ids = set()
    for row in payload["items"]:
        if not isinstance(row, dict):
            raise InvalidResponseError("Invalid catalog item.", reason="product")
        identifier, url, title = _identity(row, domain)
        promoted = row.get("content_source") in _PROMOTED
        # A paid placement can appear alongside the same item in ordinary results.
        if promoted:
            if identifier in listings:
                continue
            promoted_ids.add(identifier)
        else:
            promoted_ids.discard(identifier)
        listings[identifier] = _listing(row, identifier, url, title, promoted)

    try:
        pagination = (
            decode(Pagination, payload["pagination"])
            if payload.get("pagination") is not None
            else None
        )
        brand = (
            decode(DominantBrand, payload["dominant_brand"])
            if payload.get("dominant_brand")
            else None
        )
        tracking = payload.get("search_tracking_params")
        tracking = decode(SearchTrackingParams, tracking) if tracking is not None else None
    except InvalidResponseError as exc:
        raise InvalidResponseError("Invalid catalog metadata.", reason="catalog") from exc
    if pagination and (pagination.current_page < 1 or pagination.total_pages < 0):
        raise InvalidResponseError("Invalid catalog pagination.", reason="catalog")
    return SearchResponse(
        code=0,
        pagination=pagination,
        dominant_brand=brand,
        items=list(listings.values()),
        search_tracking_params=tracking,
        next_url=_next_url(api_url, pagination),
        promoted_ids=frozenset(promoted_ids),
    )
