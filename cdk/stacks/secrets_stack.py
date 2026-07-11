"""Secrets Manager secret holding the Postgres admin credentials, consumed
by both the EC2 user-data script and the Kafka Connect JDBC sink config."""
from aws_cdk import Stack
from aws_cdk import aws_secretsmanager as secretsmanager
from constructs import Construct


class SecretsStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        self.db_secret = secretsmanager.Secret(
            self, "IotPostgresSecret",
            secret_name="iot/postgres/credentials",
            generate_secret_string=secretsmanager.SecretStringGenerator(
                secret_string_template='{"username": "iot_admin"}',
                generate_string_key="password",
                exclude_characters='"@/\\\'',
                password_length=24,
            ),
        )
