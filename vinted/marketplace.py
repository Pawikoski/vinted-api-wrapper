"""Public member pages and the secondary marketplace endpoints."""

import re
from time import time
from typing import Literal, get_args
from urllib.parse import urlencode, urljoin, urlsplit

from bs4 import BeautifulSoup

from .catalog import catalog_endpoint, item_url, parse_catalog
from .endpoints import Endpoints
from .exceptions import InvalidResponseError
from .models._decode import decode
from .models.filters import Catalog, FiltersResponse
from .models.items import UserItemsResponse
from .models.other import SortOption
from .models.search import SearchResponse, SearchSuggestionsResponse, UserSearchResponse
from .models.users import (
    UserFeedbacksResponse,
    UserFeedbacksSummaryResponse,
    UserResponse,
)

Ids = int | list[int]
_UNAVAILABLE = (
    '[data-testid$="--reserved"], [data-testid$="--sold"], [data-testid="item-reserved"], '
    '[data-testid="item-sold"], [data-testid="item-unavailable"]'
)
_LABEL_SUFFIX = re.compile(
    r",\s*(?:(?:marka|model|stan|rozmiar|kolor|materiał|platforma|brand|condition|size|colour|"
    r"marque|état|taille|marke|zustand|größe):|[\d\s.,]+(?:zł|PLN|€|EUR)|[£$]\d)",
    re.I,
)
_CURRENCY = {
    "zł": "PLN",
    "€": "EUR",
    "£": "GBP",
    "$": "USD",
    "kč": "CZK",
    "ft": "HUF",
    "lei": "RON",
}


def _positive(value: int, name: str) -> int:
    if type(value) is not int or value < 1:
        raise ValueError(f"{name} must be a positive integer.")
    return value


def _member_id(value: int | str) -> int:
    if isinstance(value, str) and re.fullmatch(r"[1-9][0-9]{0,30}", value):
        return int(value)
    return _positive(value, "user_id")


def _page(page, per_page):
    return {"page": _positive(page, "page"), "per_page": _positive(per_page, "per_page")}


def _money(node, domain):
    if node is None:
        return None
    text = "".join(node.get_text().split())
    match = re.fullmatch(
        r"([£$€]|[a-z]{3})?(\d{1,12}(?:[.,]\d{1,2})?)([a-z]{3}|zł|€|£|\$|kč|ft|kr)?",
        text,
        re.I,
    )
    if not match or bool(match[1]) == bool(match[3]):
        return None
    unit = (match[1] or match[3]).lower()
    currency = _CURRENCY.get(unit, unit.upper())
    if unit == "kr":
        currency = {"se": "SEK", "dk": "DKK"}.get(domain)
    if currency:
        return {"amount": match[2].replace(",", "."), "currency_code": currency}
    return None


def _card(grid, base_url, domain):
    link = grid.select_one('a[data-testid$="--overlay-link"][href]')
    if not link:
        return None
    try:
        url, identifier = item_url(urljoin(base_url, link["href"]), domain=domain)
    except ValueError:
        return None
    key = f"product-item-id-{identifier}"
    box = grid.find(attrs={"data-testid": key})
    if not box or link["data-testid"] != key + "--overlay-link" or box not in link.parents:
        return None
    if box.select_one(_UNAVAILABLE):
        return None
    image = box.find(attrs={"data-testid": key + "--image--img"})
    label = link.get("title") or (image and image.get("alt"))
    if not label and link.has_attr("aria-labelledby"):
        hidden = link.find(id=link["aria-labelledby"], hidden=True)
        label = hidden and hidden.get_text(strip=True)
    price = _money(box.find(attrs={"data-testid": key + "--price-text"}), domain)
    if not label or not price:
        return None
    title = _LABEL_SUFFIX.split(label.replace("\xa0", " "), maxsplit=1)[0].strip()
    if not title:
        return None
    row = {"id": int(identifier), "url": url, "title": title, "price": price}
    subtitle = box.find(attrs={"data-testid": key + "--description-subtitle"})
    if subtitle:
        row["item_box"] = {"second_line": subtitle.get_text(strip=True)}
    if image and re.match(r"https://images[0-9]*\.vinted\.net/", image.get("src", "")):
        row["photo"] = {"url": image["src"]}
    total = _money(box.find(attrs={"data-testid": "total-combined-price"}), domain)
    if total and total["currency_code"] == price["currency_code"]:
        row["total_item_price"] = total
    return row


