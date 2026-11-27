#!/usr/bin/env python3
"""
Tarea 1.3 (UD01) - Despliegue automatizado reproducible de Webmin con boto3.

Uso:
  python webmin_boto3.py setup  [--casa]      # grupo de seguridad + plantilla v1 + v2 (predeterminada)
  python webmin_boto3.py launch webmin-ral-01 # lanza una instancia y espera a que Webmin responda
  python webmin_boto3.py status               # lista las instancias y volúmenes con Aplicacion=webmin
  python webmin_boto3.py cleanup [--todo]     # termina las instancias (y con --todo borra plantilla y SG)

Requisitos:
  pip install boto3
  Credenciales del Learner Lab (AWS Details > AWS CLI) copiadas en
  %USERPROFILE%\\.aws\\credentials (Windows) o ~/.aws/credentials (Linux/Mac).
"""
import argparse
import base64
import ssl
import sys
import time
import urllib.request

import boto3
from botocore.exceptions import ClientError

# ---------------------------------------------------------------- configuración
INICIALES = "ral"          # cambia aquí tus iniciales si hace falta
REGION = "us-east-1"
AZ = "us-east-1a"
SG_NAME = f"webmin-{INICIALES}-sg"
TEMPLATE_NAME = f"webmin-{INICIALES}-template"
RED_INSTITUTO = "213.0.86.0/23"
TAGS = [
    {"Key": "Proyecto", "Value": "UD01"},
    {"Key": "Propietario", "Value": INICIALES},
    {"Key": "Aplicacion", "Value": "webmin"},
]

USER_DATA = f"""#!/bin/bash
# Datos de usuario de {TEMPLATE_NAME} (v2)
set -e

# 1. Nombre de la instancia (etiqueta Name) con IMDSv2
IMDS=http://169.254.169.254/latest
TOKEN=$(curl -s -X PUT $IMDS/api/token \\
  -H "X-aws-ec2-metadata-token-ttl-seconds: 300")
NOMBRE=$(curl -s -H "X-aws-ec2-metadata-token: $TOKEN" \\
  $IMDS/meta-data/tags/instance/Name)

# 2. Nombre de host fijo, aunque cloud-init vuelva a ejecutarse
hostnamectl set-hostname "$NOMBRE"
echo "preserve_hostname: true" > /etc/cloud/cloud.cfg.d/99-hostname.cfg

# 3. Webmin desde su repositorio oficial, sin preguntas
export DEBIAN_FRONTEND=noninteractive
if ! dpkg -s webmin >/dev/null 2>&1; then
  curl -fsSL -o /tmp/webmin-setup-repo.sh \\
    https://raw.githubusercontent.com/webmin/webmin/master/webmin-setup-repo.sh
  sh /tmp/webmin-setup-repo.sh --force
  apt-get install -y --install-recommends webmin
fi

# 4. Contraseña aleatoria de root de Webmin (solo si no existe)
if [ ! -f /root/webmin-pass.txt ]; then
  ( umask 077; openssl rand -base64 12 > /root/webmin-pass.txt )
fi
chmod 600 /root/webmin-pass.txt
/usr/share/webmin/changepass.pl /etc/webmin root "$(cat /root/webmin-pass.txt)"
systemctl restart webmin
"""

ec2 = boto3.client("ec2", region_name=REGION)


# ---------------------------------------------------------------- utilidades
def mi_ip():
    with urllib.request.urlopen("https://checkip.amazonaws.com", timeout=10) as r:
        return r.read().decode().strip()


def vpc_predeterminada():
    vpcs = ec2.describe_vpcs(Filters=[{"Name": "isDefault", "Values": ["true"]}])["Vpcs"]
    if not vpcs:
        sys.exit("No hay VPC predeterminada en la región.")
    return vpcs[0]["VpcId"]


def subred_az(vpc_id):
    subs = ec2.describe_subnets(Filters=[
        {"Name": "vpc-id", "Values": [vpc_id]},
        {"Name": "availability-zone", "Values": [AZ]},
    ])["Subnets"]
    if not subs:
        sys.exit(f"No hay subred en {AZ} dentro de {vpc_id}.")
    return subs[0]["SubnetId"]


def ami_ubuntu_2604():
    """AMI más reciente de Ubuntu Server 26.04 LTS (amd64) de Canonical."""
    try:
        ssm = boto3.client("ssm", region_name=REGION)
        p = "/aws/service/canonical/ubuntu/server/26.04/stable/current/amd64/hvm/ebs-gp3/ami-id"
        return ssm.get_parameter(Name=p)["Parameter"]["Value"]
    except ClientError:
        pass  # sin permiso o parámetro inexistente: buscamos por nombre
    imgs = ec2.describe_images(
        Owners=["099720109477"],  # Canonical
        Filters=[
            {"Name": "name", "Values": ["ubuntu/images/*ubuntu-*-26.04-amd64-server-*"]},
            {"Name": "state", "Values": ["available"]},
        ],
    )["Images"]
    if not imgs:
        sys.exit("No encuentro la AMI de Ubuntu 26.04. Pon el ID a mano en ami_ubuntu_2604().")
    return max(imgs, key=lambda i: i["CreationDate"])["ImageId"]


