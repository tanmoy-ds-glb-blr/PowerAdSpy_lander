"""Offline checks for the allocated ISP CSV and shared browser/HTTP selection."""

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from urllib.parse import unquote, urlsplit

from helper import init


class ProxyInventoryTests(unittest.TestCase):
    def test_current_export_loads_all_allocations(self):
        inventory = init._load_brd_ip_map()
        self.assertTrue(init._BRD_CSV.endswith("ips-isp_proxy12026-12-03T07_34_01.168Z.csv"))
        self.assertEqual(sum(map(len, inventory.values())), 300)
        self.assertEqual(len(inventory), 48)
        self.assertEqual(len(inventory["us"]), 128)
        self.assertEqual(len(inventory["in"]), 5)

    def test_loader_handles_bom_header_spaces_duplicates_and_invalid_ips(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "ips.csv")
            path.write_text(
                "IP,geo location\n203.0.113.1,US\n203.0.113.1,us\n"
                "invalid,in\n203.0.113.2,IN\n203.0.113.3,\n",
                encoding="utf-8-sig",
            )
            with patch.object(init, "_BRD_CSV", str(path)):
                self.assertEqual(init._load_brd_ip_map(), {
                    "us": ["203.0.113.1"], "in": ["203.0.113.2"],
                })

    def test_loader_preserves_legacy_header_support(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "ips.csv")
            path.write_text("ip,Geolocation\n203.0.113.1,United States\n", encoding="utf-8")
            with patch.object(init, "_BRD_CSV", str(path)):
                self.assertEqual(init._load_brd_ip_map(), {"us": ["203.0.113.1"]})

    def test_country_matched_ip_is_used_in_gateway_username(self):
        with patch.object(init, "_BRD_IP_MAP", {"in": ["203.0.113.2"]}), patch.object(
            init, "_get_brd_credentials", return_value=("customer-zone-isp_proxy1", "p@ss:word")
        ):
            proxy = urlsplit(init._get_proxy_url(" IN "))
        self.assertEqual(proxy.hostname, "brd.superproxy.io")
        self.assertEqual(proxy.port, 44445)
        self.assertEqual(unquote(proxy.username), "customer-zone-isp_proxy1-ip-203.0.113.2")
        self.assertEqual(unquote(proxy.password), "p@ss:word")

    def test_unlisted_country_keeps_country_target_without_us_substitution(self):
        with patch.object(init, "_BRD_IP_MAP", {"us": ["203.0.113.1"]}), patch.object(
            init, "_get_brd_credentials", return_value=("customer-zone-isp_proxy1", "password")
        ):
            self.assertEqual(init._get_brd_username("ma"), "customer-zone-isp_proxy1-country-ma")

    def test_browser_and_requests_share_one_selected_ip(self):
        playwright = MagicMock()
        session = MagicMock()
        page = playwright.chromium.launch.return_value.new_context.return_value.new_page.return_value
        page.evaluate.return_value = "review-agent"
        with patch.object(init, "Config", return_value=SimpleNamespace(bright_proxies=True)), patch.object(
            init, "sync_playwright"
        ) as start, patch.object(init, "_resolve_chrome_paths", return_value=None), patch.object(
            init, "_get_brd_credentials", return_value=("customer-zone-isp_proxy1", "password")
        ), patch.object(init, "_BRD_IP_MAP", {"us": ["203.0.113.1", "203.0.113.2"]}), patch.object(
            init.random, "choice", return_value="203.0.113.2"
        ) as choose, patch.object(init.requests, "Session", return_value=session):
            start.return_value.start.return_value = playwright
            result = init.init_dc("us", headless=True, verify_egress=False)
        self.assertIsNotNone(result)
        browser_proxy = playwright.chromium.launch.call_args.kwargs["proxy"]
        http_proxy = urlsplit(session.proxies["https"])
        self.assertEqual(browser_proxy["username"], unquote(http_proxy.username))
        self.assertEqual(browser_proxy["username"], "customer-zone-isp_proxy1-ip-203.0.113.2")
        choose.assert_called_once()


if __name__ == "__main__":
    unittest.main()
