import os

import boto3


def get_table():
    table_name = os.environ["TABLE_NAME"]
    return boto3.resource("dynamodb").Table(table_name)


def get_incidents_table():
    table_name = os.environ["INCIDENTS_TABLE_NAME"]
    return boto3.resource("dynamodb").Table(table_name)