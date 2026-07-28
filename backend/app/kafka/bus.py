"""Kafka / in-memory payment event bus."""
from __future__ import annotations

import json
import logging
import threading
import uuid
from collections.abc import Callable
from typing import Any

from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class EventBus:
    def __init__(self) -> None:
        self._subscribers: list[Callable[[dict[str, Any]], None]] = []
        self._lock = threading.Lock()
        self._producer = None
        if settings.kafka_enabled:
            self._init_kafka()

    def _init_kafka(self) -> None:
        try:
            from kafka import KafkaProducer

            self._producer = KafkaProducer(
                bootstrap_servers=settings.kafka_bootstrap_servers.split(","),
                value_serializer=lambda v: json.dumps(v).encode("utf-8"),
                retries=3,
                acks="all",
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("Kafka unavailable, using in-memory bus: %s", exc)
            self._producer = None

    def publish(self, event: dict[str, Any], *, topic: str | None = None) -> str:
        event_id = event.get("event_id") or str(uuid.uuid4())
        event["event_id"] = event_id
        topic = topic or settings.kafka_payment_topic
        if self._producer is not None:
            try:
                self._producer.send(topic, event).get(timeout=10)
                return event_id
            except Exception as exc:  # noqa: BLE001
                logger.error("Kafka publish failed: %s", exc)
        with self._lock:
            handlers = list(self._subscribers)
        for handler in handlers:
            try:
                handler(event)
            except Exception:  # noqa: BLE001
                logger.exception("subscriber failed")
        return event_id


event_bus = EventBus()
