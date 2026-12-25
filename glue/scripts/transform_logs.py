import sys
import gzip
import json
import boto3
import hashlib

from botocore.exceptions import ClientError
from datetime import datetime, timezone
from awsglue.utils import getResolvedOptions
from pyspark.context import SparkContext
from awsglue.context import GlueContext
from awsglue.job import Job
from pyspark.sql.types import (
    StructType,
    StructField,
    StringType,
    IntegerType,
    TimestampType,
    ArrayType
)

# --------------------------------------------------
# 1. Initialize Glue job
# --------------------------------------------------

args = getResolvedOptions(
    sys.argv,
    ["JOB_NAME", "SOURCE_BUCKET", "SOURCE_PREFIX", "TARGET_PREFIX"]
)

sc = SparkContext()
glueContext = GlueContext(sc)
spark = glueContext.spark_session

spark.conf.set("spark.sql.session.timeZone", "UTC")

job = Job(glueContext)
job.init(args["JOB_NAME"], args)

s3 = boto3.client("s3")

source_bucket = args["SOURCE_BUCKET"]
source_prefix = args["SOURCE_PREFIX"]
target_prefix = args["TARGET_PREFIX"]

# S3 prefix for successfully processed source-object records
manifest_prefix = "glue-manifest/processed/"

def get_manifest_key(source_key):
    object_id = hashlib.sha256(
        source_key.encode("utf-8")
    ).hexdigest()

    return f"{manifest_prefix}{object_id}.json"


def is_already_processed(source_key, source_etag):
    manifest_key = get_manifest_key(source_key)

    try:
        response = s3.get_object(
            Bucket=source_bucket,
            Key=manifest_key
        )

        manifest = json.loads(
            response["Body"].read().decode("utf-8")
        )

        if not isinstance(manifest, dict):
            raise ValueError(
                f"Invalid manifest structure: {manifest_key}"
            )

        if "etag" not in manifest:
            raise ValueError(
                f"Manifest is missing the ETag field: {manifest_key}"
            )

        return manifest["etag"] == source_etag

    except ClientError as error:
        error_code = error.response["Error"].get("Code")

        if error_code in ("NoSuchKey", "404", "NotFound"):
            return False

        raise

def write_manifest(source_key, source_etag, event_count):
    manifest_key = get_manifest_key(source_key)

    manifest_data = {
        "source_key": source_key,
        "etag": source_etag,
        "event_count": event_count,
        "processed_at": datetime.now(timezone.utc).isoformat()
    }

    s3.put_object(
        Bucket=source_bucket,
        Key=manifest_key,
        Body=json.dumps(manifest_data, indent=2).encode("utf-8"),
        ContentType="application/json"
    )

    print(f"Manifest saved: {manifest_key}")

# --------------------------------------------------
# 2. Define a stable output schema
# --------------------------------------------------

schema = StructType([
    StructField("event_timestamp", TimestampType(), True),
    StructField("source", StringType(), True),
    StructField("severity", IntegerType(), True),
    StructField("severity_name", StringType(), True),
    StructField("facility", IntegerType(), True),
    StructField("facility_name", StringType(), True),
    StructField("appname", StringType(), True),
    StructField("syslog_timestamp", StringType(), True),
    StructField("host", StringType(), True),
    StructField("message", StringType(), True),
    StructField("project", StringType(), True),
    StructField("environment", StringType(), True),
    StructField("data_source", StringType(), True),
    StructField("platform", StringType(), True),
    StructField("service", StringType(), True),
    StructField("cribl", StringType(), True),
    StructField("journald", StringType(), True),
    StructField("cribl_pipe", ArrayType(StringType()), True),
    StructField("raw_event", StringType(), True),
    StructField("year", IntegerType(), True),
    StructField("month", IntegerType(), True),
    StructField("day", IntegerType(), True)
])

# --------------------------------------------------
# 3. Parse individual log events
# --------------------------------------------------