def parse_member_items(
    content: bytes | str, user_id: int | str, *, domain: str = "pl"
) -> SearchResponse:
    """Parse the first visible wardrobe grid, excluding sold and reserved items."""
    user_id = _member_id(user_id)
    endpoint = catalog_endpoint(domain)
    origin = f"https://www.vinted.{domain}"
    if isinstance(content, bytes):
        content = content.decode("utf-8", errors="replace")
    doc = BeautifulSoup(content, "html.parser")
    canonical = doc.select_one('link[rel="canonical"][href]')
    if canonical:
        path = urlsplit(urljoin(origin, canonical["href"]))
        if path.netloc != urlsplit(origin).netloc or not re.fullmatch(
            rf"/member/{user_id}(?:-[^/]+)?/?", path.path
        ):
            raise InvalidResponseError("The page belongs to a different member.", reason="member")
    first = doc.select_one('[data-testid="grid-item"]:has([data-testid$="--summary"])')
    if not first and not doc.select_one(
        '[data-testid="wardrobe-empty"], [data-testid="closet-empty"]'
    ):
        raise InvalidResponseError("Unrecognized member wardrobe.", reason="member")
    rows = []
    if first:
        for grid in first.parent.find_all(attrs={"data-testid": "grid-item"}, recursive=False):
            row = _card(grid, origin, domain)
            if row:
                rows.append({**row, "user": {"id": user_id}})
    return parse_catalog({"items": rows}, endpoint, domain=domain)


