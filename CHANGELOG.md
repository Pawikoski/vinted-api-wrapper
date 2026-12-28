# Changelog

## Unreleased

- Fill `brand_title` and `size_title` on catalog items from `item_box` when the response omits them. Search results previously left both fields empty.

## 1.0.1

- The standalone guest client now identifies itself with the package name, version and repository. Caller-supplied sessions keep their own identification.
- Select the catalog locale from the marketplace domain independently of the preferred display language. Search and item prices were checked live in Poland, France, Germany and the UK.
- Read public wardrobes from the current listings endpoint, including profiles whose initial HTML omits the listings. Preserve visibility and sold flags on detailed items.
- Report the failed operation on `HTTPError`. A refusal on the homepage can now be distinguished from a catalog failure without logging request URLs.
- Run `python -m vinted.check_public --domain pl --currency PLN` for an optional live guest check from an installed package.

## 1.0.0

- Search by keyword, filter IDs or a marketplace link. Follow the pagination timestamp returned by the catalog service and deduplicate promoted placements.
- Read public item descriptions, galleries, availability, shipping, seller location and visible wardrobe listings.
- Access the same read operations through synchronous and asynchronous context managers.
- Parse saved responses without network access. The test suite uses synthetic data.
- Preserve the existing member, feedback, filter and suggestion method names. Live availability varies by marketplace.

### Migration from 0.3.9

- Catch `VintedError` instead of checking for a dictionary containing an error string. HTTP failures expose the status and retry delay.
- To serialize an entire search result, use `json.dumps(dataclasses.asdict(page), default=list)` so the set of promoted IDs becomes a list.
- Read `item.price.amount` and `item.price.currency_code` when `item.price` is present. Handle missing optional metadata.
- Use `item_details()` for a gallery of URL strings. `item_info().item.photos` remains a list of photo objects. Public pages may omit fields that used to come from JSON.
- Use the built-in guest session lifecycle. The legacy cookie helpers and the dependencies on Cloudscraper and dacite have been removed.
- Python 3.10 or later is required.
