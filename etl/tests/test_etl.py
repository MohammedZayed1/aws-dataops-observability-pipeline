import gzip
import hashlib
import json
import unittest
from botocore.exceptions import ClientError
from datetime import datetime, timezone
from io import BytesIO
from unittest.mock import Mock, patch

import pyarrow.parquet as pq

from etl.config import ETLConfig
from etl.extractor import S3Extractor
from etl.loader import PARQUET_SCHEMA, S3ParquetLoader
from etl.transformer import LogTransformer


class TestS3Extractor(unittest.TestCase):

    def setUp(self):
        self.config = ETLConfig(
            aws_region="eu-central-1",
            bucket_name="test-bucket",
            raw_prefix="logs/",
            curated_prefix="curated/",
        )

    @patch("etl.extractor.boto3.client")
    def test_extracts_events_and_skips_repeated_headers(self, mock_client):
        records = [
            {"format": "ndjson", "count": 2},
            {"_time": 1764000000.0, "message": "First event"},
            {"format": "ndjson", "count": 1},
            {"_time": 1764000001.0, "message": "Second event"},
        ]

        content = "\n".join(
            json.dumps(record) for record in records
        ).encode("utf-8")

        mock_s3 = Mock()
        mock_s3.get_object.return_value = {
            "Body": BytesIO(gzip.compress(content))
        }
        mock_client.return_value = mock_s3

        extractor = S3Extractor(self.config)
        events = extractor.extract_object("logs/sample.gz")

        self.assertEqual(len(events), 2)
        self.assertEqual(events[0]["message"], "First event")
        self.assertEqual(events[1]["message"], "Second event")

    @patch("etl.extractor.boto3.client")
    def test_rejects_invalid_gzip(self, mock_client):
        mock_s3 = Mock()
        mock_s3.get_object.return_value = {
            "Body": BytesIO(b"not-gzip-data")
        }
        mock_client.return_value = mock_s3

        extractor = S3Extractor(self.config)

        with self.assertRaisesRegex(ValueError, "Invalid GZIP"):
            extractor.extract_object("logs/bad.gz")

    @patch("etl.extractor.boto3.client")
    def test_rejects_malformed_json_event(self, mock_client):
        content = (
            b'{"format":"ndjson"}\n'
            b'{"message": "valid"}\n'
            b'{invalid-json}\n'
        )

        mock_s3 = Mock()
        mock_s3.get_object.return_value = {
            "Body": BytesIO(gzip.compress(content))
        }
        mock_client.return_value = mock_s3

        extractor = S3Extractor(self.config)

        with self.assertRaisesRegex(ValueError, "Invalid JSON"):
            extractor.extract_object("logs/malformed.gz")


class TestLogTransformer(unittest.TestCase):

    def test_transforms_valid_event(self):
        event = {
            "_time": 1764000000.0,
            "host": "test-host",
            "message": "Test message",
            "severity": 6,
            "facility": 1,
        }

        result = LogTransformer.transform_event(event)

        self.assertIsInstance(result["event_time"], datetime)
        self.assertEqual(result["event_time"].tzinfo, timezone.utc)
        self.assertEqual(result["original_time"], 1764000000.0)
        self.assertEqual(result["host"], "test-host")

    def test_rejects_missing_timestamp(self):
        with self.assertRaisesRegex(ValueError, "missing"):
            LogTransformer.transform_event({"message": "No timestamp"})

    def test_rejects_invalid_timestamps(self):
        invalid_values = [
            None,
            "not-a-timestamp",
            float("nan"),
            float("inf"),
            True,
        ]

        for value in invalid_values:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    LogTransformer.transform_event({"_time": value})

    def test_preserves_additional_fields(self):
        event = {
            "_time": 1764000000.0,
            "message": "Test message",
            "CODE_FILE": "example.py",
            "INVOCATION_ID": "test-invocation",
        }

        result = LogTransformer.transform_event(event)

        self.assertEqual(
            result["additional_fields"],
            {
                "CODE_FILE": "example.py",
                "INVOCATION_ID": "test-invocation",
            },
        )


