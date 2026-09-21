"""Covers the X API -> Read/Search Posts leg on its own: twitter_client.search_posts
against a mocked HTTP transport (no real network calls, no real credentials).
"""
import unittest
from unittest import mock

import httpx

from app.integrations import twitter_client

_RealAsyncClient = httpx.AsyncClient


def _mock_client_factory(handler):
    def factory(**kwargs):
        return _RealAsyncClient(transport=httpx.MockTransport(handler), timeout=kwargs.get("timeout"))

    return factory


class SearchPostsTest(unittest.IsolatedAsyncioTestCase):
    async def test_raises_clearly_when_bearer_token_missing(self):
        with mock.patch.object(twitter_client.settings, "x_bearer_token", None):
            with self.assertRaises(twitter_client.TwitterClientError) as ctx:
                await twitter_client.search_posts("email marketing")
        self.assertIn("X_BEARER_TOKEN", str(ctx.exception))

    async def test_returns_parsed_post_list_on_success(self):
        def handler(request: httpx.Request) -> httpx.Response:
            self.assertEqual(request.headers["authorization"], "Bearer dummy-token")
            self.assertIn("query=", str(request.url))
            return httpx.Response(
                200,
                json={
                    "data": [
                        {"id": "1", "text": "Looking for email marketing software", "author_id": "u1"},
                        {"id": "2", "text": "Another relevant post", "author_id": "u2"},
                    ]
                },
            )

        with mock.patch.object(twitter_client.settings, "x_bearer_token", "dummy-token"), mock.patch(
            "httpx.AsyncClient", _mock_client_factory(handler)
        ):
            posts = await twitter_client.search_posts("email marketing", max_results=20)

        self.assertEqual(len(posts), 2)
        self.assertEqual(posts[0]["id"], "1")

    async def test_empty_results_return_empty_list(self):
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json={"data": []})

        with mock.patch.object(twitter_client.settings, "x_bearer_token", "dummy-token"), mock.patch(
            "httpx.AsyncClient", _mock_client_factory(handler)
        ):
            posts = await twitter_client.search_posts("nonexistent topic xyz")

        self.assertEqual(posts, [])

    async def test_rate_limit_raises_typed_error_with_retry_after(self):
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(429, json={"title": "Too Many Requests"}, headers={"retry-after": "30"})

        with mock.patch.object(twitter_client.settings, "x_bearer_token", "dummy-token"), mock.patch(
            "httpx.AsyncClient", _mock_client_factory(handler)
        ):
            with self.assertRaises(twitter_client.TwitterRateLimitError) as ctx:
                await twitter_client.search_posts("email marketing")

        self.assertEqual(ctx.exception.retry_after_seconds, 30)

    async def test_dm_events_use_user_auth_and_return_messages(self):
        def handler(request: httpx.Request) -> httpx.Response:
            self.assertTrue(request.headers["authorization"].startswith("OAuth "))
            self.assertEqual(request.url.path, "/2/dm_events")
            return httpx.Response(
                200,
                json={"data": [{"id": "10", "sender_id": "u1", "text": "Hello"}]},
            )

        credentials = {
            "x_api_key": "key",
            "x_api_secret": "secret",
            "x_access_token": "token",
            "x_access_token_secret": "token-secret",
        }
        patches = [mock.patch.object(twitter_client.settings, name, value) for name, value in credentials.items()]
        for patcher in patches:
            patcher.start()
            self.addCleanup(patcher.stop)

        with mock.patch("httpx.AsyncClient", _mock_client_factory(handler)):
            events = await twitter_client.get_dm_events(max_results=20)

        self.assertEqual(events[0]["text"], "Hello")


if __name__ == "__main__":
    unittest.main()
