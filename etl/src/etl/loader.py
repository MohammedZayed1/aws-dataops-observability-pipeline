import hashlib
import json
import logging
from collections import defaultdict
from datetime import datetime, timezone
from io import BytesIO
from typing import Any

import boto3
import pyarrow as pa
import pyarrow.parquet as pq
from botocore.exceptions import ClientError

from etl.config import ETLConfig

logger = logging.getLogger(__name__)


PARQUET_SCHEMA = pa.schema([
    ("event_time", pa.timestamp("us", tz="UTC")),
    ("host", pa.string()),
    ("appname", pa.string()),
    ("message", pa.string()),
    ("severity", pa.int64()),
    ("severity_name", pa.string()),
    ("facility", pa.int64()),
    ("facility_name", pa.string()),
    ("source", pa.string()),
    ("data_source", pa.string()),
    ("platform", pa.string()),
    ("service", pa.string()),
    ("project", pa.string()),
    ("environment", pa.string()),
    ("raw_message", pa.string()),
    ("syslog_timestamp", pa.string()),
    ("original_time", pa.float64()),
    ("journald", pa.string()),
    ("cribl", pa.string()),
    ("cribl_pipe", pa.string()),
    ("additional_fields", pa.string()),
    ("source_object_key", pa.string()),
])


class S3ParquetLoader:
    """Write transformed events to partitioned Parquet files in S3."""

    def __init__(self, config: ETLConfig):
        self.config = config
        self.s3 = boto3.client(
            "s3",
            region_name=config.aws_region,
        )

    @staticmethod
    def _json_string(value: Any) -> str | None:
        if value is None:
            return None
        return json.dumps(value, default=str)

    def _prepare_record(
        self,
        event: dict[str, Any],
        source_key: str,
    ) -> dict[str, Any]:
        record = event.copy()

        record["journald"] = self._json_string(
            record.get("journald")
        )
        record["cribl_pipe"] = self._json_string(
            record.get("cribl_pipe")
        )
        record["additional_fields"] = self._json_string(
            record.get("additional_fields")
        )
        record["source_object_key"] = source_key

        return record

    def _object_exists(self, object_key: str) -> bool:
        """Check whether an exact curated S3 object already exists."""

        try:
            self.s3.head_object(
                Bucket=self.config.bucket_name,
                Key=object_key,
            )
            return True

        except ClientError as error:
            error_code = error.response.get(
                "Error", {}
            ).get("Code")

            if error_code in ("404", "NoSuchKey", "NotFound"):
                return False

            # Do not mistake permission or service errors for missing data.
            raise

    def load_events(
        self,
        events: list[dict[str, Any]],
        source_key: str,
    ) -> int:
        if not events:
            logger.info("No events to load from %s", source_key)
            return 0

        # Group events by their UTC event date.
        groups = defaultdict(list)

        for event in events:
            event_time = event.get("event_time")

            if not isinstance(event_time, datetime):
                raise ValueError(
                    f"Missing or invalid event_time in {source_key}"
                )

            if event_time.tzinfo is None:
                raise ValueError(
                    f"Naive timestamp found in {source_key}"
                )

            date_key = event_time.astimezone(
                timezone.utc
            ).strftime("%Y-%m-%d")

            groups[date_key].append(
                self._prepare_record(event, source_key)
            )

        total_written = 0
        total_skipped = 0

        source_hash = hashlib.sha256(
            source_key.encode("utf-8")
        ).hexdigest()[:16]

        for date_key, records in groups.items():
            year, month, day = date_key.split("-")

            object_key = (
                f"{self.config.curated_prefix}"
                f"year={year}/month={month}/day={day}/"
                f"{source_hash}.parquet"
            )

            # Skip existing output rather than overwrite it.
            if self._object_exists(object_key):
                total_skipped += len(records)

                logger.info(
                    "Skipping existing output: s3://%s/%s",
                    self.config.bucket_name,
                    object_key,
                )
                continue

            table = pa.Table.from_pylist(
                records,
                schema=PARQUET_SCHEMA,
            )

            buffer = BytesIO()
            pq.write_table(
                table,
                buffer,
                compression="snappy",
            )

            buffer.seek(0)

            self.s3.put_object(
                Bucket=self.config.bucket_name,
                Key=object_key,
                Body=buffer.getvalue(),
                ContentType="application/vnd.apache.parquet",
            )

            total_written += len(records)

            logger.info(
                "Wrote %d events to s3://%s/%s",
                len(records),
                self.config.bucket_name,
                object_key,
            )

        logger.info(
            "Loading summary for %s: %d events written, "
            "%d events skipped because outputs already exist.",
            source_key,
            total_written,
            total_skipped,
        )

        return total_written
