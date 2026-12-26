from dataclasses import dataclass
from typing import Any, Optional


@dataclass
class PhotoHighResolution:
    id: Optional[str]
    timestamp: Optional[int]
    orientation: Any


@dataclass
class PhotoThumbnail:
    type: Optional[str]
    url: Optional[str]
    width: Optional[int]
    height: Optional[int]
    original_size: Optional[bool]
