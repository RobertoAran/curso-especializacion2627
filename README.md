# Curso de Especialización en Recursos y Servicios en la Nube · 2026/27

Prácticas, scripts y memorias del **Curso de Especialización en Recursos y Servicios en la Nube** (IES Juan de Garay, Valencia).
Casi todo el trabajo se hace sobre **AWS** (AWS Academy Learner Lab) y sobre emuladores locales.

> ⚠️ Todos los recursos (IPs, IDs de instancias, ARNs, cuentas) son de **laboratorio** y ya no existen.
> Los scripts crean recursos reales en AWS: revísalos antes de lanzarlos y **destruye** lo que crees para no gastar crédito.

## 🧰 Tecnologías

![AWS](https://img.shields.io/badge/AWS-232F3E?logo=amazonwebservices&logoColor=white)
![Python](https://img.shields.io/badge/Boto3-3776AB?logo=python&logoColor=white)
![Bash](https://img.shields.io/badge/AWS%20CLI%20%2F%20Bash-4EAA25?logo=gnubash&logoColor=white)
![CloudFormation](https://img.shields.io/badge/CloudFormation-FF4F8B?logo=amazonwebservices&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)
![Prometheus](https://img.shields.io/badge/Prometheus-E6522C?logo=prometheus&logoColor=white)
![Grafana](https://img.shields.io/badge/Grafana-F46800?logo=grafana&logoColor=white)
![GitHub Actions](https://img.shields.io/badge/GitHub%20Actions-2088FF?logo=githubactions&logoColor=white)

- **Cómputo:** EC2 (tipos de instancia, user data, bastión / ProxyJump), ELB
- **Redes:** VPC, subredes públicas y privadas, Internet Gateway, NAT Gateway, tablas de rutas, NACL, Security Groups y VPC Endpoints
- **Almacenamiento:** S3 (ACL, políticas, web estática), EBS y EFS
- **Seguridad:** IAM (usuarios, grupos, políticas, MFA, `Deny` explícito)
- **Infraestructura como código:** Boto3, AWS CLI y CloudFormation
- **Observabilidad:** CloudWatch (métricas y alarmas), Prometheus y Grafana
- **CI/CD:** GitHub Actions con despliegue en GitHub Pages

## 📂 Estructura

| Carpeta | Módulo | Contenido destacado |
|---|---|---|
| [`FCIS/`](FCIS) | Fundamentos y Configuración Inicial de Servicios en la Nube | Análisis de un centro de datos; VPC pública/privada con bastión, NACL y alarmas CloudWatch (T4.1); IAM y MFA (T4.2, T4.3, con un emulador local en Docker) |
| [`ARN/`](ARN) | _TODO: nombre del módulo_ | Creación de redes públicas, salida a Internet (IGW) y redes público-privadas, con AWS CLI y Boto3 (scripts para crear **y destruir** el entorno) |
| [`ARCN/`](ARCN) | _TODO: nombre del módulo_ | Cambio del tipo de instancia EC2, WordPress en dos capas, despliegue automatizado de Webmin y monitorización reproducible de un servidor web |
| [`ABDN/`](ABDN) | _TODO: nombre del módulo_ | S3 (introducción, gestión de accesos, web estática), volúmenes EBS con CloudFormation y extras con EFS y Boto3 |
| [`DSAN/`](DSAN) | _TODO: nombre del módulo_ | Ecosistema con ELB en Boto3, plantillas de CloudFormation, Prometheus, Grafana (T3.2) y un pipeline CI/CD (submódulo) |
| [`gameday/`](gameday) | AWS GameDay | Apuntes de los retos (Network Foundations, Storage Security, Operational Readiness). Es un submódulo |
| [`scripts/`](scripts) | — | Scripts Boto3 sueltos y reutilizables |

### Convención de nombres

- **Módulos** en mayúsculas: `ABDN`, `ARCN`, `ARN`, `DSAN`, `FCIS`
- **Tareas** como `T<unidad>.<número>`: por ejemplo, `FCIS/T4.1` es la tarea 1 de la unidad 4
- **El resto de carpetas** en minúsculas con guiones (`extras/`, `capturas/`, `elb-boto3/`…)

Cada práctica suele traer:
- la **memoria en PDF** (se puede leer directamente en GitHub) y su fuente `.odt`;
- los **scripts** (`.sh`, `.py`) o las **plantillas** (`.yaml`) necesarios para reproducirla;
- una carpeta `capturas/` con las evidencias.

## 🔗 Submódulos

Este repositorio incluye dos repos aparte como submódulos de Git:

- [`DSAN/cicd-login-app`](https://github.com/RobertoAran/login-app-cicd): aplicación de login con CI (ESLint, Stylelint, html-validate, Jest) y CD en GitHub Pages
- [`gameday`](https://github.com/RobertoAran/GameDay2026): material del AWS GameDay

Para clonarlo todo:

```bash
git clone --recurse-submodules https://github.com/RobertoAran/curso-especializacion2627.git
# o, si ya lo tienes clonado:
git submodule update --init --recursive
```

## ▶️ Cómo usar los scripts

Necesitas la AWS CLI y/o Python 3 con `boto3`, y credenciales del Learner Lab en `~/.aws/credentials`:

```bash
pip install boto3
aws sts get-caller-identity   # comprueba que las credenciales funcionan
```

Las claves `.pem`, las semillas MFA y demás secretos **no se suben** al repositorio (mira el [`.gitignore`](.gitignore)). Descarga tu propia clave desde el laboratorio.

## 👤 Autor

**Roberto Aranda López** · [GitHub](https://github.com/RobertoAran)
