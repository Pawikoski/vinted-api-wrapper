from dataclasses import dataclass
from typing import Optional


@dataclass
class Pagination:
    current_page: int = 1
    per_page: Optional[int] = None
    time: Optional[int | float | str] = None
    total_entries: Optional[int] = None
    total_pages: int = 1


@dataclass
class VintedResponse:
    code: int
    pagination: Optional[Pagination]
