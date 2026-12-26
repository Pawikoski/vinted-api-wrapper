from dataclasses import dataclass
from typing import Any, List, Optional

from .base import VintedResponse
from .money import MethodPay
from .photos import PhotoHighResolution, PhotoThumbnail


@dataclass
class UserVerificationOption:
    valid: Optional[bool]
    verified_at: Optional[Any]
    available: Optional[bool]


@dataclass
class UserVerification:
    email: Optional[UserVerificationOption]
    facebook: Optional[UserVerificationOption]
    google: Optional[UserVerificationOption]


@dataclass
class Discount:
    minimal_item_count: Optional[int]
    fraction: Optional[str]


@dataclass
class BundleDiscount:
    id: Optional[int]
    user_id: Optional[int]
    enabled: Optional[bool]
    minimal_item_count: Optional[int]
    fraction: Optional[str]
    discounts: List[Discount]


@dataclass
class UserPhoto:
    id: Optional[int]
    width: Optional[int]
    height: Optional[int]
    temp_uuid: Any
    url: Optional[str]
    dominant_color: Optional[str]
    dominant_color_opaque: Optional[str]
    thumbnails: List[PhotoThumbnail]
    is_suspicious: Optional[bool]
    orientation: Any
    high_resolution: Optional[PhotoHighResolution]
    full_size_url: Optional[str]
    is_hidden: Optional[bool]
    extra: Any


@dataclass
class DetailedUser:
    id: int
    anon_id: Optional[str]
    login: Optional[str]
    real_name: Any
    email: Any
    birthday: Any
    item_count: Optional[int]
    given_item_count: Optional[int]
    taken_item_count: Optional[int]
    followers_count: Optional[int]
    following_count: Optional[int]
    following_brands_count: Optional[int]
    positive_feedback_count: Optional[int]
    neutral_feedback_count: Optional[int]
    negative_feedback_count: Optional[int]
    meeting_transaction_count: Optional[int]
    account_status: Optional[int]
    feedback_reputation: Optional[float]
    feedback_count: Optional[int]
    is_on_holiday: Optional[bool]
    is_publish_photos_agreed: Optional[bool]
    expose_location: Optional[bool]
    third_party_tracking: Optional[bool]
    default_address: Any
    last_loged_on_ts: Optional[str]
    city_id: Optional[int]
    city: Optional[str]
    country_id: Optional[int]
    country_code: Optional[str]
    country_iso_code: Optional[str]
    country_title: Optional[str]
    contacts_permission: Any
    contacts: Any
    photo: Optional[UserPhoto]
    path: Optional[str]
    moderator: Optional[bool]
    is_catalog_moderator: Optional[bool]
    is_catalog_role_marketing_photos: Optional[bool]
    hide_feedback: Optional[bool]
    allow_direct_messaging: Optional[bool]
    bundle_discount: Optional[BundleDiscount]
    fundraiser: Any
    business_account_id: Any
    has_ship_fast_badge: Optional[bool]
    total_items_count: Optional[int]
    about: Optional[str]
    verification: Optional[UserVerification]
    avg_response_time: Any
    carrier_ids: Optional[List[int]]
    carriers_without_custom_ids: Optional[List[int]]
    locale: Optional[str]
    updated_on: Optional[int]
    is_hated: Optional[bool]
    hates_you: Optional[bool]
    is_favourite: Optional[bool]
    profile_url: Optional[str]
    share_profile_url: Optional[str]
    facebook_user_id: Any
    is_online: Optional[bool]
    can_view_profile: Optional[bool]
    can_bundle: Optional[bool]
    country_title_local: Optional[str]
    last_loged_on: Optional[str]
    accepted_pay_in_methods: List[MethodPay]
    localization: Any
    is_bpf_price_prominence_applied: Optional[bool]
    msg_template_count: Optional[int]
    is_account_banned: Optional[bool]
    account_ban_date: Any
    is_account_ban_permanent: Optional[bool]
    business_account: Any
    business: Optional[bool]


@dataclass
class ShortUser:
    id: int
    login: Optional[str]
    profile_url: Optional[str]
    photo: Optional[UserPhoto]


@dataclass
class Comment:
    comment: Optional[str]
    user: Optional[ShortUser]


@dataclass
class UserFeedback:
    id: int
    created_at_ts: Optional[str]
    item_title: Optional[str]
    item_id: Optional[int]
    feedback: Optional[str]
    rating: Optional[int]
    feedback_rate: Optional[int]
    feedback_user_id: Optional[int]
    system_feedback: Optional[bool]
    is_system_comment: Any
    external_type: Any
    comment: Optional[Comment]
    user_id: Optional[int]
    user: Optional[ShortUser]
    can_change: Optional[bool]
    can_delete: Optional[bool]
    created_at: Optional[str]
    can_comment: Optional[bool]
    can_change_comment: Optional[bool]
    can_delete_comment: Optional[bool]
    localization: Any
    feedback_url: Optional[str]


@dataclass
class FeedbacksSummary:
    feedback_count: Optional[int]
    feedback_rating: Optional[str]
    system_feedback_count: Optional[int]
    system_feedback_rating: Optional[str]
    user_feedback_count: Optional[int]
    user_feedback_rating: Optional[str]


@dataclass
class UserFeedbacksSummaryResponse(VintedResponse):
    user_feedback_summary: Optional[FeedbacksSummary] = None


@dataclass
class UserFeedbacksResponse(VintedResponse):
    user_feedbacks: List[UserFeedback]


@dataclass
class UserResponse(VintedResponse):
    user: DetailedUser


@dataclass
class SellerBadge:
    type: Optional[str]


@dataclass
class ItemUser:
    id: int
    login: Optional[str]
    country_id: Optional[int]
    feedback_count: Optional[int]
    feedback_reputation: Optional[float]
    moderator: Optional[bool]
    can_bundle: Optional[bool]
    business_account: Any
    business: Optional[bool]
    photo: Optional[UserPhoto]
    can_view_profile: Optional[bool]
    bundle_discount: Any
    country_title_local: Optional[str]
    last_loged_on_ts: Optional[str]
    last_logged_on_ts: Optional[str]
    item_count: Optional[int]
    is_on_holiday: Optional[bool]
    expose_location: Optional[bool]
    city: Optional[str]
    locale: Optional[str]
    followers_count: Optional[int]
    following_count: Optional[int]
    is_banned: Optional[bool]
    is_favourite: Optional[bool]
    seller_badges: List[SellerBadge]
    is_hated: Optional[bool]
    hates_you: Optional[bool]
