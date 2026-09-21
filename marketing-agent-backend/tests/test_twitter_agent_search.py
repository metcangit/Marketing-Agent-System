"""Covers TwitterAgent's search_posts pipeline end to end (minus the real X
API and real LLM calls, which are mocked at their module boundary):

    X API -> Read/Search Posts -> AI Analysis -> Store/Log Result

Uses an in-memory SQLite database (only the twitter_posts table - the rest
of the schema uses Postgres-only JSONB and isn't needed here) instead of the
real Postgres database, so these tests don't require any infrastructure.
"""
import unittest
from unittest.mock import AsyncMock, patch

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.agents import twitter_agent as agent_module
from app.agents.twitter_agent import PostRelevance, TwitterAgent
from app.integrations import twitter_client
from app.models import TwitterPost


def _make_test_session_factory() -> sessionmaker:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TwitterPost.metadata.create_all(bind=engine, tables=[TwitterPost.__table__])
    return sessionmaker(bind=engine, autocommit=False, autoflush=False)


def _relevance(is_relevant: bool, reason: str = "because", confidence: float = 0.9) -> PostRelevance:
    return PostRelevance(is_relevant=is_relevant, reason=reason, confidence=confidence)


class TwitterAgentSearchPostsTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.TestSessionLocal = _make_test_session_factory()
        self._session_patch = patch.object(agent_module, "SessionLocal", self.TestSessionLocal)
        self._session_patch.start()
        self.agent = TwitterAgent()

    def tearDown(self) -> None:
        self._session_patch.stop()

    def _stored_posts(self) -> list[TwitterPost]:
        db = self.TestSessionLocal()
        try:
            return list(db.execute(select(TwitterPost)).scalars())
        finally:
            db.close()

    # -- input validation -------------------------------------------------

    async def test_missing_website_id_raises(self):
        with self.assertRaises(ValueError):
            await self.agent.run({"action": "search_posts", "keywords": ["email marketing"]})

    async def test_missing_keywords_raises(self):
        with self.assertRaises(ValueError):
            await self.agent.run({"action": "search_posts", "website_id": 1})

    # -- happy path: search -> analyze -> store ---------------------------

    async def test_relevant_and_irrelevant_posts_are_analyzed_and_stored(self):
        posts = [
            {"id": "1", "text": "Looking for a good email marketing tool", "author_id": "u1",
             "created_at": "2026-01-01T00:00:00.000Z"},
            {"id": "2", "text": "Just had lunch, great day!", "author_id": "u2",
             "created_at": "2026-01-01T01:00:00.000Z"},
        ]
        verdicts = [
            _relevance(True, "Explicitly asking about email marketing tools."),
            _relevance(False, "Unrelated personal post."),
        ]

        with patch.object(twitter_client, "search_posts", AsyncMock(return_value=posts)), patch.object(
            agent_module.llm_client, "parse", AsyncMock(side_effect=[(v, (0, 0)) for v in verdicts])
        ):
            result = await self.agent.run(
                {
                    "action": "search_posts",
                    "website_id": 42,
                    "keywords": ["email marketing"],
                    "topic": "email marketing software for small businesses",
                }
            )

        self.assertEqual(result["posts_found"], 2)
        self.assertEqual(result["posts_processed"], 2)
        self.assertEqual(result["posts_skipped_duplicate"], 0)
        self.assertEqual(result["issues"], [])
        self.assertEqual([p["is_relevant"] for p in result["posts"]], [True, False])

        stored = self._stored_posts()
        self.assertEqual(len(stored), 2)
        self.assertEqual({row.post_id for row in stored}, {"1", "2"})
        self.assertTrue(any(row.is_relevant for row in stored))
        self.assertTrue(any(not row.is_relevant for row in stored))

    # -- deduplication ------------------------------------------------------

    async def test_already_processed_post_is_skipped_and_not_reanalyzed(self):
        db = self.TestSessionLocal()
        try:
            db.add(
                TwitterPost(
                    website_id=42, post_id="1", text="already seen", is_relevant=True,
                    relevance_reason="seen before", relevance_confidence=0.9,
                )
            )
            db.commit()
        finally:
            db.close()

        posts = [
            {"id": "1", "text": "Looking for a good email marketing tool", "author_id": "u1"},
            {"id": "2", "text": "Another post about marketing automation", "author_id": "u2"},
        ]

        with patch.object(twitter_client, "search_posts", AsyncMock(return_value=posts)), patch.object(
            agent_module.llm_client, "parse", AsyncMock(return_value=(_relevance(True), (0, 0)))
        ) as mock_parse:
            result = await self.agent.run(
                {"action": "search_posts", "website_id": 42, "keywords": ["marketing automation"]}
            )

        self.assertEqual(result["posts_found"], 2)
        self.assertEqual(result["posts_skipped_duplicate"], 1)
        self.assertEqual(result["posts_processed"], 1)
        mock_parse.assert_called_once()  # only the new post ("2") reached the LLM

        stored = self._stored_posts()
        self.assertEqual(len(stored), 2)  # the pre-seeded row plus the one new row

    async def test_rerunning_the_same_search_processes_nothing_new(self):
        posts = [{"id": "1", "text": "Looking for a good email marketing tool", "author_id": "u1"}]

        with patch.object(twitter_client, "search_posts", AsyncMock(return_value=posts)), patch.object(
            agent_module.llm_client, "parse", AsyncMock(return_value=(_relevance(True), (0, 0)))
        ) as mock_parse:
            await self.agent.run(
                {"action": "search_posts", "website_id": 7, "keywords": ["email marketing"]}
            )
            second_result = await self.agent.run(
                {"action": "search_posts", "website_id": 7, "keywords": ["email marketing"]}
            )

        self.assertEqual(mock_parse.call_count, 1)  # second run never re-analyzed post "1"
        self.assertEqual(second_result["posts_processed"], 0)
        self.assertEqual(second_result["posts_skipped_duplicate"], 1)

    # -- error handling: X API failures degrade to an issue, not a crash ---

    async def test_search_api_failure_becomes_an_issue(self):
        with patch.object(
            twitter_client, "search_posts", AsyncMock(side_effect=twitter_client.TwitterClientError("boom"))
        ):
            result = await self.agent.run(
                {"action": "search_posts", "website_id": 42, "keywords": ["marketing"]}
            )

        self.assertEqual(result["posts_found"], 0)
        self.assertEqual(result["posts"], [])
        self.assertEqual(result["issues"][0]["type"], "x_search_unavailable")

    async def test_relevance_analysis_failure_is_skipped_not_fatal(self):
        posts = [{"id": "1", "text": "some post", "author_id": "u1"}]

        with patch.object(twitter_client, "search_posts", AsyncMock(return_value=posts)), patch.object(
            agent_module.llm_client, "parse", AsyncMock(side_effect=RuntimeError("LLM unavailable"))
        ):
            result = await self.agent.run(
                {"action": "search_posts", "website_id": 42, "keywords": ["marketing"]}
            )

        self.assertEqual(result["posts_processed"], 0)
        self.assertEqual(result["issues"][0]["type"], "x_relevance_analysis_failed")
        self.assertEqual(self._stored_posts(), [])

    # -- query building -----------------------------------------------------

    def test_build_search_query_quotes_multi_word_keywords_and_excludes_retweets(self):
        query = self.agent._build_search_query(["email marketing", "saas"])
        self.assertEqual(query, '("email marketing" OR saas) -is:retweet')


if __name__ == "__main__":
    unittest.main()