class Marketplace:
    """Read-only operations shared by the marketplace client."""

    def _marketplace(self, endpoint, *, member=None, **params):
        path = endpoint.value
        if "{}" in path:
            path = path.format(_member_id(member))
        query = urlencode({key: value for key, value in params.items() if value is not None})
        payload = self._json(self.api_url + path + ("?" + query if query else ""))
        if (
            not isinstance(payload, dict)
            or payload.get("error")
            or payload.get("code", 0) not in (0, "0")
        ):
            raise InvalidResponseError(
                "The marketplace rejected this request.", reason="marketplace"
            )
        return {**payload, "code": 0}

    def _collection(self, endpoint, model, key, **params):
        payload = self._marketplace(endpoint, **params)
        if not isinstance(payload.get(key), list):
            raise InvalidResponseError(f"Expected a list in {key}.", reason="marketplace")
        return decode(model, payload)

    def search_users(self, query: str, page: int = 1, per_page: int = 36) -> UserSearchResponse:
        return self._collection(
            Endpoints.USERS, UserSearchResponse, "users", search_text=query, **_page(page, per_page)
        )

    def user_info(self, user_id: int | str, localize: bool = False) -> UserResponse:
        payload = self._marketplace(Endpoints.USER, member=user_id, localize=str(localize).lower())
        result = decode(UserResponse, payload)
        if result.user.id != _member_id(user_id):
            raise InvalidResponseError("The response belongs to a different user.", reason="member")
        return result

    def _wardrobe(self, user_id, page, per_page, order):
        if order not in get_args(SortOption):
            raise ValueError("Invalid sort order.")
        payload = self._marketplace(
            Endpoints.USER_ITEMS,
            member=user_id,
            order=order,
            **_page(page, per_page),
        )
        if not isinstance(payload.get("items"), list):
            raise InvalidResponseError("Missing wardrobe items.", reason="member")
        for row in payload["items"]:
            if not isinstance(row, dict):
                raise InvalidResponseError("Malformed wardrobe item.", reason="member")
            user = row.get("user")
            owners = (row.get("user_id"), user.get("id") if isinstance(user, dict) else None)
            if any(owner is not None and str(owner) != str(user_id) for owner in owners):
                raise InvalidResponseError("Unexpected wardrobe owner.", reason="member")
        return payload

    def member_items(self, user_id: int | str) -> SearchResponse:
        """Read the first wardrobe page as catalog cards, omitting unavailable items."""
        # Public profiles can render their grid only after the HTML has loaded.
        member = _member_id(user_id)
        payload = self._wardrobe(member, 1, 96, "newest_first")
        rows = []
        for row in payload["items"]:
            if row.get("is_visible") is False or any(
                row.get(flag)
                for flag in ("is_reserved", "is_hidden", "is_closed", "is_draft", "is_sold")
            ):
                continue
            user = row.get("user")
            rows.append(
                {
                    **row,
                    "url": row.get("url") or row.get("path"),
                    "user": {**(user if isinstance(user, dict) else {}), "id": member},
                }
            )
        return parse_catalog({"items": rows}, catalog_endpoint(self.domain), domain=self.domain)

    def user_items(
        self,
        user_id: int | str,
        page: int = 1,
        per_page: int = 96,
        order: SortOption = "newest_first",
    ) -> UserItemsResponse:
        """Read one page of detailed wardrobe items, including availability flags."""
        return decode(UserItemsResponse, self._wardrobe(_member_id(user_id), page, per_page, order))

    def user_feedbacks(
        self,
        user_id: int | str,
        page: int = 1,
        per_page: int = 20,
        by: Literal["all", "user", "system"] = "all",
    ) -> UserFeedbacksResponse:
        if by not in ("all", "user", "system"):
            raise ValueError("by must be 'all', 'user' or 'system'.")
        return self._collection(
            Endpoints.USER_FEEDBACKS,
            UserFeedbacksResponse,
            "user_feedbacks",
            user_id=_member_id(user_id),
            by=by,
            **_page(page, per_page),
        )

    def user_feedbacks_summary(self, user_id: int | str) -> UserFeedbacksSummaryResponse:
        payload = self._marketplace(Endpoints.USER_FEEDBACKS_SUMMARY, user_id=_member_id(user_id))
        return decode(UserFeedbacksSummaryResponse, payload)

    def search_suggestions(self, query: str) -> SearchSuggestionsResponse:
        return self._collection(
            Endpoints.SEARCH_SUGGESTIONS,
            SearchSuggestionsResponse,
            "search_suggestions",
            query=query,
        )

    def catalog_filters(
        self,
        query: str | None = None,
        catalog_ids: Ids | None = None,
        brand_ids: Ids | None = None,
        status_ids: Ids | None = None,
        color_ids: Ids | None = None,
    ) -> FiltersResponse:
        params = {}
        for key, ids in (
            ("catalog_ids", catalog_ids),
            ("brand_ids", brand_ids),
            ("status_ids", status_ids),
            ("color_ids", color_ids),
        ):
            if ids is not None:
                values = ids if isinstance(ids, list) else [ids]
                params[key] = ",".join(str(_positive(value, key)) for value in values)
        return self._collection(
            Endpoints.CATALOG_FILTERS,
            FiltersResponse,
            "filters",
            search_text=query,
            time=int(time()),
            **params,
        )

    def catalogs_list(self) -> list[Catalog]:
        payload = self._marketplace(Endpoints.CATALOG_INITIALIZERS, page=1, time=int(time()))
        dtos = payload.get("dtos")
        if not isinstance(dtos, dict) or not isinstance(dtos.get("catalogs"), list):
            raise InvalidResponseError("Expected a list of catalogs.", reason="marketplace")
        return [decode(Catalog, item) for item in dtos["catalogs"]]
