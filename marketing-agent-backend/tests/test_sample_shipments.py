import unittest
from unittest.mock import MagicMock, patch

import httpx
from fastapi import HTTPException

from app.agents.twitter_mention_analyzer import MentionAnalysis, analyze_mention
from app.agents.twitter_runner import TwitterAgentRunner
from app.integrations import shipment_tracking_client
from app.integrations.sample_shipments import get_shipment
from app.routers.shipments import shipment_by_awb
from app.routers.twitter_posts import refresh_twitter_activity_tracking


class SampleShipmentApiTest(unittest.TestCase):
    def test_known_awb_returns_full_shipment(self):
        shipment = shipment_by_awb("79034111122")
        self.assertEqual(shipment["status"], "In transit")
        self.assertEqual(shipment["courier"], "Blue Dart")
        self.assertGreater(len(shipment["events"]), 0)

    def test_unknown_awb_returns_404(self):
        with self.assertRaises(HTTPException) as raised:
            shipment_by_awb("79034111999")
        self.assertEqual(raised.exception.status_code, 404)

    def test_invalid_awb_returns_400(self):
        with self.assertRaises(HTTPException) as raised:
            shipment_by_awb("../secrets")
        self.assertEqual(raised.exception.status_code, 400)

    def test_dataset_has_eight_unique_waybills(self):
        from app.integrations.sample_shipments import DATA_PATH
        import json

        shipments = json.loads(DATA_PATH.read_text(encoding="utf-8"))
        self.assertEqual(len(shipments), 8)
        self.assertEqual(len({item["awb_number"] for item in shipments}), 8)
        self.assertIsNone(get_shipment("79034111999"))


class SampleShipmentIntegrationTest(unittest.IsolatedAsyncioTestCase):
    async def test_client_calls_local_api(self):
        async def handler(request: httpx.Request) -> httpx.Response:
            self.assertEqual(request.url.path, "/api/shipments/79034111122")
            return httpx.Response(200, json=shipment_by_awb("79034111122"))

        real_client = httpx.AsyncClient

        def client_factory(**kwargs):
            return real_client(transport=httpx.MockTransport(handler), timeout=kwargs.get("timeout"))

        with patch.object(shipment_tracking_client.settings, "shipment_tracking_api_url", None), patch(
            "app.integrations.shipment_tracking_client.httpx.AsyncClient", side_effect=client_factory
        ):
            result = await shipment_tracking_client.track("79034111122")

        self.assertEqual(result["status"], "In transit")

    async def test_mention_enrichment_stores_tracking_payload(self):
        runner = TwitterAgentRunner()
        activity = {"text": "@business where is my Blue Dart AWB 79034111122?"}
        analysis = MentionAnalysis(
            intent="shipment_tracking", confidence=0.96,
            awb_number="79034111122", courier="bluedart",
        )
        with patch("app.agents.twitter_runner.analyze_mention", return_value=analysis), patch(
            "app.agents.twitter_runner.shipment_tracking_client.track",
            return_value=shipment_by_awb("79034111122"),
        ):
            await runner._enrich_mention(activity)

        self.assertEqual(activity["intent"], "shipment_tracking")
        self.assertEqual(activity["awb_number"], "79034111122")
        self.assertEqual(activity["courier"], "Blue Dart")
        self.assertEqual(activity["tracking_status"], "In transit")
        self.assertEqual(activity["tracking_json"]["destination"], "Pune, Maharashtra")

    async def test_llm_cannot_invent_an_awb(self):
        from app.agents import twitter_mention_analyzer

        async def fake_parse(**kwargs):
            return MentionAnalysis(
                intent="shipment_tracking", confidence=0.8,
                awb_number="79034111122", courier="bluedart",
            ), None

        with patch.object(twitter_mention_analyzer.llm_client, "parse", side_effect=fake_parse):
            result = await analyze_mention("Please check my delivery")
        self.assertIsNone(result.awb_number)

    async def test_refresh_clears_stale_tracking_error(self):
        from types import SimpleNamespace

        activity = SimpleNamespace(
            id=29, website_id=3, activity_type="mention", awb_number="79034111041",
            courier=None, tracking_error="AWB not found in shipment records.",
            tracking_json=None, tracking_status=None,
        )
        db = MagicMock()
        db.get.return_value = activity
        with patch(
            "app.routers.twitter_posts.shipment_tracking_client.track",
            return_value=shipment_by_awb("79034111041"),
        ):
            result = await refresh_twitter_activity_tracking(3, 29, db)

        self.assertEqual(result.tracking_status, "Delivered")
        self.assertEqual(result.tracking_json["data_source"], "sample")
        self.assertIsNone(result.tracking_error)
        db.commit.assert_called_once()


if __name__ == "__main__":
    unittest.main()
