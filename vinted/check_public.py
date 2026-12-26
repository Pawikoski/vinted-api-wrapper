"""Optional live check for the installed package. Report counts only."""

import argparse
import sys

from . import HTTPError, Vinted, VintedError, __version__


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--domain", default="pl", help="Marketplace domain suffix (default: pl)")
    parser.add_argument(
        "--currency", type=str.upper, help="Expected marketplace currency, e.g. PLN"
    )
    args = parser.parse_args(argv)

    stage = "client"
    try:
        with Vinted(domain=args.domain) as client:
            stage = "search"
            items = client.search(query="sneakers", per_page=6).items
            if not items:
                print("search failed: no items", file=sys.stderr)
                return 1
            if args.currency and any(
                not item.price or item.price.currency_code != args.currency for item in items
            ):
                print("search failed: missing or unexpected currency", file=sys.stderr)
                return 1

            stage = "item_details"
            first = items[0]
            details = client.item_details(first.url)
            if details.id != str(first.id):
                print("item_details failed: item ID mismatch", file=sys.stderr)
                return 1
            if args.currency and details.currency_code and details.currency_code != args.currency:
                print("item_details failed: unexpected currency", file=sys.stderr)
                return 1
            photos = len(details.photos)
            characters = len(details.description.strip())
            attributes = len(details.attributes)
            counts = (
                f"items={len(items)} photos={photos} description_chars={characters} "
                f"attributes={attributes}"
            )
            if not (photos or characters or attributes or details.title or details.price):
                print("item_details failed: no listing data", file=sys.stderr)
                return 1
            print(f"OK version={__version__} domain={args.domain} {counts}")
            return 0
    except HTTPError as exc:
        print(
            f"{stage} failed: HTTP {exc.status} ({exc.operation}), retry_after={exc.retry_after}",
            file=sys.stderr,
        )
    except (VintedError, ValueError) as exc:
        print(f"{stage} failed: {type(exc).__name__}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
