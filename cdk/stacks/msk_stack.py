"""MSK cluster for the iot-events / cdc.public.iot_events topics.

Kafka Connect itself is expected to run as MSK Connect (fully managed) -
see kafka-connect/*.json for the connector configs to upload once this
cluster exists. MSK Connect custom plugins (JDBC driver, Debezium, Snowflake
connector jars) must be zipped and uploaded to S3 by hand; CDK can create the
CfnCustomPlugin/CfnConnector resources once you have those S3 URIs, but the
jars themselves aren't something to generate here."""
from aws_cdk import Stack, CfnOutput
from aws_cdk import aws_ec2 as ec2
from aws_cdk import aws_msk as msk
from constructs import Construct


class MskStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, *, vpc: ec2.Vpc,
                 connect_sg: ec2.SecurityGroup, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        msk_sg = ec2.SecurityGroup(self, "MskSg", vpc=vpc, allow_all_outbound=True)
        msk_sg.add_ingress_rule(connect_sg, ec2.Port.tcp(9092), "Postgres/Connect to MSK plaintext")
        msk_sg.add_ingress_rule(connect_sg, ec2.Port.tcp(9094), "Postgres/Connect to MSK TLS")

        private_subnet_ids = vpc.select_subnets(
            subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS
        ).subnet_ids

        self.cluster = msk.CfnCluster(
            self, "IotMskCluster",
            cluster_name="iot-hackathon-msk",
            kafka_version="3.6.0",
            number_of_broker_nodes=2,
            broker_node_group_info=msk.CfnCluster.BrokerNodeGroupInfoProperty(
                instance_type="kafka.t3.small",
                client_subnets=private_subnet_ids,
                security_groups=[msk_sg.security_group_id],
                storage_info=msk.CfnCluster.StorageInfoProperty(
                    ebs_storage_info=msk.CfnCluster.EBSStorageInfoProperty(volume_size=100)
                ),
            ),
            encryption_info=msk.CfnCluster.EncryptionInfoProperty(
                encryption_in_transit=msk.CfnCluster.EncryptionInTransitProperty(
                    client_broker="TLS_PLAINTEXT", in_cluster=True
                )
            ),
        )

        CfnOutput(self, "MskClusterArn", value=self.cluster.attr_arn)
