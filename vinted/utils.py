"""Validation and conversion of public marketplace links."""

import re
from typing import get_args
from urllib.parse import SplitResult, parse_qsl, urlsplit

from .exceptions import InvalidUrlException
from .models.other import Domain


def validate_domain(domain: str) -> str:
    """Return a supported marketplace suffix, including multi-part suffixes."""
    if domain not in get_args(Domain):
        raise InvalidUrlException("Unknown Vinted marketplace.")
    return domain


def public_parts(url: str, domain: str | None) -> SplitResult:
    if not isinstance(url, str) or re.search(r"[\s\\\x00-\x1f\x7f]", url):
        raise InvalidUrlException("Invalid marketplace URL.")
    try:
        parts = urlsplit(url)
        host = parts.hostname or ""
        port = parts.port
    except ValueError:
        raise InvalidUrlException("Invalid marketplace URL.") from None
    if domain is None:
        domain = host.removeprefix("www.").removeprefix("vinted.")
    site = "vinted." + validate_domain(domain)
    if (
        parts.scheme != "https"
        or host not in (site, "www." + site)
        or parts.username is not None
        or port not in (None, 443)
    ):
        raise InvalidUrlException("Expected a public HTTPS URL for the selected marketplace.")
    return parts


def parse_url_to_params(url: str, *, domain: str | None = None) -> dict[str, str]:
    """Decode a catalog link into search filters without browser tracking or paging."""
    parts = public_parts(url, domain)
    if parts.path != "/catalog" and not parts.path.startswith("/catalog/"):
        raise InvalidUrlException("Expected a catalog URL.")

    params = {}
    attributes: dict[str, list[str]] = {}
    for key, value in parse_qsl(parts.query, keep_blank_values=True):
        if key in {
            "page",
            "per_page",
            "time",
            "order",
            "_rsc",
            "catalog_from",
            "search_id",
            "global_search_session_id",
            "fbclid",
            "gclid",
        } or key.startswith("utm_"):
            continue
        attribute = re.fullmatch(r"attribute_ids\[([a-zA-Z0-9_]+)\]", key)
        if attribute:
            attributes.setdefault(attribute[1], []).append(value)
            continue
        name = key.removesuffix("[]")
        if name != key or name.endswith("_ids") or name == "catalog":
            attributes.setdefault(name.removesuffix("_ids"), []).append(value)
        else:
            params[key] = value

    category = re.fullmatch(r"/catalog/([0-9]+)(?:-[^/]+)?/?", parts.path)
    if category and not any(attributes.get("catalog", [])):
        attributes["catalog"] = [category[1]]
    for name, values in attributes.items():
        params[name + "_ids"] = ",".join(values)
    return params
