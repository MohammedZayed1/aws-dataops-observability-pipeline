import logging
import math
from datetime import datetime, timezone
from typing import Any

logger = logging.getLogger(__name__)


class LogTransformer:
    """Normalize raw Cribl events for curated Parquet storage."""

    STANDARD_INPUT_FIELDS = {
        "_time",
        "host",
        "appname",
        "message",
        "severity",
        "severityName",
        "facility",
        "facilityName",
        "source",
        "data_source",
        "platform",
        "service",
        "project",
        "environment",
        "_raw",
        "SYSLOG_TIMESTAMP",
        "journald",
        "cribl",
        "cribl_pipe",
    }

    @staticmethod
    def transform_event(event: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(event, dict):
            raise ValueError("Log event must be a JSON object.")

        # Require a valid Unix timestamp for every event.
        if "_time" not in event or event["_time"] is None:
            raise ValueError("Log event is missing the required '_time' field.")

        raw_time = event["_time"]

        if isinstance(raw_time, bool):
            raise ValueError(
                f"Invalid boolean timestamp: {raw_time!r}"
            )

        try:
            timestamp = float(raw_time)

            if not math.isfinite(timestamp):
                raise ValueError("Timestamp must be a finite number.")

            event_time = datetime.fromtimestamp(
                timestamp,
                tz=timezone.utc,
            )

        except (ValueError, TypeError, OverflowError, OSError) as exc:
            raise ValueError(
                f"Invalid event timestamp: {raw_time!r}"
            ) from exc

        journald = event.get("journald")

        if journald is not None and not isinstance(journald, dict):
            journald = {"raw_value": str(journald)}

        additional_fields = {
            key: value
            for key, value in event.items()
            if key not in LogTransformer.STANDARD_INPUT_FIELDS
        }

        return {
            "event_time": event_time,
            "host": event.get("host"),
            "appname": event.get("appname"),
            "message": event.get("message"),
            "severity": event.get("severity"),
            "severity_name": event.get("severityName"),
            "facility": event.get("facility"),
            "facility_name": event.get("facilityName"),
            "source": event.get("source"),
            "data_source": event.get("data_source"),
            "platform": event.get("platform"),
            "service": event.get("service"),
            "project": event.get("project"),
            "environment": event.get("environment"),
            "raw_message": event.get("_raw"),
            "syslog_timestamp": event.get("SYSLOG_TIMESTAMP"),
            "original_time": timestamp,
            "journald": journald,
            "cribl": event.get("cribl"),
            "cribl_pipe": event.get("cribl_pipe"),
            "additional_fields": additional_fields or None,
        }

    @classmethod
    def transform_events(
        cls,
        events: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        transformed = [
            cls.transform_event(event)
            for event in events
        ]

        logger.info(
            "Transformed %d events.",
            len(transformed),
        )

        return transformed
