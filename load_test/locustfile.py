import itertools
import logging
import os
import random
from collections import Counter
from collections.abc import Mapping

from locust import HttpUser, constant_pacing, events, tag, task
from locust.env import Environment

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
provider_counts: dict[str, Counter[str]] = {name: Counter() for name in PROVIDERS}
search_counts: Counter[str] = Counter()
logger = logging.getLogger(__name__)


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


# Local pass/fail threshold evaluated after the webhook responds.
MAX_RESPONSE_TIME_S = float(os.getenv("LOCUST_TIMEOUT_S", "5.0"))


@events.test_start.add_listener
def select_active_users(environment: Environment, **kwargs) -> None:
    search_counts.clear()
    for counts in provider_counts.values():
        counts.clear()

    # Locust filters tasks by tag before test_start but still schedules empty classes.
    active_users = [user for user in environment.user_classes if user.tasks]
    if not active_users:
        raise SystemExit("No tasks match the selected user classes and tags.")
    environment.user_classes = active_users


@events.test_stop.add_listener
def report_search_outcomes(**kwargs) -> None:
    # Keep provider counters out of Locust's HTTP request count and RPS.
    if search_counts:
        logger.info("Search outcomes: %s", dict(search_counts))
        for name, counts in provider_counts.items():
            logger.info("%s: %s", name, dict(counts))


def record_search_outcomes(headers: Mapping[str, str]) -> None:
    if headers.get("X-Search-Overloaded"):
        search_counts["overloaded"] += 1
        return

    outcomes = [headers.get(f"X-Provider-{name}", "") for name in PROVIDERS]
    if not all(outcomes):
        return
    for name, outcome in zip(PROVIDERS, outcomes):
        provider_counts[name][outcome] += 1
    completed = sum(outcome in ("success", "empty") for outcome in outcomes)
    if completed == len(PROVIDERS):
        search_counts["complete"] += 1
    elif completed:
        search_counts["partial"] += 1
    else:
        search_counts["failed"] += 1


class BaseTelegramUser(HttpUser):
    """Base user with initialized user identification and paced wait time."""

    abstract = True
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
            if "message" in payload:
                record_search_outcomes(response.headers)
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
    """

    weight = 2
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
