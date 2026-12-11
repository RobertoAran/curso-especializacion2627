# Uso (desde una terminal de WSL/Ubuntu):
#   cd /mnt/d/Clase/curso-especializacion2627/FCIS/t4.3 && source capturas-env.sh
source lab-env.sh
export ID=$(cat ec2-id.txt)
export MFA_ARN=$(cat mfa-arn.txt)
echo "ID=$ID  MFA_ARN=$MFA_ARN"
