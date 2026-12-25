import gzip
import json
import logging
from typing import Any

import boto3

from etl.config import ETLConfig

logger = logging.getLogger(__name__)


class S3Extractor:
    """Extract log events from GZIP-compressed NDJSON objects in S3."""

    def __init__(self, config: ETLConfig):
        self.config = config
        self.s3 = boto3.client(
            "s3",
            region_name=config.aws_region,
        )

    def list_raw_objects(self) -> list[str]:
        """Return keys of raw S3 objects."""
        paginator = self.s3.get_paginator("list_objects_v2")
        object_keys = []

        for page in paginator.paginate(
            Bucket=self.config.bucket_name,
            Prefix=self.config.raw_prefix,
        ):
            for obj in page.get("Contents", []):
                key = obj["Key"]

                if not key.endswith("/"):
                    object_keys.append(key)

        logger.info("Found %d raw objects.", len(object_keys))
        return object_keys

    def extract_object(self, key: str) -> list[dict[str, Any]]:
        """Download, decompress, and parse one NDJSON object."""

        response = self.s3.get_object(
            Bucket=self.config.bucket_name,
            Key=key,
        )

        compressed_data = response["Body"].read()

        try:
            decompressed_data = gzip.decompress(compressed_data)
        except (gzip.BadGzipFile, EOFError, OSError) as exc:
            raise ValueError(
                f"Invalid GZIP data in s3://{self.config.bucket_name}/{key}"
            ) from exc

        try:
            text = decompressed_data.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError(
                f"Invalid UTF-8 content in s3://{self.config.bucket_name}/{key}"
            ) from exc

        lines = text.splitlines()

        if not lines or not any(line.strip() for line in lines):
            logger.warning("Empty object: %s", key)
            return []

        # Locate and validate the first non-empty metadata header.
        header_index = None
        header = None

        for index, line in enumerate(lines):
            if not line.strip():
                continue

            try:
                candidate = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"Invalid metadata header in {key} at line {index + 1}"
                ) from exc

            if not isinstance(candidate, dict):
                raise ValueError(
                    f"Metadata header must be a JSON object: {key}, "
                    f"line {index + 1}"
                )

            if candidate.get("format") != "ndjson":
                raise ValueError(
                    f"Unsupported or missing data format in {key}: "
                    f"{candidate.get('format')}"
                )

            header_index = index
            header = candidate
            break

        if header_index is None or header is None:
            raise ValueError(f"Missing metadata header in {key}")

        logger.info(
            "Validated NDJSON metadata header in %s (line %d).",
            key,
            header_index + 1,
        )

        events = []
        skipped_headers = 0

        for line_number, line in enumerate(
            lines[header_index + 1:],
            start=header_index + 2,
        ):
            if not line.strip():
                continue

            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"Invalid JSON in {key} at line {line_number}"
                ) from exc

            if not isinstance(record, dict):
                raise ValueError(
                    f"Log event must be a JSON object in {key}, "
                    f"line {line_number}"
                )

            # Firehose may insert another metadata header between event groups.
            if record.get("format") == "ndjson":
                skipped_headers += 1
                continue

            events.append(record)

        logger.info(
            "Extracted %d events from %s; skipped %d repeated metadata headers.",
            len(events),
            key,
            skipped_headers,
        )

        return events
