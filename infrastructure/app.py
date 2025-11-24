#!/usr/bin/env python3
from aws_cdk import (
    App,
    Stack,
    Environment,
    aws_ec2 as ec2,
    aws_iam as iam,
    aws_ssm as ssm,
    aws_ecr as ecr,
    CfnOutput,
)
from constructs import Construct
import os

class TrailChatAppStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # Create VPC
        vpc = ec2.Vpc(self, "TrailChatAppVPC",
            max_azs=2,
            nat_gateways=1
        )

        # Create security group
        security_group = ec2.SecurityGroup(self, "TrailChatAppSG",
            vpc=vpc,
            description="Security group for Trail Chat application",
            allow_all_outbound=True
        )
        
        # Allow inbound HTTP and HTTPS
        security_group.add_ingress_rule(
            ec2.Peer.any_ipv4(),
            ec2.Port.tcp(80),
            "Allow HTTP"
        )
        security_group.add_ingress_rule(
            ec2.Peer.any_ipv4(),
            ec2.Port.tcp(443),
            "Allow HTTPS"
        )

        security_group.add_ingress_rule(
            ec2.Peer.any_ipv4(),
            ec2.Port.tcp(3000),
            "Allow HTTP on port 3000"
        )

        # Create IAM role for EC2 with access to ECR and SSM Parameter Store
        role = iam.Role(self, "TrailChatAppRole",
            assumed_by=iam.ServicePrincipal("ec2.amazonaws.com")
        )
        role.add_managed_policy(
            iam.ManagedPolicy.from_aws_managed_policy_name("AmazonSSMManagedInstanceCore")
        )
        
        # Attach the managed policy for read-only access to Parameter Store
        role.add_managed_policy(iam.ManagedPolicy.from_aws_managed_policy_name("AmazonSSMReadOnlyAccess"))

        # Attach the managed policy for read-only access to ECR (if only pulling images)
        role.add_managed_policy(iam.ManagedPolicy.from_aws_managed_policy_name("AmazonEC2ContainerRegistryReadOnly"))
        
        # Add S3 access for data backups
        role.add_managed_policy(iam.ManagedPolicy.from_aws_managed_policy_name("AmazonS3FullAccess"))

        # Reference existing ECR repository
        repository = ecr.Repository.from_repository_attributes(self, "ExistingTrailChatAppRepository",
            repository_name="trail-chat-repository",
            repository_arn="arn:aws:ecr:us-east-2:436717628222:repository/trail-chat-repository"
        )

        # Create EC2 instance
        instance = ec2.Instance(self, "TrailChatAppInstance",
            vpc=vpc,
            vpc_subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PUBLIC),
            instance_type=ec2.InstanceType("t3.small"),
            machine_image=ec2.AmazonLinuxImage(
                generation=ec2.AmazonLinuxGeneration.AMAZON_LINUX_2
            ),
            security_group=security_group,
            role=role,
            user_data=ec2.UserData.for_linux()
        )

        ecr_domain = repository.repository_uri.split("/")[0]
        region = Stack.of(self).region

        # EC2 UserData commands to install Docker, AWS CLI, and run the Docker container from ECR
        instance.user_data.add_commands(
            "yum update -y",
            "yum install -y docker git aws-cli",
            "service docker start",
            "chkconfig docker on",
            "sleep 10",
            f"aws ecr get-login-password --region {region} | docker login --username AWS --password-stdin {ecr_domain} || exit 1",
            f"docker pull {repository.repository_uri}:latest || exit 1",
            f'docker run -d --name trail-chat --restart unless-stopped -p 3000:3000 -e AWS_REGION={region} {repository.repository_uri}:latest'
        )


        # Output the instance public IP
        CfnOutput(self, "InstancePublicIP",
            value=instance.instance_public_ip,
            description="Public IP of the Trail Chat application instance"
        )

app = App()
TrailChatAppStack(app, "TrailChatAppStack",
    env=Environment(
        account="436717628222",
        region="us-east-2"
    )
)
app.synth()
