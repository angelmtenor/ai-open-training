import boto3
import pytest
from moto import mock_aws

from crm_platform.config import Settings
from crm_platform.lake import Lake


class FakeBus:
    """The event stream, as a list."""

    def __init__(self, fail_flush: int = 0):
        self.events: list[dict] = []
        self.fail_flush = fail_flush

    def publish(self, key, event):
        assert key == event["customer_id"]
        self.events.append(event)

    def flush(self):
        if self.fail_flush:
            self.fail_flush -= 1
            raise RuntimeError("broker down")


@pytest.fixture
def settings(tmp_path):
    return Settings(_env_file=None, work_dir=tmp_path / "work", s3_url="http://s3.test", every=1, retries=1)


@pytest.fixture
def lake(settings):
    with mock_aws():
        s3 = boto3.client("s3", region_name="us-east-1")
        s3.create_bucket(Bucket=settings.bucket)
        yield Lake(settings, s3)


@pytest.fixture
def bus():
    return FakeBus()


@pytest.fixture
def make_bus():
    return FakeBus
