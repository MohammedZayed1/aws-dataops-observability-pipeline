
import argparse
import logging
import sys

from etl.config import load_config
from etl.extractor import S3Extractor
from etl.transformer import LogTransformer
from etl.loader import S3ParquetLoader


def configure_logging():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        handlers=[logging.StreamHandler(sys.stdout)],
    )


def parse_arguments():
    parser = argparse.ArgumentParser(
        description="Transform raw S3 log objects into curated Parquet data."
    )

    parser.add_argument(
        "--max-objects",
        type=int,
        default=None,
        help="Maximum number of raw S3 objects to process.",
    )

    parser.add_argument(
        "--write",
        action="store_true",
        help="Write transformed events to the curated S3 prefix. "
             "Without this flag, the application runs in dry-run mode.",
    )

    args = parser.parse_args()

    if args.max_objects is not None and args.max_objects <= 0:
        parser.error("--max-objects must be greater than zero.")

    return args


def run_pipeline(args):
    logger = logging.getLogger(__name__)

    config = load_config()

    logger.info("Starting DataOps ETL pipeline.")
    logger.info("S3 bucket: %s", config.bucket_name)
    logger.info("Raw prefix: %s", config.raw_prefix)
    logger.info("Curated prefix: %s", config.curated_prefix)

    if args.write:
        logger.info("Execution mode: WRITE")
    else:
        logger.info("Execution mode: DRY RUN - no S3 writes will occur.")

    extractor = S3Extractor(config)
    transformer = LogTransformer()

    # Only initialize the loader when writing is explicitly enabled.
    loader = S3ParquetLoader(config) if args.write else None

    object_keys = extractor.list_raw_objects()

    if args.max_objects is not None:
        object_keys = object_keys[:args.max_objects]

    if not object_keys:
        logger.warning("No raw objects found. Nothing to process.")
        return

    total_objects = len(object_keys)
    successful_objects = 0
    failed_objects = 0

    total_events_transformed = 0
    total_events_written = 0
    total_events_skipped = 0

    for key in object_keys:
        logger.info("Processing source object: %s", key)

        try:
            raw_events = extractor.extract_object(key)

            transformed_events = transformer.transform_events(
                raw_events
            )
            events_transformed = len(transformed_events)
            events_written = 0
            events_skipped = 0
            if args.write:
                events_written = loader.load_events(
                    transformed_events,
                    key,
                )
                events_skipped = events_transformed - events_written

                logger.info(
                    "Successfully processed %s. "
                    "Events transformed: %d, written: %d, skipped: %d",
                    key,
                    events_transformed,
                    events_written,
                    events_skipped,
                )
            else:
                logger.info(
                    "Dry run successful for %s. Events transformed: %d",
                    key,
                    events_transformed,
                )

            total_events_transformed += events_transformed
            total_events_written += events_written
            total_events_skipped += events_skipped

            successful_objects += 1

        except Exception:
            failed_objects += 1
            logger.exception(
                "Failed to process source object: %s",
                key,
            )

    logger.info("ETL pipeline execution completed.")
    logger.info("Total source objects: %d", total_objects)
    logger.info("Successful objects: %d", successful_objects)
    logger.info("Failed objects: %d", failed_objects)
    logger.info(
        "Total events transformed: %d",
        total_events_transformed,
    )
    logger.info(
        "Total events written: %d",
        total_events_written,
    )
    logger.info(
        "Total events skipped: %d",
        total_events_skipped,
    )

    if not args.write:
        logger.info(
            "DRY RUN COMPLETE: No data was written to S3."
        )

    if failed_objects:
        raise RuntimeError(
            f"ETL pipeline completed with {failed_objects} failed objects."
        )


if __name__ == "__main__":
    configure_logging()
    arguments = parse_arguments()
    run_pipeline(arguments)
