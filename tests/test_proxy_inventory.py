"""Offline checks for country-based Bright Data routing."""

import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from urllib.parse import unquote, urlsplit

from helper import init


class ProxyInventoryTests(unittest.TestCase):
    def test_country_route_is_used_in_gateway_username(self):
        with patch.object(
            init, "_get_brd_credentials", return_value=("customer-zone-isp_proxy1", "p@ss:word")
        ):
            proxy = urlsplit(init._get_proxy_url(" IN "))
        self.assertEqual(proxy.hostname, "brd.superproxy.io")
        self.assertEqual(proxy.port, 44445)
        self.assertEqual(unquote(proxy.username), "customer-zone-isp_proxy1-country-in")
        self.assertEqual(unquote(proxy.password), "p@ss:word")

    def test_unlisted_country_keeps_country_target_without_us_substitution(self):
        with patch.object(init, "_get_brd_credentials", return_value=("customer-zone-isp_proxy1", "password")):
            self.assertEqual(init._get_brd_username("ma"), "customer-zone-isp_proxy1-country-ma")

    def test_browser_and_requests_share_one_country_route(self):
        playwright = MagicMock()
        session = MagicMock()
        page = playwright.chromium.launch.return_value.new_context.return_value.new_page.return_value
        page.evaluate.return_value = "review-agent"
        with patch.object(init, "Config", return_value=SimpleNamespace(bright_proxies=True)), patch.object(
            init, "sync_playwright"
        ) as start, patch.object(init, "_resolve_chrome_paths", return_value=None), patch.object(
            init, "_get_brd_credentials", return_value=("customer-zone-isp_proxy1", "password")
        ), patch.object(init.requests, "Session", return_value=session):
            start.return_value.start.return_value = playwright
            result = init.init_dc("us", headless=True, verify_egress=False)
        self.assertIsNotNone(result)
        browser_proxy = playwright.chromium.launch.call_args.kwargs["proxy"]
        http_proxy = urlsplit(session.proxies["https"])
        self.assertEqual(browser_proxy["username"], unquote(http_proxy.username))
        self.assertEqual(browser_proxy["username"], "customer-zone-isp_proxy1-country-us")


if __name__ == "__main__":
    unittest.main()
