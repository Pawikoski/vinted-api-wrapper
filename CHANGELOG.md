# Changelog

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
