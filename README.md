# Vinted API Wrapper

[![PyPI](https://img.shields.io/pypi/v/vinted-api-wrapper)](https://pypi.org/project/vinted-api-wrapper/)
[![Python](https://img.shields.io/pypi/pyversions/vinted-api-wrapper)](https://pypi.org/project/vinted-api-wrapper/)
[![License](https://img.shields.io/badge/license-MIT-blue)](https://github.com/Pawikoski/vinted-api-wrapper/blob/master/LICENSE)

Search Vinted, read item descriptions and galleries, and check whether an item is still available. This unofficial Python library supports synchronous and asynchronous clients. It reads public marketplace data as a guest. Creating a client makes no network requests.

**Service availability varies.** Vinted can change its website, restrict access or return stale results. In a release check the Polish catalog parser handled saved responses successfully, while a separate live guest request returned HTTP 403. Successful parsing of saved data does not guarantee live access. Respect the marketplace's terms, access decisions and request limits. The library has no account login or purchase operations.

## Install

Use Python 3.10 or later in a virtual environment.

```sh
python -m pip install --upgrade vinted-api-wrapper
```

The distribution is named `vinted-api-wrapper`. The import name is `vinted`.

## Search

```python
from vinted import Vinted

with Vinted(domain="pl", language="pl-PL") as client:
    page = client.search(query="sneakers", price_to=150, currency="PLN")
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

## Members and filters

`member_items(user_id)` reads the first visible grid of a public wardrobe from HTML, excluding recognized unavailable or reserved cards. It returns a `SearchResponse`. The following methods retain the JSON interfaces from earlier releases. Their availability depends on the domain and guest permissions. They have been tested against offline examples, and live support is unconfirmed.

| Methods | Returned data |
| --- | --- |
| `search_users(query)`, `user_info(user_id)` | `.users`, `.user` |
| `user_items(user_id, page=1, per_page=96)` | `.items` from the member listings endpoint |
| `user_feedbacks(user_id)`, `user_feedbacks_summary(user_id)` | `.user_feedbacks`, `.user_feedback_summary` |
| `search_suggestions(query)`, `catalog_filters(query)` | `.search_suggestions`, `.filters` |
| `catalogs_list()` | A list of catalog entries |

The default marketplace is `pl`. Other recognized suffixes are `at`, `be`, `co.uk`, `com`, `cz`, `de`, `dk`, `es`, `fi`, `fr`, `gr`, `hr`, `hu`, `it`, `lt`, `lu`, `nl`, `pt`, `ro`, `se` and `sk`. Recognition means the client can build URLs. Domains, languages and response formats can differ. The default language is `en-US`.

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
    print("HTTP", error.status, "retry delay in seconds", error.retry_after)
except InvalidResponseError as error:
    print("Unrecognized response", error.reason)
except TransportError as error:
    print("Connection failed", error)
```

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

Use `vinted.details.decode_component(content, content_type)` for public item HTML or React component bytes. Pass its text and the item ID as a string to `parse_details` or `parse_state`. `parse_member_items(content, user_id)` accepts public profile HTML.

## Upgrading from 0.3.9

Search now uses the marketplace catalog service. Missing metadata is optional, price fields use typed amounts, and failed reads raise exceptions instead of returning error dictionaries. `item_info()` keeps the response envelope, but fields that the public page omits are optional. Cookie management is internal. Remove calls to the old cookie helpers. See the [release notes](https://github.com/Pawikoski/vinted-api-wrapper/blob/master/CHANGELOG.md).

## Contributing

```sh
python -m pip install -e .
python -m unittest discover -s tests
```

Use synthetic examples in tests and bug reports. Include your Python version, domain, method and exception type. Keep cookies, credentials and identifiable member data out of reports.

[MIT license](https://github.com/Pawikoski/vinted-api-wrapper/blob/master/LICENSE). This project is independent of Vinted.
