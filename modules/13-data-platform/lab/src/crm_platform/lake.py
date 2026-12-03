"""The lake: one S3 bucket, a few prefixes, and the rule that each run writes only its own folder.

    landing/<date>/<table>.csv          what the CRM exported that day, exactly as received
    runs/<date>/silver|quarantine|gold   what the pipeline made of it, plus _run.json (lineage)
    published/current.json              the pointer to the run everyone should read
    serving/risk_scores/<customer>.json the latest score of each customer (written by the scorer)

Runs are never overwritten in place by readers' view: publishing moves the pointer, which is how
table formats such as Iceberg and Delta make a new version visible all at once.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import boto3
from botocore.exceptions import ClientError

from crm_platform.config import Settings

POINTER = "published/current.json"


class Lake:
    """A thin wrapper around an S3 client and one bucket."""

    def __init__(self, settings: Settings, client: Any = None) -> None:  # noqa: ANN401 - a boto3 S3 client
        """Connect to the S3 endpoint of the settings, or use the given client (the tests pass one)."""
        self.bucket = settings.bucket
        self.s3 = client or boto3.client(
            "s3",
            endpoint_url=settings.s3_url,
            aws_access_key_id=settings.s3_access_key,
            aws_secret_access_key=settings.s3_secret_key.get_secret_value(),
            region_name="us-east-1",
        )

    def put_bytes(self, key: str, data: bytes) -> None:
        """Write an object."""
        self.s3.put_object(Bucket=self.bucket, Key=key, Body=data)

    def put_file(self, key: str, path: Path) -> None:
        """Upload a local file."""
        self.s3.upload_file(str(path), self.bucket, key)

    def put_json(self, key: str, obj: Any) -> None:  # noqa: ANN401 - any JSON value
        """Write a JSON document."""
        self.put_bytes(key, json.dumps(obj, indent=2, default=str).encode())

    def get_json(self, key: str) -> Any:  # noqa: ANN401 - any JSON value
        """Read a JSON document, or None if it does not exist."""
        try:
            body = self.s3.get_object(Bucket=self.bucket, Key=key)["Body"].read()
        except ClientError as exc:
            if exc.response["Error"]["Code"] in {"NoSuchKey", "404"}:
                return None
            raise
        return json.loads(body)

    def download(self, key: str, path: Path) -> Path:
        """Download an object to a local file."""
        path.parent.mkdir(parents=True, exist_ok=True)
        self.s3.download_file(self.bucket, key, str(path))
        return path

    def keys(self, prefix: str) -> list[str]:
        """Every key under a prefix, sorted."""
        pages = self.s3.get_paginator("list_objects_v2").paginate(Bucket=self.bucket, Prefix=prefix)
        return sorted(o["Key"] for page in pages for o in page.get("Contents", []))

    def folders(self, prefix: str) -> list[str]:
        """The names of the 'folders' right under a prefix: `landing/` -> ['2026-07-01', …]."""
        pages = self.s3.get_paginator("list_objects_v2").paginate(Bucket=self.bucket, Prefix=prefix, Delimiter="/")
        return sorted(p["Prefix"][len(prefix) :].rstrip("/") for page in pages for p in page.get("CommonPrefixes", []))

    def upload_dir(self, prefix: str, folder: Path) -> list[str]:
        """Upload every file of a local folder under a prefix; return the keys."""
        keys = []
        for path in sorted(p for p in folder.rglob("*") if p.is_file()):
            key = f"{prefix}/{path.relative_to(folder).as_posix()}"
            self.put_file(key, path)
            keys.append(key)
        return keys
