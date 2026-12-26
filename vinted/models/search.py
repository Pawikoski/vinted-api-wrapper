from dataclasses import dataclass, field
from typing import Optional

from .base import VintedResponse
from .items import Item
from .users import DetailedUser


@dataclass
class DominantBrand:
    id: int
    title: Optional[str] = None
    slug: Optional[str] = None
    favourite_count: Optional[int] = None
    pretty_favourite_count: Optional[str] = None
    item_count: Optional[int] = None
    pretty_item_count: Optional[str] = None
    is_visible_in_listings: Optional[bool] = None
    requires_authenticity_check: Optional[bool] = None
    is_luxury: Optional[bool] = None
    is_hvf: Optional[bool] = None
    path: Optional[str] = None
    url: Optional[str] = None
    is_favourite: Optional[bool] = None


@dataclass
class SearchTrackingParams:
    search_correlation_id: Optional[str] = None
    search_session_id: Optional[str] = None


@dataclass
class SearchSuggestionParam:
    title: list[str] = field(default_factory=list)
    entity_combination: list[str] = field(default_factory=list)
    source: list[str] = field(default_factory=list)
    search_signals: list[str] = field(default_factory=list)


@dataclass
class SearchSuggestion:
    title: str
    total_score: Optional[float] = None
    origin_id: Optional[int] = None
    params: list[SearchSuggestionParam] = field(default_factory=list)
    suggestion_id: Optional[int] = None
    suggestion_type: Optional[int] = None


@dataclass
class SearchResponse(VintedResponse):
    dominant_brand: Optional[DominantBrand]
    items: list[Item]
    search_tracking_params: Optional[SearchTrackingParams]
    next_url: Optional[str] = None
    promoted_ids: frozenset[str] = frozenset()


@dataclass
class UserSearchResponse(VintedResponse):
    users: list[DetailedUser]


@dataclass
class SearchSuggestionsResponse(VintedResponse):
    search_suggestions: list[SearchSuggestion]
