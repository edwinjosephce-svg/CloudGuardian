import boto3
import pytest
from moto import mock_aws


@pytest.fixture
def table(monkeypatch):
    # Fake credentials guarantee a test can never touch your real AWS account.
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "ap-south-1")
    monkeypatch.setenv("TABLE_NAME", "products-test")
    with mock_aws():
        db = boto3.resource("dynamodb")
        yield db.create_table(
            TableName="products-test",
            KeySchema=[{"AttributeName": "productId", "KeyType": "HASH"}],
            AttributeDefinitions=[{"AttributeName": "productId", "AttributeType": "S"}],
            BillingMode="PAY_PER_REQUEST",
        )
@pytest.fixture
def incidents_table(monkeypatch):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "ap-south-1")
    monkeypatch.setenv("INCIDENTS_TABLE_NAME", "incidents-test")
    with mock_aws():
        db = boto3.resource("dynamodb")
        yield db.create_table(
            TableName="incidents-test",
            KeySchema=[{"AttributeName": "incidentId", "KeyType": "HASH"}],
            AttributeDefinitions=[{"AttributeName": "incidentId", "AttributeType": "S"}],
            BillingMode="PAY_PER_REQUEST",
        )