def parse_event(event):
    timestamp = event.get("_time")

    if timestamp is None:
        raise ValueError("Log event is missing the _time field")

    event_datetime = datetime.fromtimestamp(
        float(timestamp),
        tz=timezone.utc
    ).replace(tzinfo=None)

    return (
        event_datetime,
        event.get("source"),
        event.get("severity"),
        event.get("severityName"),
        event.get("facility"),
        event.get("facilityName"),
        event.get("appname"),
        event.get("SYSLOG_TIMESTAMP"),
        event.get("host"),
        event.get("message"),
        event.get("project"),
        event.get("environment"),
        event.get("data_source"),
        event.get("platform"),
        event.get("service"),
        event.get("cribl"),
        json.dumps(event["journald"], separators=(",", ":")) if event.get("journald") is not None else None,
        event.get("cribl_pipe"),
        json.dumps(event, separators=(",", ":")),
        event_datetime.year,
        event_datetime.month,
        event_datetime.day
    )

# --------------------------------------------------
# 4. Read and validate GZIP/NDJSON objects
# --------------------------------------------------

def process_s3_object(bucket, key):
    response = s3.get_object(Bucket=bucket, Key=key)

    compressed_content = response["Body"].read()

    content = gzip.decompress(compressed_content).decode("utf-8")

    lines = [line for line in content.splitlines() if line.strip()]

    if not lines:
        print(f"Skipping empty object: {key}")
        return []

    events = []

    for line_number, line in enumerate(lines, start=1):
        try:
            record = json.loads(line)

        except json.JSONDecodeError as error:
            raise ValueError(
                f"Invalid JSON in S3 object {key} "
                f"at line {line_number}: {error}"
            ) from error
        if not isinstance(record, dict):
            raise ValueError(
                f"Invalid JSON record in {key} at line {line_number}: "
                "expected a JSON object"
            )

        # Skip and validate Cribl NDJSON metadata headers
        if record.get("format") == "ndjson":
            if not isinstance(record.get("count"), int):
                raise ValueError(
                    f"Invalid Cribl metadata header in {key} at line {line_number}"
                )
            continue

        # Every non-header record must be a valid log event
        if "_time" not in record:
            raise ValueError(
                f"Invalid log event in {key} at line {line_number}: missing _time"
            )

        events.append(parse_event(record))

    print(f"Extracted {len(events)} events from {key}")

    return events

# --------------------------------------------------
# 5. Process S3 objects with manifest-based idempotency
# --------------------------------------------------

paginator = s3.get_paginator("list_objects_v2")

processed_events = 0
processed_objects = 0
skipped_objects = 0

for page in paginator.paginate(
    Bucket=source_bucket,
    Prefix=source_prefix
):
    for obj in page.get("Contents", []):
        key = obj["Key"]
        source_etag = obj["ETag"].strip('"')

        if key.endswith("/"):
            continue

        print(f"Checking s3://{source_bucket}/{key}")

        # Skip objects that have already been processed
        if is_already_processed(key, source_etag):
            print(f"Skipping already processed object: {key}")
            skipped_objects += 1
            continue

        print(f"Processing new or modified object: {key}")

        # Extract and transform events
        events = process_s3_object(source_bucket, key)

        # Generate a stable output directory for this source object
        object_id = hashlib.sha256(
            key.encode("utf-8")
        ).hexdigest()

        target_path = (
            f"s3://{source_bucket}/"
            f"{target_prefix.rstrip('/')}/objects/{object_id}/"
        )

        # Write this object's data independently
        if events:
            df = spark.createDataFrame(events, schema=schema)

            (
                df.write
                .mode("overwrite")
                .partitionBy("year", "month", "day")
                .parquet(target_path)
            )

            print(f"Wrote {len(events)} events to {target_path}")

        else:
            print(
                f"No log events found in {key}. "
                "No curated output will be written."
            )

        # Save the manifest only after the output write succeeds
        write_manifest(key, source_etag, len(events))

        processed_objects += 1
        processed_events += len(events)

print("----------------------------------------")
print(f"Newly processed objects: {processed_objects}")
print(f"Skipped objects: {skipped_objects}")
print(f"Processed events: {processed_events}")
print("----------------------------------------")

job.commit()
