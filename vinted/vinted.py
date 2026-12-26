"""Public, read-only Vinted client."""

import logging
import re
from collections.abc import Iterator
from dataclasses import replace

from .catalog import catalog_url, item_url, parse_catalog, validate_domain
from .details import (
    COMPONENT_HEADERS,
    ItemDetails,
    ItemState,
    component_url,
    decode_component,
    item_plugins,
    parse_details,
    parse_state,
    plugin_seller,
    profile_location,
)
from .exceptions import HTTPError, InvalidResponseError
from .marketplace import Marketplace
from .models._decode import decode
from .models.items import DetailedItem, Item, ItemPhoto, ItemsResponse
from .models.other import Domain, SortOption
from .models.search import SearchResponse
from .models.users import ItemUser
from .transport import GuestTransport

Ids = int | list[int] | None


class Vinted(Marketplace):
    """Client for one marketplace. Construction performs no requests."""

    def __init__(
        self,
        domain: Domain = "pl",
        language: str = "en-US",
        proxy: str | None = None,
        *,
        timeout: float | tuple[float, float] = (5, 20),
        transport: GuestTransport | None = None,
    ):
        self.domain = validate_domain(domain)
        self.base_url = f"https://www.vinted.{domain}"
        self.api_url = self.base_url + "/api/v2"
        if transport is not None and (transport.origin != self.base_url or proxy is not None):
            raise ValueError("Configure the proxy and matching domain on the supplied transport.")
        self.transport = (
            transport
            if transport is not None
            else GuestTransport(
                domain,
                language,
                proxy,
                timeout=timeout,
            )
        )

    def close(self) -> None:
        self.transport.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def update_proxy(self, proxy: str | None) -> None:
        self.transport.update_proxy(proxy)

    def set_log_level(self, level: int) -> None:
        logging.getLogger("vinted").setLevel(level)

    def _get(self, url: str, **kwargs):
        return self.transport.get(url, **kwargs)

    def _json(self, url: str) -> dict:
        return self.transport.json(url)

    def search(
        self,
        url: str | None = None,
        page: int = 1,
        per_page: int = 96,
        query: str | None = None,
        price_from: float | None = None,
        price_to: float | None = None,
        order: SortOption = "newest_first",
        catalog_ids: Ids = None,
        size_ids: Ids = None,
        brand_ids: Ids = None,
        status_ids: Ids = None,
        color_ids: Ids = None,
        patterns_ids: Ids = None,
        material_ids: Ids = None,
        video_game_platform_ids: Ids = None,
        country_ids: str | list[str] | None = None,
        *,
        currency: str | None = None,
        **filters,
    ) -> SearchResponse:
        """Fetch a single page from a catalog link or search filters."""
        api_url = catalog_url(
            url,
            domain=self.domain,
            page=page,
            per_page=per_page,
            query=query,
            price_from=price_from,
            price_to=price_to,
            currency=currency,
            order=order,
            catalog_ids=catalog_ids,
            size_ids=size_ids,
            brand_ids=brand_ids,
            status_ids=status_ids,
            color_ids=color_ids,
            patterns_ids=patterns_ids,
            material_ids=material_ids,
            video_game_platform_ids=video_game_platform_ids,
            country_ids=country_ids,
            **filters,
        )
        return parse_catalog(self._json(api_url), api_url, domain=self.domain)

    def iter_pages(
        self, url: str | None = None, *, max_pages: int = 1, **filters
    ) -> Iterator[SearchResponse]:
        """Follow pagination links lazily, up to a caller-supplied bound."""
        if type(max_pages) is not int or max_pages < 1:
            raise ValueError("max_pages must be a positive integer.")
        current = None
        for _ in range(max_pages):
            page = self.search(url, **filters)
            if page.pagination:
                if current is not None and page.pagination.current_page <= current:
                    raise InvalidResponseError("Pagination did not advance.", reason="catalog")
                current = page.pagination.current_page
            yield page
            if not page.next_url:
                break
            url, filters = page.next_url, {}

    def iter_items(
        self, url: str | None = None, *, max_pages: int = 1, **filters
    ) -> Iterator[Item]:
        """Yield each item ID once across all requested pages."""
        seen = set()
        for page in self.iter_pages(url, max_pages=max_pages, **filters):
            for item in page.items:
                if item.id not in seen:
                    seen.add(item.id)
                    yield item

    def component(self, item: int | str) -> str:
        """Read a public item page for further parsing."""
        url, _ = item_url(item, self.domain)
        response = self._get(component_url(url), headers=COMPONENT_HEADERS)
        return decode_component(response.content, response.headers.get("Content-Type", ""))

    def _read_item(self, item: int | str) -> tuple[str, str, str, list]:
        url, identifier = item_url(item, self.domain)
        cached = self.transport.has_guest_cookies()
        component = self.component(url)
        try:
            plugins = item_plugins(component)
        except InvalidResponseError:
            # An incomplete successful page may need a fresh guest context.
            # Do not retry an HTTP failure, including a refusal or rate limit.
            if not cached:
                raise
            self.transport.clear_guest_session()
            component = self.component(url)
            plugins = item_plugins(component)
        return url, identifier, component, plugins

    def profile_location(self, user_id: int | str) -> str:
        """Read the publicly displayed location, or an empty string if omitted."""
        if not re.fullmatch(r"[1-9][0-9]{0,30}", str(user_id)):
            raise ValueError("Expected a positive member ID.")
        return profile_location(self._get(f"{self.base_url}/member/{user_id}").content)

    def seller_id(self, item_id: int | str) -> str:
        """Return the public seller ID without fetching a separate profile."""
        _, identifier, _, plugins = self._read_item(item_id)
        return plugin_seller(plugins, identifier)

    def item_details(self, item_id: int | str, *, include_location: bool = False) -> ItemDetails:
        """Read a public item by ID or link. Profile lookup is opt-in."""
        _, identifier, component, plugins = self._read_item(item_id)
        details = parse_details(component, identifier, plugins)
        if include_location and not details.location and details.seller_id:
            return replace(details, location=self.profile_location(details.seller_id))
        return details

    def item_info(self, item_id: int | str) -> ItemsResponse:
        """Expose public page data using the original response.item interface."""
        url, identifier, component, plugins = self._read_item(item_id)
        details = parse_details(component, identifier, plugins)
        try:
            closed = not parse_state(component, identifier).active
        except InvalidResponseError:
            closed = None
        user = decode(ItemUser, {"id": details.seller_id}) if details.seller_id else None
        item = DetailedItem(
            id=int(identifier),
            url=url,
            title=details.title or None,
            description=details.description,
            price=details.price or None,
            currency=details.currency_code or None,
            is_closed=closed,
            photos=[ItemPhoto(url=photo) for photo in details.photos],
            user=user,
            localization=details.location or None,
        )
        return ItemsResponse(code=0, pagination=None, item=item, plugins=plugins)

    def item_state(self, item_id: int | str) -> ItemState:
        """Check availability. Unknown delivery terms are represented by None."""
        url, identifier = item_url(item_id, self.domain)
        try:
            component = self.component(url)
        except HTTPError as exc:
            if exc.status in (404, 410):
                return ItemState(False)
            raise
        return parse_state(component, identifier)

    def fetch_offer_description(self, url: str) -> str | None:
        return self.item_details(url).description or None