def regla(puerto, cidr, descripcion):
    return {
        "IpProtocol": "tcp", "FromPort": puerto, "ToPort": puerto,
        "IpRanges": [{"CidrIp": cidr, "Description": descripcion}],
    }


# ---------------------------------------------------------------- setup
def crear_grupo_seguridad(vpc_id, casa):
    existentes = ec2.describe_security_groups(Filters=[
        {"Name": "group-name", "Values": [SG_NAME]},
        {"Name": "vpc-id", "Values": [vpc_id]},
    ])["SecurityGroups"]
    if existentes:
        sg_id = existentes[0]["GroupId"]
        print(f"[=] El grupo {SG_NAME} ya existe: {sg_id}")
    else:
        sg_id = ec2.create_security_group(
            GroupName=SG_NAME,
            Description="Webmin UD01: SSH y 10000 solo desde instituto y casa",
            VpcId=vpc_id,
            TagSpecifications=[{"ResourceType": "security-group",
                                "Tags": TAGS + [{"Key": "Name", "Value": SG_NAME}]}],
        )["GroupId"]
        print(f"[+] Grupo de seguridad creado: {sg_id}")

    reglas = [regla(22, RED_INSTITUTO, "Instituto"), regla(10000, RED_INSTITUTO, "Instituto")]
    if casa:
        ip = f"{mi_ip()}/32"
        reglas += [regla(22, ip, "Casa"), regla(10000, ip, "Casa")]
    for r in reglas:
        try:
            ec2.authorize_security_group_ingress(GroupId=sg_id, IpPermissions=[r])
            print(f"    regla {r['FromPort']} <- {r['IpRanges'][0]['CidrIp']} ({r['IpRanges'][0]['Description']})")
        except ClientError as e:
            if e.response["Error"]["Code"] != "InvalidPermission.Duplicate":
                raise
    return sg_id


def crear_plantilla(sg_id, subnet_id):
    try:
        lt = ec2.describe_launch_templates(LaunchTemplateNames=[TEMPLATE_NAME])["LaunchTemplates"][0]
        print(f"[=] La plantilla {TEMPLATE_NAME} ya existe (predeterminada: v{lt['DefaultVersionNumber']}).")
        return
    except ClientError as e:
        if "NotFound" not in e.response["Error"]["Code"]:
            raise

    ami = ami_ubuntu_2604()
    root = ec2.describe_images(ImageIds=[ami])["Images"][0]["RootDeviceName"]
    print(f"[i] AMI Ubuntu 26.04: {ami} (raíz {root})")

    datos_v1 = {
        "ImageId": ami,
        "InstanceType": "t3.micro",
        "KeyName": "vockey",
        "NetworkInterfaces": [{
            "DeviceIndex": 0, "SubnetId": subnet_id, "Groups": [sg_id],
            "AssociatePublicIpAddress": True, "DeleteOnTermination": True,
        }],
        "BlockDeviceMappings": [{
            "DeviceName": root,
            "Ebs": {"VolumeSize": 8, "VolumeType": "gp3", "Encrypted": True,
                    "DeleteOnTermination": True},
        }],
        "TagSpecifications": [
            {"ResourceType": "instance", "Tags": TAGS},
            {"ResourceType": "volume", "Tags": TAGS},
        ],
        "IamInstanceProfile": {"Name": "LabInstanceProfile"},
        "MetadataOptions": {
            "HttpEndpoint": "enabled",
            "HttpTokens": "required",          # Solo V2
            "InstanceMetadataTags": "enabled", # etiquetas en los metadatos
        },
    }
    lt = ec2.create_launch_template(
        LaunchTemplateName=TEMPLATE_NAME,
        VersionDescription="v1: base sin datos de usuario",
        LaunchTemplateData=datos_v1,
        TagSpecifications=[{"ResourceType": "launch-template", "Tags": TAGS}],
    )["LaunchTemplate"]
    print(f"[+] Plantilla creada: {lt['LaunchTemplateId']} (v1)")

    v2 = ec2.create_launch_template_version(
        LaunchTemplateName=TEMPLATE_NAME,
        SourceVersion="1",
        VersionDescription="v2: instalación de Webmin",
        LaunchTemplateData={"UserData": base64.b64encode(USER_DATA.encode()).decode()},
    )["LaunchTemplateVersion"]["VersionNumber"]
    ec2.modify_launch_template(LaunchTemplateName=TEMPLATE_NAME, DefaultVersion=str(v2))
    print(f"[+] Versión {v2} creada y marcada como predeterminada")


