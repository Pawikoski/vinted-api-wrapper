from dataclasses import dataclass
from typing import Any, List, Optional

from .base import VintedResponse
from .photos import PhotoThumbnail


@dataclass
class SelectedFilter:
    code: Optional[str]
    ids: list


@dataclass
class FilterOption:
    id: Optional[int]
    title: Optional[str]
    type: Optional[str]
    options: Optional[List["FilterOption"]]


@dataclass
class SearchTranslationsNoResults:
    body: Optional[str]
    title: Optional[str]


@dataclass
class SearchTranslations:
    placeholder: Optional[str]
    no_results: Optional[SearchTranslationsNoResults]


@dataclass
class Filter:
    id: Optional[int]
    title: Optional[str]
    code: str
    display_type: Optional[str]
    selection_type: Optional[str]
    is_selection_highlighted: Optional[bool]
    is_new_filter: Optional[bool]
    search_translations: Optional[SearchTranslations]
    options: List[FilterOption]
    position: Optional[int]


@dataclass
class InitializersFilters:
    query: Optional[str]
    catalogIds: list
    priceFrom: Any
    priceTo: Any
    currency: Any
    colorIds: list
    brandIds: list
    sizeIds: list
    materialIds: list
    videoGameRatingIds: list
    statusIds: list
    sortBy: Any
    isPopularCatalog: Optional[bool]
    isPersonalizationDisabled: Optional[bool]
    catalogFrom: Any
    disableSearchSaving: Any


@dataclass
class CatalogPhoto:
    url: Optional[str]
    thumbnails: Optional[List[PhotoThumbnail]]


@dataclass
class Catalog:
    id: int
    title: str
    code: Optional[str]
    size_group_id: Optional[int]
    size_group_ids: List[int]
    multiple_size_group_ids: Any
    leaf_multiple_size_group_ids: Any
    shippable: Optional[bool]
    author_field_visibility: Optional[int]
    brand_field_visibility: Optional[int]
    book_title_field_visibility: Optional[int]
    color_field_visibility: Optional[int]
    isbn_field_visibility: Optional[int]
    size_field_visibility: Optional[int]
    video_game_rating_field_visibility: Optional[int]
    measurements_field_visibility: Optional[bool]
    condition_field_visible: Optional[bool]
    restricted_to_status_id: Any
    landing: Any
    allow_browsing_subcategories: Optional[bool]
    badge: Any
    package_size_ids: list
    order: Optional[int]
    item_count: Optional[int]
    photo: Optional[CatalogPhoto]
    unisex_catalog_id: Any
    catalogs: Optional[List["Catalog"]]
    url: Optional[str]
    url_en: Optional[str]


@dataclass
class SelectedDynamicFilter:
    code: Optional[str]
    ids: list


@dataclass
class InitializersDtos:
    catalogs: List[Catalog]
    dynamicFilters: List[Filter]
    selectedDynamicFilters: List[SelectedDynamicFilter]
    supportedDisplayTypes: list
    selectedDefaultFilters: list


@dataclass
class FiltersResponse(VintedResponse):
    filters: List[Filter]
    selected_filters: List[SelectedFilter]


@dataclass
class InitializersResponse(VintedResponse):
    dtos: InitializersDtos
    filters: Optional[InitializersFilters]
