import boto3

def create_s3_client():
    return boto3.client('s3')