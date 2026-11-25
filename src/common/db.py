import os

import boto3


def get_table():
    # Created inside the function (not at import time) so tests can fake AWS first.
    return boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
def get_incidents_table():
    return boto3.resource("dynamodb").Table(os.environ["INCIDENTS_TABLE_NAME"])