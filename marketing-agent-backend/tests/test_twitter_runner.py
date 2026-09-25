import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from app.agents.twitter_runner import TwitterAgentRunner
from app.agents.twitter_mention_analyzer import MentionAnalysis


class TwitterAgentRunnerTest(unittest.IsolatedAsyncioTestCase):
    def test_classifies_replies_as_comments(self):
        runner = TwitterAgentRunner()
        runner._website_id = 3

        activity = runner._mention_activity(
            {
                "id": "101",
                "author_id": "contact",
                "author_username": "customer",
                "text": "A reply",
                "referenced_tweets": [{"type": "replied_to", "id": "90"}],
            }
        )

        self.assertEqual(activity["activity_type"], "comment")
        self.assertEqual(activity["event_id"], "post:101")
        self.assertEqual(activity["author_username"], "customer")

    def test_ignores_outbound_direct_messages(self):
        runner = TwitterAgentRunner()
        runner._website_id = 3
        runner._account_id = "owner"

        activity = runner._dm_activity(
            {"id": "200", "sender_id": "owner", "text": "Our message"}
        )

        self.assertEqual(activity["event_id"], "")

    def test_mixed_enrichment_rows_compile_as_one_insert(self):
        from sqlalchemy.dialects import postgresql
        from sqlalchemy.dialects.postgresql import insert

        from app.models import TwitterActivity

        runner = TwitterAgentRunner()
        runner._website_id = 3
        runner._account_id = "owner"
        tracked = runner._mention_activity({"id": "1", "text": "AWB 79034111647?"})
        tracked.update({"tracking_status": "In Transit", "tracking_json": {"status": "x"}})
        untracked = runner._dm_activity({"id": "2", "sender_id": "customer", "text": "hi"})

        insert(TwitterActivity).values([tracked, untracked]).compile(
            dialect=postgresql.dialect()
        )

    async def test_poll_reads_and_stores_without_sending(self):
        runner = TwitterAgentRunner()
        runner._website_id = 3
        runner._account_id = "owner"
        db = MagicMock()
        existing_result = MagicMock()
        existing_result.scalars.return_value = []
        insert_result = MagicMock(rowcount=2)
        db.execute.side_effect = [existing_result, insert_result]

        with patch(
            "app.agents.twitter_runner.twitter_client.get_dm_events",
            AsyncMock(return_value=[{"id": "10", "sender_id": "contact", "text": "Hello"}]),
        ), patch(
            "app.agents.twitter_runner.twitter_client.get_user_mentions",
            AsyncMock(return_value=[{"id": "11", "author_id": "u1", "text": "@owner hi"}]),
        ), patch(
            "app.agents.twitter_runner.analyze_mention",
            AsyncMock(
                return_value=MentionAnalysis(
                    intent="other", confidence=0.8, awb_number=None, courier=None
                )
            ),
        ), patch("app.agents.twitter_runner.SessionLocal", return_value=db):
            await runner._poll_once()

        self.assertEqual(db.execute.call_count, 2)
        db.commit.assert_called_once()
        self.assertEqual(runner.status()["items_stored"], 2)
        self.assertEqual(runner.status()["mode"], "read_only")

    async def test_poll_stores_reply_without_text_mention_once(self):
        runner = TwitterAgentRunner()
        runner._website_id = 3
        runner._account_id = "owner"
        runner._username = "shop"
        reply = {
            "id": "101",
            "author_id": "customer",
            "author_username": "buyer",
            "text": "AWB 79034111647 is delayed",
            "in_reply_to_user_id": "owner",
            "referenced_tweets": [{"type": "replied_to", "id": "90"}],
        }
        db = MagicMock()
        db.execute.side_effect = [MagicMock(), MagicMock(rowcount=1)]
        db.execute.return_value.scalars.return_value = []
        analysis = MentionAnalysis(
            intent="delivery_complaint", confidence=0.92,
            awb_number="79034111647", courier=None,
        )

        with patch(
            "app.agents.twitter_runner.twitter_client.get_dm_events", AsyncMock(return_value=[])
        ), patch(
            "app.agents.twitter_runner.twitter_client.get_user_mentions", AsyncMock(return_value=[reply])
        ), patch(
            "app.agents.twitter_runner.twitter_client.get_replies_to_user", AsyncMock(return_value=[reply])
        ) as get_replies, patch(
            "app.agents.twitter_runner.analyze_mention", AsyncMock(return_value=analysis)
        ), patch(
            "app.agents.twitter_runner.shipment_tracking_client.track",
            AsyncMock(return_value={"courier": "Blue Dart", "status": "In Transit"}),
        ), patch(
            "app.agents.twitter_runner.shipment_tracking_client.status_from_payload",
            return_value="In Transit",
        ), patch("app.agents.twitter_runner.SessionLocal", return_value=db), patch(
            "app.agents.twitter_runner.insert"
        ) as insert:
            await runner._poll_once()

        get_replies.assert_awaited_once_with("shop", max_results=100)
        stored = insert.return_value.values.call_args.args[0]
        self.assertEqual(len(stored), 1)
        self.assertEqual(stored[0]["activity_type"], "comment")
        self.assertEqual(stored[0]["awb_number"], "79034111647")
        self.assertEqual(stored[0]["tracking_status"], "In Transit")


if __name__ == "__main__":
    unittest.main()
