<p align="center">
  <img src="https://capsule-render.vercel.app/api?type=waving&color=0:0f172a,50:1e3a8a,100:0891b2&height=260&section=header&text=Retail%20Release%20Gatekeeper&fontSize=48&fontColor=ffffff&fontAlignY=38&desc=Gated%20deployment%20%7C%20Health%20%26%20readiness%20checks%20%7C%20Automatic%20rollback&descSize=18&descAlignY=58" alt="Retail Release Gatekeeper" width="100%"/>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.x-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python"/>
  <img src="https://img.shields.io/badge/Docker-Containers-2496ED?style=for-the-badge&logo=docker&logoColor=white" alt="Docker"/>
  <img src="https://img.shields.io/badge/Flask-Retail_App-000000?style=for-the-badge&logo=flask&logoColor=white" alt="Flask"/>
  <img src="https://img.shields.io/badge/DevSecOps-Release_Gating-10B981?style=for-the-badge" alt="DevSecOps"/>
  <img src="https://img.shields.io/badge/Rollback-Automatic-F59E0B?style=for-the-badge" alt="Automatic rollback"/>
</p>

<p align="center">
  <a href="https://www.linkedin.com/in/farhad-ali-zahid-99a846446">
    <img src="https://img.shields.io/badge/LinkedIn-Farhad_Ali_Zahid-0A66C2?style=for-the-badge&logo=linkedin&logoColor=white" alt="LinkedIn"/>
  </a>
</p>

<p align="center">
  <b>Stop bad releases before they reach your customers.</b><br/>
  A gated deployment pipeline with health checks, readiness checks and automatic rollback.
</p>

---

## 📖 Overview

**Retail Release Gatekeeper** is a hands-on DevOps lab. A Python deployment script starts a new version of a Flask retail app in Docker, then runs a **health check** and a **readiness check**.

- ✅ Both gates pass: the new version goes live.
- ❌ Either gate fails: the new version is removed and the **previous version is restored automatically**.

To prove it works, the project ships two versions of the app: a good one and a deliberately broken one.

## ⚙️ How it works

```mermaid
flowchart TD
    A[Initialize with config path] --> B[Load deployment.yaml]
    B --> C[Find running container]
    C --> D[Start new version]
    D --> E{Health check}
    E -- pass --> F{Readiness check}
    E -- fail --> R[Rollback to previous version]
    F -- pass --> G[✅ Release is live]
    F -- fail --> R
    R --> H[Retry deployment]
    H --> I[🚫 Report: deployment blocked]
```

| Step | What happens |
|---|---|
| 1. Initialize | Takes the config path and the image to deploy |
| 2. Load configuration | Reads gate rules from `config/deployment.yaml` |
| 3. Get running container | Finds the current version so it can be restored |
| 4. Start new version | Stops the old container (kept as backup) and starts the new image |
| 5. Health check | Calls `/health` with the configured timeout, retries and interval |
| 6. Readiness check | Calls `/ready` with its own retries and interval |
| 7. Rollback | On failure, removes the new container and restarts the previous one |
| 8. Deploy again | Retries the deployment, then reports success or blocked |

## 🗂️ Project structure

```
retail-release-gatekeeper/
├── app/
│   ├── Dockerfile
│   ├── retail_app.py            # good version
│   └── retail_app_faulty.py     # intentionally broken version
├── config/
│   └── deployment.yaml          # gate rules and rollback settings
├── deployment-scripts/
│   └── deploy_with_gate.py      # the gated deployment script
├── logs/                        # one log file per deployment run
└── README.md
```

## 🔧 Configuration

`config/deployment.yaml`:

```yaml
deployment:
  app_name: retail-app
  port: 5000
  health_check:
    endpoint: /health
    timeout: 5
    retries: 3
    interval: 2
  readiness_check:
    endpoint: /ready
    timeout: 5
    retries: 5
    interval: 3
  rollback:
    enabled: true
    on_failure: true
    keep_previous: true
```

| Setting | Meaning |
|---|---|
| `app_name` | Container name |
| `port` | Port the app listens on |
| `health_check` / `readiness_check` | Endpoint, per-request timeout (s), retries, wait between retries (s) |
| `rollback.enabled` | Turn rollback on or off |
| `rollback.on_failure` | Roll back when a gate fails |
| `rollback.keep_previous` | Keep the old container as `<app_name>_previous` after a successful deploy |

## 📦 Requirements

- Linux host with Docker installed
- Python 3
- PyYAML: `pip install pyyaml`

## 🚀 Usage

Build the images (the faulty one must run `retail_app_faulty.py`):

```bash
docker build -t retail-app:v1 ./app
docker build -t retail-app:faulty ./app
```

Run the deployments from `deployment-scripts/`:

```bash
cd deployment-scripts

# 1. Good version: gates pass, release goes live
python3 deploy_with_gate.py --image retail-app:v1

# 2. Faulty version: gate fails, rollback to v1
python3 deploy_with_gate.py --image retail-app:faulty
```

| Flag | Description | Default |
|---|---|---|
| `--image` | Docker image to deploy | `<app_name>:latest` |
| `--config` | Path to the config file | `../config/deployment.yaml` |
| `--attempts` | Number of deployment attempts | `2` |

The script exits with code `0` on success and `1` when the deployment is blocked, so it can act as a gate in a CI/CD pipeline.

## 🧪 Expected results

| Version | Outcome |
|---|---|
| `retail-app:v1` (good) | Health check passed, readiness check passed, **DEPLOYMENT SUCCEEDED** |
| `retail-app:faulty` (broken) | Gate failed, **ROLLING BACK**, previous version restored, **DEPLOYMENT BLOCKED** |

Every run writes a timestamped log to `logs/`, for example `deploy_20261129_163500.log`.

## 🎯 What this demonstrates

- 🚦 Release gating with health and readiness checks
- ♻️ Automatic rollback with no manual intervention
- 🧩 Config-driven deployment rules, no hardcoded values
- 🔐 Safe release practices used in real DevSecOps and MLOps pipelines

## 👤 Author

**Farhad Ali Zahid**

[![LinkedIn](https://img.shields.io/badge/Connect_on-LinkedIn-0A66C2?style=flat-square&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/farhad-ali-zahid-99a846446)

<p align="center">⭐ If you found this useful, give the repo a star!</p>

<p align="center">
  <img src="https://capsule-render.vercel.app/api?type=waving&color=0:0891b2,50:1e3a8a,100:0f172a&height=120&section=footer" width="100%" alt="footer"/>
</p>
