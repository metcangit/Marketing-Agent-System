"""Read-only X monitor that stores new DMs, comments, and mentions."""

import asyncio
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.agents.twitter_mention_analyzer import analyze_mention
from app.db import SessionLocal
from app.integrations import shipment_tracking_client, twitter_client
from app.models import TwitterActivity

# X currently allows 15 DM-event reads per 15-minute window. Keep enough
# headroom for manual checks and avoid pinning the integration at zero remaining.
POLL_INTERVAL_SECONDS = 65

# A multi-row INSERT needs every row to carry the same keys, so rows start with
# every analysis/tracking column set and enrichment only overwrites them.
_ANALYSIS_DEFAULTS = {
    "intent": None,
    "intent_confidence": None,
    "awb_number": None,
    "courier": None,
    "tracking_status": None,
    "tracking_json": None,
    "tracking_error": None,
    "analyzed_at": None,
}


class TwitterAgentRunner:
    def __init__(self) -> None:
        self._task: asyncio.Task | None = None
        self._lock = asyncio.Lock()
        self._website_id: int | None = None
        self._account_id: str | None = None
        self._username: str | None = None
        self._started_at: datetime | None = None
        self._last_polled_at: datetime | None = None
        self._last_error: str | None = None
        self._items_stored = 0

    def status(self) -> dict:
        running = self._task is not None and not self._task.done()
        return {
            "running": running,
            "website_id": self._website_id if running else None,
            "username": self._username,
            "started_at": self._iso(self._started_at),
            "last_polled_at": self._iso(self._last_polled_at),
            "last_error": self._last_error,
            "items_stored": self._items_stored,
            "poll_interval_seconds": POLL_INTERVAL_SECONDS,
            "mode": "read_only",
        }

    async def start(self, website_id: int) -> dict:
        async with self._lock:
            if self._task is not None and not self._task.done():
                if self._website_id == website_id:
                    return self.status()
                raise RuntimeError(
                    f"The X monitor is already running for website {self._website_id}. Stop it before starting another."
                )

            user = await twitter_client.get_authenticated_user()
            if not user.get("id"):
                raise RuntimeError("X did not return an account ID for the configured credentials.")

            self._website_id = website_id
            self._account_id = str(user["id"])
            self._username = user.get("username")
            self._started_at = datetime.now(timezone.utc)
            self._last_polled_at = None
            self._last_error = None
            self._items_stored = 0
            await self._poll_once()
            self._task = asyncio.create_task(self._run(), name="twitter-read-monitor")
            return self.status()

    async def stop(self) -> dict:
        async with self._lock:
            task = self._task
            self._task = None
            if task is not None and not task.done():
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
            return self.status()

    async def _run(self) -> None:
        try:
            while True:
                await asyncio.sleep(POLL_INTERVAL_SECONDS)
                try:
                    await self._poll_once()
                except Exception as exc:
                    # Keep the monitor alive and surface the failure in status()
                    # rather than letting the task die silently.
                    self._last_polled_at = datetime.now(timezone.utc)
                    self._last_error = f"Poll failed: {exc.__class__.__name__}: {exc}"
        except asyncio.CancelledError:
            raise

    async def _poll_once(self) -> None:
        errors: list[str] = []
        activities: list[dict] = []

        try:
            dm_events = await twitter_client.get_dm_events(max_results=100)
            activities.extend(self._dm_activity(event) for event in dm_events)
        except twitter_client.TwitterClientError as exc:
            errors.append(f"DMs: {exc}")

        try:
            mentions = await twitter_client.get_user_mentions(self._account_id or "", max_results=100)
            activities.extend(self._mention_activity(post) for post in mentions)
        except twitter_client.TwitterClientError as exc:
            errors.append(f"Mentions: {exc}")

        if self._username:
            try:
                replies = await twitter_client.get_replies_to_user(self._username, max_results=100)
                activities.extend(
                    self._mention_activity(post)
                    for post in replies
                    if post.get("in_reply_to_user_id") == self._account_id
                )
            except twitter_client.TwitterClientError as exc:
                errors.append(f"Comments: {exc}")

        valid = list({
            activity["event_id"]: activity
            for activity in activities
            if activity["event_id"] and activity["text"]
        }.values())
        if valid and self._website_id is not None:
            db = SessionLocal()
            try:
                event_ids = [activity["event_id"] for activity in valid]
                existing = set(
                    db.execute(
                        select(TwitterActivity.event_id).where(
                            TwitterActivity.website_id == self._website_id,
                            TwitterActivity.event_id.in_(event_ids),
                        )
                    ).scalars()
                )
                new_activities = [
                    activity for activity in valid if activity["event_id"] not in existing
                ]
                for activity in new_activities:
                    if activity["activity_type"] in {"mention", "comment", "dm"}:
                        await self._enrich_mention(activity)

                if not new_activities:
                    self._last_polled_at = datetime.now(timezone.utc)
                    self._last_error = " | ".join(errors) if errors else None
                    return

                statement = insert(TwitterActivity).values(new_activities)
                statement = statement.on_conflict_do_nothing(
                    constraint="uq_twitter_activities_website_event"
                )
                result = db.execute(statement)
                db.commit()
                self._items_stored += result.rowcount or 0
            except Exception:
                db.rollback()
                raise
            finally:
                db.close()

        self._last_polled_at = datetime.now(timezone.utc)
        self._last_error = " | ".join(errors) if errors else None

    async def _enrich_mention(self, activity: dict) -> None:
        analysis = await analyze_mention(activity["text"])
        activity.update(
            {
                "intent": analysis.intent,
                "intent_confidence": analysis.confidence,
                "awb_number": analysis.awb_number,
                "courier": analysis.courier,
                "analyzed_at": datetime.now(timezone.utc),
            }
        )
        if not analysis.awb_number:
            return
        try:
            payload = await shipment_tracking_client.track(analysis.awb_number)
            activity["tracking_json"] = payload
            activity["tracking_status"] = shipment_tracking_client.status_from_payload(payload)
            activity["courier"] = payload.get("courier") or analysis.courier
        except shipment_tracking_client.ShipmentTrackingError as exc:
            activity["tracking_error"] = str(exc)

    def _dm_activity(self, event: dict) -> dict:
        sender_id = str(event.get("sender_id") or "")
        event_id = str(event.get("id") or "")
        is_inbound = bool(sender_id and sender_id != self._account_id)
        return {
            "website_id": self._website_id,
            "event_id": f"dm:{event_id}" if event_id and is_inbound else "",
            "activity_type": "dm",
            "author_id": sender_id or None,
            "author_username": None,
            "text": (event.get("text") or "").strip(),
            "status": "stored",
            "occurred_at": self._parse_datetime(event.get("created_at")),
            **_ANALYSIS_DEFAULTS,
        }

    def _mention_activity(self, post: dict) -> dict:
        references = post.get("referenced_tweets") or []
        post_id = str(post.get("id") or "")
        activity_type = (
            "comment" if any(ref.get("type") == "replied_to" for ref in references) else "mention"
        )
        return {
            "website_id": self._website_id,
            "event_id": f"post:{post_id}" if post_id else "",
            "activity_type": activity_type,
            "author_id": post.get("author_id"),
            "author_username": post.get("author_username"),
            "text": (post.get("text") or "").strip(),
            "status": "stored",
            "occurred_at": self._parse_datetime(post.get("created_at")),
            **_ANALYSIS_DEFAULTS,
        }

    @staticmethod
    def _parse_datetime(value: str | None) -> datetime | None:
        if not value:
            return None
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None

    @staticmethod
    def _iso(value: datetime | None) -> str | None:
        return value.isoformat() if value else None


twitter_agent_runner = TwitterAgentRunner()
