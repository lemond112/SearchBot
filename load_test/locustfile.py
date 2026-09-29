import itertools
import os
import random

from locust import HttpUser, constant_pacing, tag, task

# Monotonically increasing ID counter for realistic update_id tracking
_update_id_seq = itertools.count(1_000_000)

SAMPLE_QUERIES = [
    # Single-word queries
    "python",
    "asyncio",
    "docker",
    "алгоритм",
    "fastapi",
    # Multi-word technical queries
    "postgresql connection pool",
    "aiogram webhook architecture",
    "locust load testing 100 rps",
    "distributed systems consensus raft",
    "паттерны проектирования микросервисы",
    "конкурентность и многопоточность python",
    "github rest api v3 rate limit",
    "wikipedia api search sandbox",
    "stackoverflow search accepted answer",
    "httpx connection timeout retry policy",
]

PROVIDERS = ["Wikipedia", "GitHub", "StackOverflow"]
ACTIONS = ["inc", "dec"]


def make_telegram_message_update(user_id: int, first_name: str, text: str) -> dict:
    """Creates a valid Telegram Message Update payload."""
    update_id = next(_update_id_seq)
    return {
        "update_id": update_id,
        "message": {
            "message_id": random.randint(100, 999_999),
            "from": {
                "id": user_id,
                "is_bot": False,
                "first_name": first_name,
                "username": f"user_{user_id}",
            },
            "chat": {
                "id": user_id,
                "type": "private",
                "first_name": first_name,
            },
            "date": 1700000000,
            "text": text,
        },
    }


def make_telegram_callback_update(
    user_id: int, first_name: str, provider: str, action: str
) -> dict:
    """Creates a valid Telegram CallbackQuery Update payload (inline button press)."""
    update_id = next(_update_id_seq)
    return {
        "update_id": update_id,
        "callback_query": {
            "id": f"cb_{update_id}",
            "from": {
                "id": user_id,
                "is_bot": False,
                "first_name": first_name,
                "username": f"user_{user_id}",
            },
            "chat_instance": str(user_id),
            "message": {
                "message_id": 50,
                "from": {
                    "id": 999999,
                    "is_bot": True,
                    "first_name": "SearchBot",
                },
                "chat": {
                    "id": user_id,
                    "type": "private",
                    "first_name": first_name,
                },
                "date": 1700000000,
                "text": "⚙️ Количество ответов от провайдеров:",
            },
            "data": f"change:{provider}:{action}",
        },
    }


# Acceptable SLA response time threshold in seconds.
# Telegram Webhook hard cutoff is 5.0s (requests taking longer will trigger webhook redelivery/timeouts).
MAX_RESPONSE_TIME_S = float(os.getenv("LOCUST_TIMEOUT_S", "5.0"))


class BaseTelegramUser(HttpUser):
    """Base user with initialized user identification and paced wait time."""

    abstract = True
    # 1.0 second pacing per user: 1 request/sec -> 100 users = 100 RPS
    wait_time = constant_pacing(1.0)

    def on_start(self):
        # Generate unique user ID to simulate concurrent distinct Telegram users
        self.user_id = random.randint(10_000_000, 99_999_999)
        self.first_name = f"LoadUser_{self.user_id % 1000}"

    def post_webhook(self, name: str, payload: dict) -> None:
        """Sends a Telegram Update payload to /webhook with validation and timeout checks."""
        with self.client.post(
            "/webhook", json=payload, name=name, catch_response=True
        ) as response:
            # Use Locust's monotonic response_time (perf_counter) to avoid wall-clock jumps on Linux/WSL2
            duration_s = (
                response.request_meta["response_time"] / 1000.0
                if hasattr(response, "request_meta")
                and "response_time" in response.request_meta
                else response.elapsed.total_seconds()
            )
            if response.status_code != 200:
                response.failure(f"HTTP {response.status_code}: {response.text}")
            elif duration_s > MAX_RESPONSE_TIME_S:
                response.failure(
                    f"Processing exceeded {MAX_RESPONSE_TIME_S:.1f}s timeout threshold ({duration_s:.2f}s)"
                )
            else:
                response.success()


class SingleSearchUser(BaseTelegramUser):
    """
    Scenario 1: Single query search.
    Hammers the search handler repeatedly with the same single query.
    100 users with 1.0s pacing generate exactly 100 RPS.
    """

    weight = 4

    @tag("search", "single")
    @task
    def search_single_query(self):
        payload = make_telegram_message_update(
            user_id=self.user_id,
            first_name=self.first_name,
            text="python",
        )
        self.post_webhook(
            name="POST /webhook (search_single: 'python')",
            payload=payload,
        )


class MultiSearchUser(BaseTelegramUser):
    """
    Scenario 2: Multiple varying search queries.
    Hammers the search handler with a diverse distribution of search queries.
    100 users with 1.0s pacing generate exactly 100 RPS.
    """

    weight = 4

    @tag("search", "multi")
    @task
    def search_multi_queries(self):
        query = random.choice(SAMPLE_QUERIES)
        payload = make_telegram_message_update(
            user_id=self.user_id,
            first_name=self.first_name,
            text=query,
        )
        self.post_webhook(
            name="POST /webhook (search_multi)",
            payload=payload,
        )


class SettingsAndSearchUser(BaseTelegramUser):
    """
    Scenario 3: Combined settings change + search.
    Simulates a combined interaction:
    1. The user presses an inline button to adjust provider limits (inc/dec).
    2. The user immediately sends a search query using those limits.
    Each iteration performs 2 requests (callback + search).
    With 2.0s pacing, 100 users generate exactly 100 RPS (50 callbacks/sec + 50 searches/sec).
    """

    weight = 2
    # 2.0 second pacing for 2 requests per iteration = 1 request/sec per user -> 100 users = 100 RPS
    wait_time = constant_pacing(2.0)

    @tag("settings", "combined")
    @task
    def change_settings_then_search(self):
        provider = random.choice(PROVIDERS)
        action = random.choice(ACTIONS)

        # Step 1: Change limit callback
        cb_payload = make_telegram_callback_update(
            user_id=self.user_id,
            first_name=self.first_name,
            provider=provider,
            action=action,
        )
        self.post_webhook(
            name="POST /webhook (settings_change)",
            payload=cb_payload,
        )

        # Step 2: Search with the modified limit
        query = random.choice(SAMPLE_QUERIES)
        msg_payload = make_telegram_message_update(
            user_id=self.user_id,
            first_name=self.first_name,
            text=query,
        )
        self.post_webhook(
            name="POST /webhook (search_after_settings)",
            payload=msg_payload,
        )
