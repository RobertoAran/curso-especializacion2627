#!/bin/bash
# Reto 7.1: segunda VPC con servidor web, solo con AWS CLI.
# Uso: bash reto.sh      Limpieza: bash reto_limpieza.sh
set -euo pipefail
export AWS_DEFAULT_REGION=us-east-1 AWS_PAGER="" MSYS_NO_PATHCONV=1
aws() { command aws "$@" | tr -d '\r'; }   # Git Bash en Windows: quita el CR
tag() { echo "ResourceType=$1,Tags=[{Key=Name,Value=$2}]"; }

# No duplicar la red si ya existe
EXISTE=$(aws ec2 describe-vpcs --filters Name=tag:Name,Values=vpc-reto \
  --query 'length(Vpcs)' --output text)
[ "$EXISTE" = "0" ] || { echo "vpc-reto ya existe: ejecuta reto_limpieza.sh"; exit 1; }

# Red
VPC=$(aws ec2 create-vpc --cidr-block 10.30.0.0/16 \
  --tag-specifications "$(tag vpc vpc-reto)" --query Vpc.VpcId --output text)
aws ec2 wait vpc-available --vpc-ids "$VPC"
aws ec2 modify-vpc-attribute --vpc-id "$VPC" --enable-dns-hostnames
SN=$(aws ec2 create-subnet --vpc-id "$VPC" --cidr-block 10.30.1.0/24 \
  --availability-zone us-east-1a --tag-specifications "$(tag subnet sn-reto)" \
  --query Subnet.SubnetId --output text)
aws ec2 modify-subnet-attribute --subnet-id "$SN" --map-public-ip-on-launch
IGW=$(aws ec2 create-internet-gateway \
  --tag-specifications "$(tag internet-gateway igw-reto)" \
  --query InternetGateway.InternetGatewayId --output text)
aws ec2 attach-internet-gateway --internet-gateway-id "$IGW" --vpc-id "$VPC"
RT=$(aws ec2 create-route-table --vpc-id "$VPC" \
  --tag-specifications "$(tag route-table rt-reto)" \
  --query RouteTable.RouteTableId --output text)
aws ec2 create-route --route-table-id "$RT" --destination-cidr-block 0.0.0.0/0 \
  --gateway-id "$IGW" > /dev/null
aws ec2 associate-route-table --route-table-id "$RT" --subnet-id "$SN" > /dev/null

# Security Group: 80 abierto, 22 solo desde mi IP
MI_IP=$(curl -fsS https://checkip.amazonaws.com | tr -d '\r\n')
SG=$(aws ec2 create-security-group --group-name sgr-reto \
  --description "Servidor web reto" --vpc-id "$VPC" --query GroupId --output text)
aws ec2 authorize-security-group-ingress --group-id "$SG" \
  --protocol tcp --port 80 --cidr 0.0.0.0/0 > /dev/null
aws ec2 authorize-security-group-ingress --group-id "$SG" \
  --protocol tcp --port 22 --cidr "$MI_IP/32" > /dev/null

# Instancia con User Data
UD='#!/bin/bash
exec > /var/log/userdata-reto.log 2>&1
set -x
dnf install -y httpd
echo "<h1>Servidor reto: $(hostname -f)</h1>" > /var/www/html/index.html
systemctl enable --now httpd'
AMI=$(aws ssm get-parameter \
  --name /aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64 \
  --query Parameter.Value --output text)
ID=$(aws ec2 run-instances --image-id "$AMI" --instance-type t3.micro \
  --key-name vockey --subnet-id "$SN" --security-group-ids "$SG" \
  --metadata-options HttpTokens=required --user-data "$UD" \
  --tag-specifications "$(tag instance ec2-reto)" \
  --query 'Instances[0].InstanceId' --output text)
aws ec2 wait instance-running --instance-ids "$ID"
IP=$(aws ec2 describe-instances --instance-ids "$ID" \
  --query 'Reservations[0].Instances[0].PublicIpAddress' --output text)
echo "VPC=$VPC SUBRED=$SN IGW=$IGW RT=$RT SG=$SG"
echo "INSTANCIA=$ID IP=$IP"

# Comprobacion: espera a que Apache responda
for i in $(seq 1 30); do
  if curl -fs -m 5 "http://$IP"; then echo "OK: http://$IP"; exit 0; fi
  sleep 10
done
echo "ERROR: la web no responde en http://$IP"; exit 1