def cmd_setup(args):
    vpc = vpc_predeterminada()
    subnet = subred_az(vpc)
    print(f"[i] VPC {vpc}, subred {subnet} ({AZ})")
    sg = crear_grupo_seguridad(vpc, args.casa)
    crear_plantilla(sg, subnet)


# ---------------------------------------------------------------- launch
def cmd_launch(args):
    inicio = time.time()
    inst = ec2.run_instances(
        LaunchTemplate={"LaunchTemplateName": TEMPLATE_NAME, "Version": "$Default"},
        MinCount=1, MaxCount=1,
        # Al indicar etiquetas de instancia se sustituyen las de la plantilla: van todas.
        TagSpecifications=[{"ResourceType": "instance",
                            "Tags": TAGS + [{"Key": "Name", "Value": args.nombre}]}],
    )["Instances"][0]
    iid = inst["InstanceId"]
    print(f"[+] Lanzada {args.nombre}: {iid}. Esperando a 'running'...")
    ec2.get_waiter("instance_running").wait(InstanceIds=[iid])

    ip = ec2.describe_instances(InstanceIds=[iid])["Reservations"][0]["Instances"][0].get("PublicIpAddress")
    print(f"[i] IP pública: {ip}. Esperando a que Webmin responda (unos minutos)...")

    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE  # Webmin usa certificado autofirmado
    while True:
        try:
            urllib.request.urlopen(f"https://{ip}:10000", context=ctx, timeout=5)
            break
        except urllib.error.HTTPError:
            break  # responde aunque sea con un código HTTP: ya está levantado
        except Exception:
            time.sleep(10)
            print("    ...", end="", flush=True)

    mins = (time.time() - inicio) / 60
    print(f"\n[OK] Webmin disponible en https://{ip}:10000  ({mins:.1f} min desde el lanzamiento)")
    print(f"     Contraseña: ssh -i labsuser.pem ubuntu@{ip} 'sudo cat /root/webmin-pass.txt'")


# ---------------------------------------------------------------- status / cleanup
FILTRO_APP = [{"Name": "tag:Aplicacion", "Values": ["webmin"]}]
VIVAS = {"Name": "instance-state-name", "Values": ["pending", "running", "stopping", "stopped"]}


def instancias_vivas():
    res = ec2.describe_instances(Filters=FILTRO_APP + [VIVAS])["Reservations"]
    return [i for r in res for i in r["Instances"]]


def cmd_status(_args):
    insts = instancias_vivas()
    if not insts:
        print("Instancias: []")
    for i in insts:
        nombre = next((t["Value"] for t in i.get("Tags", []) if t["Key"] == "Name"), "-")
        print(f"{i['InstanceId']}  {nombre:20} {i['State']['Name']:10} {i.get('PublicIpAddress', '-')}")
    vols = ec2.describe_volumes(Filters=FILTRO_APP)["Volumes"]
    print("Volúmenes:", [v["VolumeId"] for v in vols])


def cmd_cleanup(args):
    ids = [i["InstanceId"] for i in instancias_vivas()]
    if ids:
        ec2.terminate_instances(InstanceIds=ids)
        print(f"[-] Terminando {ids}...")
        ec2.get_waiter("instance_terminated").wait(InstanceIds=ids)
    if args.todo:
        try:
            ec2.delete_launch_template(LaunchTemplateName=TEMPLATE_NAME)
            print(f"[-] Plantilla {TEMPLATE_NAME} borrada")
        except ClientError as e:
            print(f"    plantilla: {e.response['Error']['Code']}")
        try:
            ec2.delete_security_group(GroupName=SG_NAME)
            print(f"[-] Grupo {SG_NAME} borrado")
        except ClientError as e:
            print(f"    grupo: {e.response['Error']['Code']}")
    cmd_status(args)


# ---------------------------------------------------------------- main
if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Tarea 1.3 Webmin con boto3")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("setup"); s.add_argument("--casa", action="store_true",
                                                help="añade también reglas 'Casa' con tu IP actual")
    l = sub.add_parser("launch"); l.add_argument("nombre", help="p. ej. webmin-ral-01")
    sub.add_parser("status")
    c = sub.add_parser("cleanup"); c.add_argument("--todo", action="store_true",
                                                  help="borra también plantilla y grupo de seguridad")
    a = p.parse_args()
    {"setup": cmd_setup, "launch": cmd_launch, "status": cmd_status, "cleanup": cmd_cleanup}[a.cmd](a)