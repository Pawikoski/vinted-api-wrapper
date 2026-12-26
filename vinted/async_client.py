"""Async access to the public client, with one worker per HTTP session."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Callable, Coroutine, Iterator
from concurrent.futures import ThreadPoolExecutor
from functools import partial, wraps
from typing import Any, Concatenate, ParamSpec, TypeVar

from .catalog import validate_domain
from .models.other import Domain
from .transport import GuestTransport
from .vinted import Vinted

_P = ParamSpec("_P")
_T = TypeVar("_T")


def _request(
    method: Callable[Concatenate[Vinted, _P], _T],
) -> Callable[Concatenate[AsyncVinted, _P], Coroutine[Any, Any, _T]]:
    @wraps(method)
    async def call(self: AsyncVinted, /, *args: _P.args, **kwargs: _P.kwargs) -> _T:
        return await self._submit(lambda: method(self._client(), *args, **kwargs))

    return call


def _iterate(
    method: Callable[Concatenate[Vinted, _P], Iterator[_T]],
) -> Callable[Concatenate[AsyncVinted, _P], AsyncIterator[_T]]:
    @wraps(method)
    async def iterate(
        self: AsyncVinted, /, *args: _P.args, **kwargs: _P.kwargs
    ) -> AsyncIterator[_T]:
        rows = await self._submit(lambda: method(self._client(), *args, **kwargs))
        # StopIteration cannot cross an asyncio Future. Neither iterator yields None.
        while (row := await self._submit(lambda: next(rows, None))) is not None:
            yield row

    return iterate


class AsyncVinted:
    """Await individual reads or use async for with iter_pages and iter_items.

    Requests on one client run in order. Cancelling an await cannot interrupt
    an HTTP request already running. Closing waits for it before releasing the
    session. Use async with or await aclose() when finished.
    """

    def __init__(
        self,
        domain: Domain = "pl",
        language: str = "en-US",
        proxy: str | None = None,
        *,
        timeout: float | tuple[float, float] = (5, 20),
        transport: GuestTransport | None = None,
    ):
        self.domain = validate_domain(domain)
        self._create = partial(
            Vinted, domain, language, proxy, timeout=timeout, transport=transport
        )
        self._sync: Vinted | None = None
        self._worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="vinted")
        self._closing: asyncio.Future[None] | None = None

    def _client(self) -> Vinted:
        # Construct, use and close the HTTP session on the same thread.
        if self._sync is None:
            self._sync = self._create()
        return self._sync

    def _submit(self, operation: Callable[[], _T]) -> asyncio.Future[_T]:
        if self._closing is not None:
            raise RuntimeError("The Vinted client is closed.")
        return asyncio.get_running_loop().run_in_executor(self._worker, operation)

    async def __aenter__(self) -> AsyncVinted:
        try:
            await self._submit(self._client)
        except BaseException:
            await self.aclose()
            raise
        return self

    async def __aexit__(self, *exc) -> None:
        await self.aclose()

    def _close(self) -> None:
        if self._sync is not None:
            self._sync.close()

    async def aclose(self) -> None:
        """Finish queued work and close once, even if a waiter is cancelled."""
        if self._closing is None:
            self._closing = self._submit(self._close)
            self._worker.shutdown(wait=False)
        await asyncio.shield(self._closing)

    search = _request(Vinted.search)
    iter_pages = _iterate(Vinted.iter_pages)
    iter_items = _iterate(Vinted.iter_items)
    component = _request(Vinted.component)
    item_details = _request(Vinted.item_details)
    item_info = _request(Vinted.item_info)
    item_state = _request(Vinted.item_state)
    fetch_offer_description = _request(Vinted.fetch_offer_description)
    seller_id = _request(Vinted.seller_id)
    profile_location = _request(Vinted.profile_location)
    search_users = _request(Vinted.search_users)
    user_info = _request(Vinted.user_info)
    member_items = _request(Vinted.member_items)
    user_items = _request(Vinted.user_items)
    user_feedbacks = _request(Vinted.user_feedbacks)
    user_feedbacks_summary = _request(Vinted.user_feedbacks_summary)
    search_suggestions = _request(Vinted.search_suggestions)
    catalog_filters = _request(Vinted.catalog_filters)
    catalogs_list = _request(Vinted.catalogs_list)
    update_proxy = _request(Vinted.update_proxy)
    set_log_level = _request(Vinted.set_log_level)
