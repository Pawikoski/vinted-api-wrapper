import asyncio
import inspect
import threading
import unittest
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlsplit

from vinted import AsyncVinted
from vinted.exceptions import HTTPError, InvalidResponseError
from vinted.vinted import Vinted


def page(number, *ids):
    return {
        "items": [{"title": f"Hat {i}", "url": f"/items/{i}"} for i in ids],
        "pagination": {"current_page": number, "total_pages": 2, "time": 103},
    }


class AsyncClientTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.transport = Mock(origin="https://www.vinted.pl")

    async def test_one_worker_for_creation_reads_and_close(self):
        threads = []

        def observe():
            threads.append(threading.get_ident())

        def session():
            observe()
            return Mock(close=observe)

        def fetch(url):
            observe()
            return page(1, 41)

        with (
            patch("vinted.transport.requests.Session", side_effect=session),
            patch("vinted.transport.GuestTransport.json", side_effect=fetch),
        ):
            async with AsyncVinted() as client:
                results = await asyncio.gather(client.search(query="hats"), client.search())
                self.assertEqual([result.items[0].id for result in results], [41, 41])
            await client.aclose()
        self.assertEqual(len(threads), 4)
        self.assertEqual(len(set(threads)), 1)
        self.assertNotEqual(threads[0], threading.get_ident())
        with self.assertRaises(RuntimeError):
            await client.search()

    async def test_lazy_items_and_server_paging(self):
        self.transport.json.side_effect = [page(1, 3, 4), page(2, 4, 5)]
        async with AsyncVinted(transport=self.transport) as client:
            items = client.iter_items(max_pages=2, query="hats", brand_ids=[1, 2])
            self.transport.json.assert_not_called()
            self.assertEqual((await anext(items)).id, 3)
            self.assertEqual((await anext(items)).id, 4)
            self.transport.json.assert_called_once()
            self.assertEqual([item.id async for item in items], [5])
            params = parse_qs(urlsplit(self.transport.json.call_args.args[0]).query)
            self.assertEqual(params["page"], ["2"])
            self.assertEqual(params["time"], ["103"])
            self.assertEqual(params["search_text"], ["hats"])
            self.assertEqual(params["attribute_ids[brand]"], ["1,2"])
        self.transport.close.assert_called_once()

    async def test_page_limit_and_errors(self):
        self.transport.json.return_value = page(1, 6)
        async with AsyncVinted(transport=self.transport) as client:
            self.assertEqual([p.items[0].id async for p in client.iter_pages()], [6])
            self.transport.json.assert_called_once()
            with self.assertRaises(ValueError):
                await anext(client.iter_items(max_pages=0))
            with self.assertRaises(InvalidResponseError):
                async for _ in client.iter_pages(max_pages=2):
                    pass
            self.transport.json.side_effect = HTTPError("Unavailable", status=503)
            with self.assertRaises(HTTPError) as raised:
                await client.search()
            self.assertEqual(raised.exception.status, 503)

    async def test_secondary_endpoints_and_context_exception(self):
        self.transport.json.return_value = {"user": {"id": 8}}
        self.transport.get.return_value.content = (
            b'<div data-testid="profile-location-info--content">Paris</div>'
        )
        with self.assertRaisesRegex(ValueError, "example"):
            async with AsyncVinted(transport=self.transport) as client:
                self.assertEqual((await client.user_info(8, localize=True)).user.id, 8)
                self.assertEqual(await client.profile_location(8), "Paris")
                raise ValueError("example")
        self.transport.close.assert_called_once()

    async def test_cancellation_keeps_close_behind_active_request(self):
        started = asyncio.Event()
        release = threading.Event()
        loop = asyncio.get_running_loop()

        def slow_request(url):
            loop.call_soon_threadsafe(started.set)
            if not release.wait(5):
                raise AssertionError("The event loop did not release the request.")
            return page(1)

        self.transport.json.side_effect = slow_request
        client = AsyncVinted(transport=self.transport)
        task = asyncio.create_task(client.search())
        try:
            await asyncio.wait_for(started.wait(), timeout=2)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
            closing = asyncio.create_task(client.aclose())
            await asyncio.sleep(0)
            self.transport.close.assert_not_called()
            closing.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await closing
        finally:
            release.set()
            await asyncio.gather(client.aclose(), client.aclose())
        self.transport.close.assert_called_once()

    def test_public_read_operations_match_sync_client(self):
        for name, method in inspect.getmembers(Vinted, inspect.isfunction):
            if name.startswith("_") or name == "close":
                continue
            with self.subTest(method=name):
                wrapper = getattr(AsyncVinted, name)
                self.assertEqual(inspect.signature(wrapper), inspect.signature(method))
                if inspect.isgeneratorfunction(method):
                    self.assertTrue(inspect.isasyncgenfunction(wrapper))
                else:
                    self.assertTrue(inspect.iscoroutinefunction(wrapper))
