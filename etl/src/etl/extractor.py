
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
        decompressed_data = gzip.decompress(compressed_data)
        lines = decompressed_data.decode("utf-8").splitlines()

        if not lines:
            logger.warning("Empty object: %s", key)
            return []

        # Validate Cribl's metadata header.
        try:
            header = json.loads(lines[0])
        except json.JSONDecodeError as exc:
            raise ValueError(
                f"Invalid metadata header in {key}"
            ) from exc

        if not isinstance(header, dict):
            raise ValueError(
                f"Metadata header must be a JSON object: {key}"
            )

        if header.get("format") != "ndjson":
            raise ValueError(
                f"Unsupported or missing data format in {key}: "
                f"{header.get('format')}"
            )

        events = []

        for line_number, line in enumerate(lines[1:], start=2):
            if not line.strip():
                continue

            try:
                event = json.loads(line)

                if not isinstance(event, dict):
                    raise ValueError("Log event must be a JSON object.")

                events.append(event)

            except (json.JSONDecodeError, ValueError):
                logger.exception(
                    "Invalid JSON event in s3://%s/%s at line %d",
                    self.config.bucket_name,
                    key,
                    line_number,
                )
                raise

        logger.info(
            "Extracted %d events from %s",
            len(events),
            key,
        )

        return events
