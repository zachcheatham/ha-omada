"""Tests for client paging. Run with: python -m unittest discover tests"""
import sys
import unittest

from pathlib import Path
from unittest.mock import patch

# Import the api package directly so that Home Assistant isn't required.
sys.path.insert(0, str(Path(__file__).parents[1] / "custom_components" / "omada"))

from api import clients as clients_module  # noqa: E402
from api.clients import Clients  # noqa: E402
from api.errors import OmadaApiException  # noqa: E402


def make_rows(count, start=0):
    return [{"mac": f"client-{i}"} for i in range(start, start + count)]


class FakeController:
    """Serves paged client responses and records each request."""

    def __init__(self, count, report_total=True, max_page_size=None, ignore_page=False):
        self.rows = make_rows(count)
        self.report_total = report_total
        self.max_page_size = max_page_size
        self.ignore_page = ignore_page
        self.pages = []

    async def request(self, method, end_point, params=None, json=None):
        self.pages.append(json["page"])
        size = min(json["pageSize"], self.max_page_size or json["pageSize"])
        start = 0 if self.ignore_page else (json["page"] - 1) * size
        response = {"data": self.rows[start:start + size]}
        if self.report_total:
            response["totalRows"] = len(self.rows)
        return response


class ClientPagingTest(unittest.IsolatedAsyncioTestCase):

    async def update(self, request):
        clients = Clients(request)
        clients.use_v6_openapi = True
        await clients.update()
        return clients

    async def test_loads_every_page(self):
        for report_total in (True, False):
            with self.subTest(report_total=report_total):
                controller = FakeController(250, report_total=report_total)
                clients = await self.update(controller.request)
                self.assertEqual(len(clients), 250)
                self.assertEqual(controller.pages, [1, 2, 3])

    async def test_exact_page_does_not_request_more_when_total_known(self):
        controller = FakeController(100)
        self.assertEqual(len(await self.update(controller.request)), 100)
        self.assertEqual(controller.pages, [1])

    async def test_stops_on_empty_page(self):
        controller = FakeController(200, report_total=False)
        self.assertEqual(len(await self.update(controller.request)), 200)
        self.assertEqual(controller.pages, [1, 2, 3])

    async def test_no_clients(self):
        controller = FakeController(0)
        self.assertEqual(len(await self.update(controller.request)), 0)
        self.assertEqual(controller.pages, [1])

    async def test_controller_caps_page_size(self):
        controller = FakeController(250, max_page_size=50)
        self.assertEqual(len(await self.update(controller.request)), 250)
        self.assertEqual(controller.pages, [1, 2, 3, 4, 5])

    async def test_stops_when_controller_ignores_page(self):
        for report_total in (True, False):
            with self.subTest(report_total=report_total):
                controller = FakeController(250, report_total=report_total, ignore_page=True)
                self.assertEqual(len(await self.update(controller.request)), 100)
                self.assertEqual(controller.pages, [1, 2])

    async def test_max_pages_backstop(self):
        controller = FakeController(1000, report_total=False)
        with patch.object(clients_module, "MAX_PAGES", 3), self.assertLogs(clients_module.LOGGER, "WARNING"):
            clients = await self.update(controller.request)
        self.assertEqual(len(clients), 300)
        self.assertEqual(controller.pages, [1, 2, 3])

    async def test_missing_data_raises_api_error(self):
        async def request(*args, **kwargs):
            return {}

        with self.assertRaises(OmadaApiException):
            await self.update(request)

    async def test_removes_clients_no_longer_returned(self):
        controller = FakeController(150)
        clients = await self.update(controller.request)
        controller.rows = make_rows(120)
        await clients.update()
        self.assertEqual(len(clients), 120)

    async def test_older_controllers_use_single_request(self):
        calls = []

        async def request(method, end_point, params=None, json=None):
            calls.append((method, json))
            return {"data": make_rows(150)}

        clients = Clients(request)
        await clients.update()
        self.assertEqual(len(clients), 150)
        self.assertEqual(calls, [("GET", None)])


if __name__ == "__main__":
    unittest.main()
