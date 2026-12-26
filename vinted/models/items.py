from dataclasses import dataclass, field
from numbers import Number
from typing import Any, Optional

from .base import VintedResponse
from .money import Conversion, CurrencyAmount, Price
from .photos import PhotoHighResolution, PhotoThumbnail
from .users import ItemUser, UserPhoto


@dataclass
class User:
    id: Optional[int] = None
    login: Optional[str] = None
    profile_url: Optional[str] = None
    photo: Optional[UserPhoto] = None
    business: Optional[bool] = None


@dataclass
class BrandDto:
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
class BrandDtoShort:
    id: int
    title: Optional[str] = None
    slug: Optional[str] = None
    path: Optional[str] = None
    is_favourite: Optional[bool] = None


@dataclass
class ItemBox:
    first_line: Optional[str] = None
    second_line: Optional[str] = None


@dataclass
class SearchParams:
    score: Optional[Number] = None
    matched_queries: Any = None


@dataclass
class ItemPhoto:
    id: Optional[int] = None
    image_no: Optional[int] = None
    width: Optional[int] = None
    height: Optional[int] = None
    dominant_color: Optional[str] = None
    dominant_color_opaque: Optional[str] = None
    url: Optional[str] = None
    is_main: Optional[bool] = None
    thumbnails: list[PhotoThumbnail] = field(default_factory=list)
    high_resolution: Optional[PhotoHighResolution] = None
    is_suspicious: Optional[bool] = None
    full_size_url: Optional[str] = None
    is_hidden: Optional[bool] = None
    extra: Any = None


@dataclass
class Item:
    id: int
    title: str
    price: Optional[Price] = None
    is_visible: Optional[bool] = None
    discount: Any = None
    brand_title: Optional[str] = None
    user: Optional[User] = None
    url: str = ""
    promoted: bool = False
    photo: Optional[ItemPhoto] = None
    favourite_count: Optional[int] = None
    is_favourite: Optional[bool] = None
    badge: Any = None
    conversion: Optional[Conversion] = None
    service_fee: Optional[CurrencyAmount] = None
    total_item_price: Optional[CurrencyAmount] = None
    view_count: Optional[int] = None
    size_title: Optional[str] = None
    content_source: Optional[str] = None
    status: Optional[str] = None
    icon_badges: list[Any] = field(default_factory=list)
    item_box: Optional[ItemBox] = None
    search_tracking_params: Optional[SearchParams] = None
    photos: list[ItemPhoto] = field(default_factory=list)


@dataclass
class ItemAttribute:
    code: Optional[str] = None
    ids: list[int] = field(default_factory=list)


@dataclass
class DescriptionAttribute:
    code: Optional[str] = None
    title: Optional[str] = None
    value: Optional[str] = None
    faq_id: Any = None


@dataclass
class ItemAlert:
    pass


@dataclass
class DetailedItem:
    id: int
    title: Optional[str] = None
    description: Optional[str] = None
    status_id: Optional[int] = None
    disposal_conditions: Optional[int] = None
    catalog_id: Optional[int] = None
    is_hidden: Optional[bool] = None
    is_hidden_with_item_restrictions: Optional[bool] = None
    is_reserved: Optional[bool] = None
    is_closed: Optional[bool] = None
    is_draft: Optional[bool] = None
    is_processing: Optional[bool] = None
    item_closing_action: Any = None
    currency: Optional[str] = None
    photos: list[ItemPhoto] = field(default_factory=list)
    price: Optional[str | Price] = None
    transaction_permitted: Optional[bool] = None
    transaction_permitted_with_item_restrictions: Optional[bool] = None
    reservation: Any = None
    offline_verification: Optional[bool] = None
    offer_price: Optional[str | Price] = None
    conversion: Optional[Conversion] = None
    is_cross_currency_payment: Optional[bool] = None
    favourite_count: Optional[int] = None
    is_favourite: Optional[bool] = None
    view_count: Optional[int] = None
    user: Optional[ItemUser] = None
    can_edit: Optional[bool] = None
    can_delete: Optional[bool] = None
    can_reserve: Optional[bool] = None
    instant_buy: Optional[bool] = None
    can_buy: Optional[bool] = None
    can_bundle: Optional[bool] = None
    promoted: Optional[bool] = None
    brand_dto: Optional[BrandDtoShort] = None
    path: Optional[str] = None
    url: Optional[str] = None
    color1: Any = None
    status: Optional[str] = None
    localization: Optional[str] = None
    item_alert: Optional[ItemAlert] = None
    service_fee: Optional[str | CurrencyAmount] = None
    offline_verification_fee: Optional[str | CurrencyAmount] = None
    total_item_price: Optional[str | CurrencyAmount] = None
    can_push_up: Optional[bool] = None
    stats_visible: Optional[bool] = None
    is_sold: Optional[bool] = None
    is_visible: Optional[bool] = None


@dataclass
class ItemsResponse(VintedResponse):
    item: DetailedItem
    plugins: Optional[list[Any]] = None


@dataclass
class UserItemsResponse(VintedResponse):
    drafts: Optional[list[DetailedItem]]
    items: list[DetailedItem]
