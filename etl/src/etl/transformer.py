
import logging
from datetime import datetime, timezone
from typing import Any

logger = logging.getLogger(__name__)


class LogTransformer:
    """Normalize raw Cribl events for curated Parquet storage."""

    @staticmethod
    def transform_event(event: dict[str, Any]) -> dict[str, Any]:
        raw_time = event.get("_time")

        if raw_time is not None:
            try:
                event_time = datetime.fromtimestamp(
                    float(raw_time),
                    tz=timezone.utc,
                )
            except (ValueError, TypeError, OverflowError, OSError):
                logger.warning(
                    "Invalid event timestamp: %s",
                    raw_time,
                )
                event_time = None
        else:
            event_time = None

        journald = event.get("journald")

        if journald is not None and not isinstance(journald, dict):
            journald = {"raw_value": str(journald)}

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
            "original_time": raw_time,
            "journald": journald,
            "cribl": event.get("cribl"),
            "cribl_pipe": event.get("cribl_pipe"),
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
