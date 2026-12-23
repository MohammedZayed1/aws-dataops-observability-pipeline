import os
from dataclasses import dataclass


@dataclass(frozen=True)
class ETLConfig:
    """Configuration for the S3 log transformation pipeline."""

    aws_region: str
    bucket_name: str
    raw_prefix: str
    curated_prefix: str

    @classmethod
    def from_environment(cls):
        return cls(
            aws_region=os.getenv("AWS_REGION", "eu-central-1"),
            bucket_name=os.environ["S3_BUCKET_NAME"],
            raw_prefix=os.getenv("RAW_PREFIX", "logs/"),
            curated_prefix=os.getenv("CURATED_PREFIX", "curated/"),
        )


def load_config() -> ETLConfig:
    return ETLConfig.from_environment()
