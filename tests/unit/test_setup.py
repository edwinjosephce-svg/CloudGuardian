import boto3
from moto import mock_aws


@mock_aws
def test_dynamodb_works():
    db = boto3.resource("dynamodb", region_name="ap-south-1")
    table = db.create_table(
        TableName="t",
        KeySchema=[{"AttributeName": "id", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "id", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )
    table.put_item(Item={"id": "1"})
    assert table.get_item(Key={"id": "1"})["Item"]["id"] == "1"
