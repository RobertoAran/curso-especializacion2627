#!/bin/bash
# Borra solo lo creado por reto.sh (todo lo que hay dentro de vpc-reto).
set -euo pipefail
export AWS_DEFAULT_REGION=us-east-1 AWS_PAGER=""
aws() { command aws "$@" | tr -d '\r'; }
VPC=$(aws ec2 describe-vpcs --filters Name=tag:Name,Values=vpc-reto Name=cidr,Values=10.30.0.0/16 \
  --query 'Vpcs[].VpcId' --output text)
[ "$(echo $VPC | wc -w)" -eq 1 ] || { echo "Se esperaba una unica vpc-reto: '$VPC'"; exit 1; }
F="Name=vpc-id,Values=$VPC"
IDS=$(aws ec2 describe-instances --filters $F \
  Name=instance-state-name,Values=pending,running,stopping,stopped \
  --query 'Reservations[].Instances[].InstanceId' --output text)
if [ -n "$IDS" ]; then
  aws ec2 terminate-instances --instance-ids $IDS > /dev/null
  aws ec2 wait instance-terminated --instance-ids $IDS
fi
for x in $(aws ec2 describe-security-groups --filters $F Name=group-name,Values=sgr-reto --query 'SecurityGroups[].GroupId' --output text); do aws ec2 delete-security-group --group-id $x; done
for x in $(aws ec2 describe-subnets --filters $F --query 'Subnets[].SubnetId' --output text); do aws ec2 delete-subnet --subnet-id $x; done
for x in $(aws ec2 describe-internet-gateways --filters Name=attachment.vpc-id,Values=$VPC --query 'InternetGateways[].InternetGatewayId' --output text); do
  aws ec2 detach-internet-gateway --internet-gateway-id $x --vpc-id $VPC
  aws ec2 delete-internet-gateway --internet-gateway-id $x
done
for x in $(aws ec2 describe-route-tables --filters $F Name=tag:Name,Values=rt-reto --query 'RouteTables[].RouteTableId' --output text); do aws ec2 delete-route-table --route-table-id $x; done
aws ec2 delete-vpc --vpc-id $VPC
echo "Eliminada $VPC"
