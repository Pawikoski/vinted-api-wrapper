# Vinted API Wrapper

[![PyPI](https://img.shields.io/pypi/v/vinted-api-wrapper)](https://pypi.org/project/vinted-api-wrapper/)
[![Python](https://img.shields.io/pypi/pyversions/vinted-api-wrapper)](https://pypi.org/project/vinted-api-wrapper/)
[![License](https://img.shields.io/badge/license-MIT-blue)](https://github.com/Pawikoski/vinted-api-wrapper/blob/master/LICENSE)

Search Vinted, read item descriptions and galleries, and check whether an item is still available. This unofficial Python library supports synchronous and asynchronous clients. It reads public marketplace data as a guest. Creating a client makes no network requests.

## Install and verify

Use Python 3.10 or later in a virtual environment.

```sh
python -m pip install --upgrade "vinted-api-wrapper>=1.0.1"
```

The import name is `vinted`. The default client manages its own guest session. No account, external HTTP client or browser setup is required.

To check your installation against the live marketplace, run this optional command once.

```sh
python -m vinted.check_public --domain pl --currency PLN
```

It searches for sneakers and reads the first item. It checks the ID and currency, prints counts without listing or member data, and exits with a nonzero status on failure. The currency check applies to all returned search prices and to the item page when it shows a currency.

Vinted can change its website, restrict access or return stale results. Respect the marketplace's terms, access decisions and request limits. The library has no account login or purchase operations.

## Search

```python
from vinted import Vinted

with Vinted() as client:
    page = client.search(query="sneakers", per_page=6)
    for item in page.items:
        print(item.title, item.url)
        if item.price:
            print(item.price.amount, item.price.currency_code)
```

`search()` reads one page. It defaults to `page=1`, `per_page=96` and `order="newest_first"`. Supported orders also include `relevance`, `price_low_to_high` and `price_high_to_low`. A successful empty page has `items=[]`. Unrecognized responses raise an exception.

Use `catalog_ids`, `brand_ids`, `size_ids`, `status_ids`, `color_ids`, `material_ids`, `patterns_ids`, `video_game_platform_ids` and `country_ids` to narrow results. A single ID and a list of IDs are both accepted. Filter IDs and availability depend on the marketplace.

You can also pass a browser link. Its search filters take precedence over matching keyword arguments. Set the page, page size and order in Python. Tracking parameters and old page timestamps are dropped.

```python
from vinted import Vinted

link = "https://www.vinted.pl/catalog?search_text=boots&price_to=120&currency=PLN"
with Vinted() as client:
    for item in client.iter_items(url=link, max_pages=2):
        print(item.id, item.title)
```

Both `iter_pages()` and `iter_items()` are lazy and default to one page. They follow `page.next_url` using the server's pagination timestamp. Pass `max_pages` to set a larger bound. To resume manually, use `client.search(url=page.next_url)` only when `page.next_url` is present.

- Each page keeps the first position of a duplicate ID and prefers ordinary listing data when both placements appear. `page.promoted_ids` contains string IDs seen only in promoted placements on that page.
- Across pages, `iter_items()` yields the first occurrence of each ID once.
- `price`, `service_fee` and `total_item_price` are separate optional amounts. Use `decimal.Decimal` on a present `.amount` string for arithmetic. A displayed total may exclude shipping.
- Some fields, including photos, seller and pagination, may be absent. A catalog result is a snapshot and cannot establish that an item is still for sale.

## Item pages

Pass a numeric ID, a relative item path or a full HTTPS link on the selected marketplace. Prefer the link returned by search when available.

```python
from vinted import Vinted

with Vinted() as client:
    page = client.search(query="boots", per_page=12)
    if page.items:
        link = page.items[0].url
        details = client.item_details(link)
        print(details.description, details.attributes)
        for photo_url in details.photos:
            print(photo_url)
        state = client.item_state(link)
        print(state.active, state.shipping)
```

| Method | Result |
| --- | --- |
| `item_details(id_or_url)` | An `ItemDetails` object with string ID, description, photo URLs, localized attributes, seller ID and any visible location, title, price and currency. Missing text is an empty string. |
| `item_state(id_or_url)` | An `ItemState` with `active` and `shipping`. Shipping is `True`, `False` or `None` if unknown. HTTP 404 and 410 mean inactive for this method. |
| `seller_id(id_or_url)` | The public seller ID as a string, or an empty string when unavailable. |
| `profile_location(user_id)` | The location explicitly displayed on a public profile, when present. |
| `item_info(id_or_url)` | Compatibility interface with `.item`, `.item.photos` and `.plugins`. |
| `fetch_offer_description(url)` | Description text, or `None` when omitted. |

Each method reads its own page. Reuse `details` when you need multiple fields. `item_details(..., include_location=True)` permits an additional profile request if the item omits its seller's location.

## Marketplaces

`Vinted()` defaults to Poland. Set `domain` to choose the marketplace. The built-in transport selects the corresponding catalog locale. The separate `language` option sets the preferred display language and defaults to `en-US`. A `currency` search filter does not convert prices.

These are the live search and item page checks for 1.0.1 from one environment. Availability can vary by network and time.

| Marketplace | Client | Observed currency |
| --- | --- | --- |
| Poland | `Vinted()` | PLN |
| France | `Vinted(domain="fr")` | EUR |
| Germany | `Vinted(domain="de")` | EUR |
| United Kingdom | `Vinted(domain="co.uk")` | GBP |

The client also recognizes `at`, `be`, `com`, `cz`, `dk`, `es`, `fi`, `gr`, `hr`, `hu`, `it`, `lt`, `lu`, `nl`, `pt`, `ro`, `se` and `sk`. URL and locale selection for these domains are covered by offline tests. Live access and response formats may differ.

## Members and filters

`member_items(user_id)` reads the first public wardrobe page as a `SearchResponse`. It filters out items marked as reserved, sold, hidden, closed, drafts or invisible. For pagination and detailed records use `user_items(user_id, page=1, per_page=96)`. Optional fields such as `is_sold` and `is_visible` are `None` if omitted. Both methods were checked live on the Polish marketplace.

The following compatibility methods have offline tests. Their availability depends on the marketplace and guest permissions.

| Methods | Returned data |
| --- | --- |
| `search_users(query)`, `user_info(user_id)` | `.users`, `.user` |
| `user_feedbacks(user_id)`, `user_feedbacks_summary(user_id)` | `.user_feedbacks`, `.user_feedback_summary` |
| `search_suggestions(query)`, `catalog_filters(query)` | `.search_suggestions`, `.filters` |
| `catalogs_list()` | A list of catalog entries |

## Async usage

```python
import asyncio
from vinted import AsyncVinted


async def main():
    async with AsyncVinted(domain="pl") as client:
        async for item in client.iter_items(query="jacket", max_pages=2):
            print(item.title)


asyncio.run(main())
```

Use `await client.search(...)` and `await client.item_details(...)` for individual calls. Each async client schedules HTTP work on a single worker thread, in order. Cancelling an await leaves an in-flight HTTP request running until completion or timeout. Use `async with` or `await client.aclose()` to release resources.

## Handling errors

```python
from vinted import HTTPError, InvalidResponseError, TransportError, Vinted

try:
    with Vinted(timeout=(5, 20)) as client:
        results = client.search(query="scarf")
except HTTPError as error:
    print(error.operation, "HTTP", error.status, "retry delay in seconds", error.retry_after)
except InvalidResponseError as error:
    print("Unrecognized response", error.reason)
except TransportError as error:
    print("Connection failed", error)
```

`HTTPError.operation` identifies where the request failed. For example, `HTTP 403 (home)` means the guest homepage request was refused before the catalog was queried. Other labels include `catalog`, `item`, `member`, `wardrobe` and the generic `request`. These labels omit search terms, URLs and IDs.

`VintedError` is the common base exception. `InvalidUrlException` also derives from `ValueError`. Invalid arguments can raise `ValueError`. `RateLimitExceededException` is an `HTTPError` for HTTP 429. A retry delay of zero means no positive delay was supplied. Stop on 403 or 429 and honor any `Retry-After` delay. The client can renew an expired cached guest session once on 401 without a delay. It never automatically retries 403 or 429.

Reuse the client for related requests. Use one synchronous client per thread. The default connect and read timeouts are 5 and 20 seconds. To integrate an existing HTTP layer, subclass `GuestTransport` and override `get`. Supply it as `Vinted(transport=...)` on the same domain. Use a dedicated anonymous session. Externally supplied sessions remain owned by the caller.

## Offline parsing

No network access is needed for this example.

```python
from vinted import catalog_url, parse_catalog

url = catalog_url(query="hat")
payload = {"items": [{"id": 42, "title": "Blue hat", "url": "/items/42-blue-hat"}]}
item = parse_catalog(payload, url).items[0]
assert (item.id, item.title) == (42, "Blue hat")
```

Use `vinted.details.decode_component(content, content_type)` for public item HTML or React component bytes. Pass its text and the item ID to `parse_details` or `parse_state`. `parse_member_items(content, user_id)` accepts public profile HTML.

## Upgrading from 0.3.9

Search now uses the marketplace catalog service. Missing metadata is optional, price fields use typed amounts, and failed reads raise exceptions instead of returning error dictionaries. `item_info()` keeps the response envelope, but fields that the public page omits are optional. Cookie management is internal. Remove calls to the old cookie helpers. See the [release notes](https://github.com/Pawikoski/vinted-api-wrapper/blob/master/CHANGELOG.md).

## Contributing

Write commit messages, pull request descriptions, code comments and documentation in English.

```sh
python -m pip install -e .
python -m unittest discover -s tests
```

Use synthetic examples in tests and bug reports. Include your Python version, domain, method and exception type. Keep cookies, credentials and identifiable member data out of reports.

[MIT license](https://github.com/Pawikoski/vinted-api-wrapper/blob/master/LICENSE). This project is independent of Vinted.
