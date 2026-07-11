"""EC2 stack: a Postgres box in the private subnet (the 'on-prem' server)
plus a bastion host in the public subnet. Both are SSM-only - no key pairs,
no public SSH, matching Task 1.4."""
from aws_cdk import Stack, CfnOutput
from aws_cdk import aws_ec2 as ec2
from aws_cdk import aws_iam as iam
from aws_cdk import aws_secretsmanager as secretsmanager
from constructs import Construct

POSTGRES_USER_DATA = """#!/bin/bash
dnf install -y postgresql15-server postgresql15
postgresql-setup --initdb
sed -i "s/#wal_level = replica/wal_level = logical/" /var/lib/pgsql/data/postgresql.conf
sed -i "s/#max_replication_slots = 10/max_replication_slots = 10/" /var/lib/pgsql/data/postgresql.conf
echo "host all all 0.0.0.0/0 md5" >> /var/lib/pgsql/data/pg_hba.conf
sed -i "s/#listen_addresses = 'localhost'/listen_addresses = '*'/" /var/lib/pgsql/data/postgresql.conf
systemctl enable postgresql
systemctl start postgresql
"""


class Ec2Stack(Stack):
    def __init__(self, scope: Construct, construct_id: str, *, vpc: ec2.Vpc,
                 db_secret: secretsmanager.Secret, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # --- Security groups ---
        self.bastion_sg = ec2.SecurityGroup(self, "BastionSg", vpc=vpc, allow_all_outbound=True)
        self.postgres_sg = ec2.SecurityGroup(self, "PostgresSg", vpc=vpc, allow_all_outbound=True)
        self.postgres_sg.add_ingress_rule(self.bastion_sg, ec2.Port.tcp(5432), "Bastion to Postgres")
        # MSK Connect / MSK brokers reach Postgres too - open to the VPC CIDR for simplicity
        self.postgres_sg.add_ingress_rule(ec2.Peer.ipv4(vpc.vpc_cidr_block), ec2.Port.tcp(5432), "VPC to Postgres")

        ssm_role = iam.Role(
            self, "SsmInstanceRole",
            assumed_by=iam.ServicePrincipal("ec2.amazonaws.com"),
            managed_policies=[iam.ManagedPolicy.from_aws_managed_policy_name("AmazonSSMManagedInstanceCore")],
        )
        db_secret.grant_read(ssm_role)

        amzn_linux = ec2.MachineImage.latest_amazon_linux2023()

        # --- Bastion (public subnet, SSM only) ---
        self.bastion = ec2.Instance(
            self, "BastionHost",
            vpc=vpc,
            vpc_subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PUBLIC),
            instance_type=ec2.InstanceType.of(ec2.InstanceClass.T3, ec2.InstanceSize.MICRO),
            machine_image=amzn_linux,
            security_group=self.bastion_sg,
            role=ssm_role,
        )

        # --- Postgres "on-prem" box (private subnet, no public IP) ---
        self.postgres = ec2.Instance(
            self, "PostgresHost",
            vpc=vpc,
            vpc_subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS),
            instance_type=ec2.InstanceType.of(ec2.InstanceClass.T3, ec2.InstanceSize.MEDIUM),
            machine_image=amzn_linux,
            security_group=self.postgres_sg,
            role=ssm_role,
            user_data=ec2.UserData.custom(POSTGRES_USER_DATA),
        )

        CfnOutput(self, "PostgresPrivateIp", value=self.postgres.instance_private_ip)
        CfnOutput(self, "BastionInstanceId", value=self.bastion.instance_id)
        CfnOutput(self, "PostgresInstanceId", value=self.postgres.instance_id)
