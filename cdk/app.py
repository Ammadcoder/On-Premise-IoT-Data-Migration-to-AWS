#!/usr/bin/env python3
import aws_cdk as cdk

from stacks.network_stack import NetworkStack
from stacks.s3_stack import S3BackupStack
from stacks.secrets_stack import SecretsStack
from stacks.ec2_stack import Ec2Stack
from stacks.msk_stack import MskStack

app = cdk.App()

env = cdk.Environment(
    account=app.node.try_get_context("account"),
    region=app.node.try_get_context("region") or "us-east-1",
)

network = NetworkStack(app, "IotNetworkStack", env=env)
s3_backup = S3BackupStack(app, "IotS3BackupStack", env=env)
secrets = SecretsStack(app, "IotSecretsStack", env=env)
ec2 = Ec2Stack(
    app, "IotEc2Stack",
    vpc=network.vpc,
    db_secret=secrets.db_secret,
    env=env,
)
msk = MskStack(
    app, "IotMskStack",
    vpc=network.vpc,
    connect_sg=ec2.postgres_sg,
    env=env,
)

app.synth()