class TestS3ParquetLoader(unittest.TestCase):

    def setUp(self):
        self.config = ETLConfig(
            aws_region="eu-central-1",
            bucket_name="test-bucket",
            raw_prefix="logs/",
            curated_prefix="curated/",
        )

    @patch("etl.loader.boto3.client")
    def test_writes_parquet_with_additional_fields(self, mock_client):
        mock_s3 = Mock()
        mock_s3.head_object.side_effect = ClientError(
            {"Error": {"Code": "404", "Message": "Not Found"}},
            "HeadObject",
        )
        mock_client.return_value = mock_s3

        loader = S3ParquetLoader(self.config)

        event = LogTransformer.transform_event({
            "_time": 1764000000.0,
            "host": "test-host",
            "message": "Test message",
            "severity": 6,
            "facility": 1,
            "CODE_FILE": "example.py",
        })

        source_key = "logs/sample.gz"
        written_count = loader.load_events([event], source_key)

        self.assertEqual(written_count, 1)
        mock_s3.put_object.assert_called_once()

        upload = mock_s3.put_object.call_args.kwargs

        self.assertEqual(upload["Bucket"], "test-bucket")
        self.assertTrue(upload["Key"].startswith(
            "curated/year=2025/month=11/day=24/"
        ))
        self.assertEqual(
            upload["ContentType"],
            "application/vnd.apache.parquet",
        )

        parquet_table = pq.read_table(
            BytesIO(upload["Body"])
        )

        self.assertEqual(
            parquet_table.schema.names,
            PARQUET_SCHEMA.names,
        )

        row = parquet_table.to_pylist()[0]

        self.assertEqual(row["host"], "test-host")
        self.assertEqual(row["message"], "Test message")
        self.assertEqual(
            json.loads(row["additional_fields"]),
            {"CODE_FILE": "example.py"},
        )
        self.assertEqual(row["source_object_key"], source_key)

    @patch("etl.loader.boto3.client")
    def test_empty_events_do_not_upload(self, mock_client):
        mock_s3 = Mock()
        mock_client.return_value = mock_s3

        loader = S3ParquetLoader(self.config)

        result = loader.load_events([], "logs/empty.gz")

        self.assertEqual(result, 0)
        mock_s3.put_object.assert_not_called()

    @patch("etl.loader.boto3.client")
    def test_skips_existing_output_without_overwriting(self, mock_client):
        mock_s3 = Mock()
        mock_s3.head_object.return_value = {}
        mock_client.return_value = mock_s3

        loader = S3ParquetLoader(self.config)

        event = LogTransformer.transform_event({
            "_time": 1764000000.0,
            "message": "Existing event",
        })

        result = loader.load_events([event], "logs/existing.gz")

        self.assertEqual(result, 0)
        mock_s3.head_object.assert_called_once()
        mock_s3.put_object.assert_not_called()

    @patch("etl.loader.boto3.client")
    def test_writes_when_output_does_not_exist(self, mock_client):
        mock_s3 = Mock()
        mock_s3.head_object.side_effect = ClientError(
            {"Error": {"Code": "404", "Message": "Not Found"}},
            "HeadObject",
        )
        mock_client.return_value = mock_s3

        loader = S3ParquetLoader(self.config)

        event = LogTransformer.transform_event({
            "_time": 1764000000.0,
            "message": "New event",
        })

        result = loader.load_events([event], "logs/new.gz")

        self.assertEqual(result, 1)
        mock_s3.put_object.assert_called_once()

    @patch("etl.loader.boto3.client")
    def test_partial_outputs_only_write_missing_partition(self, mock_client):
        mock_s3 = Mock()

        # First partition exists; second partition does not.
        mock_s3.head_object.side_effect = [
            {},
            ClientError(
                {"Error": {"Code": "404", "Message": "Not Found"}},
                "HeadObject",
            ),
        ]
        mock_client.return_value = mock_s3

        loader = S3ParquetLoader(self.config)

        first_event = LogTransformer.transform_event({
            "_time": 1764000000.0,
            "message": "First date event",
        })
        second_event = LogTransformer.transform_event({
            "_time": 1764086400.0,
            "message": "Second date event",
        })

        result = loader.load_events(
            [first_event, second_event],
            "logs/multiple-dates.gz",
        )

        self.assertEqual(result, 1)
        self.assertEqual(mock_s3.head_object.call_count, 2)
        mock_s3.put_object.assert_called_once()

        written_key = mock_s3.put_object.call_args.kwargs["Key"]
        self.assertIn("day=25/", written_key)

    @patch("etl.loader.boto3.client")
    def test_raises_unexpected_s3_errors(self, mock_client):
        mock_s3 = Mock()
        mock_s3.head_object.side_effect = ClientError(
            {
                "Error": {
                    "Code": "AccessDenied",
                    "Message": "Access denied",
                }
            },
            "HeadObject",
        )
        mock_client.return_value = mock_s3

        loader = S3ParquetLoader(self.config)

        event = LogTransformer.transform_event({
            "_time": 1764000000.0,
            "message": "Test event",
        })

        with self.assertRaises(ClientError):
            loader.load_events([event], "logs/access-denied.gz")

        mock_s3.put_object.assert_not_called()


if __name__ == "__main__":
    unittest.main()
