#!/usr/bin/env python3
"""
deploy_with_gate.py

Gated deployment: the new version only stays live if it passes the
health check and readiness check from config/deployment.yaml.
If a gate fails, it rolls back to the previous version.

Flow:
  1. Initialize (config path)
  2. Load configuration
  3. Get the running container
  4. Start the new version
  5. Health check
  6. Readiness check
  7. Rollback on failure
  8. Deploy again (retry), then report

Usage (run from deployment-scripts/):
  python3 deploy_with_gate.py --image retail-app:v1
  python3 deploy_with_gate.py --image retail-app:faulty
"""

import argparse
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime

import yaml

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CONFIG = os.path.join(SCRIPT_DIR, "..", "config", "deployment.yaml")
LOG_DIR = os.path.join(SCRIPT_DIR, "..", "logs")


class DeployWithGate:
    # ---------- 1. Initialize ----------
    def __init__(self, config_path, new_image, max_attempts=2):
        self.config_path = config_path
        self.config = self.load_config()                     # 2. Configuration

        self.app_name = self.config["app_name"]
        self.port = self.config["port"]
        self.health = self.config["health_check"]
        self.readiness = self.config["readiness_check"]
        self.rollback_cfg = self.config.get("rollback", {})

        self.container_name = self.app_name
        self.backup_name = f"{self.app_name}_previous"
        self.new_image = new_image or f"{self.app_name}:latest"
        self.previous_image = None
        self.max_attempts = max_attempts

        os.makedirs(LOG_DIR, exist_ok=True)
        self.log_path = os.path.join(
            LOG_DIR, f"deploy_{datetime.now():%Y%m%d_%H%M%S}.log"
        )
        self.log(f"Initialized. Config path: {self.config_path}")
        self.log(f"App: {self.app_name} | Port: {self.port} | Image: {self.new_image}")

    # ---------- 2. Load configuration ----------
    def load_config(self):
        if not os.path.exists(self.config_path):
            print(f"Config not found: {self.config_path}")
            sys.exit(1)
        with open(self.config_path) as f:
            data = yaml.safe_load(f)
        return data["deployment"]

    # ---------- helpers ----------
    def log(self, message):
        line = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {message}"
        print(line)
        with open(self.log_path, "a") as f:
            f.write(line + "\n")

    def run(self, cmd):
        r = subprocess.run(cmd, capture_output=True, text=True)
        return r.returncode, r.stdout.strip(), r.stderr.strip()

    def http_status(self, endpoint, timeout):
        url = f"http://localhost:{self.port}{endpoint}"
        try:
            with urllib.request.urlopen(url, timeout=timeout) as resp:
                return resp.status
        except urllib.error.HTTPError as e:
            return e.code
        except Exception:
            return None

    def check(self, name, cfg):
        """Generic gate: endpoint, timeout, retries, interval from config."""
        endpoint = cfg["endpoint"]
        retries = cfg["retries"]
        interval = cfg["interval"]
        timeout = cfg["timeout"]
        self.log(f"{name} check on {endpoint} ({retries} retries, every {interval}s)")
        for attempt in range(1, retries + 1):
            status = self.http_status(endpoint, timeout)
            self.log(f"  attempt {attempt}/{retries}: status={status}")
            if status == 200:
                self.log(f"{name} check PASSED")
                return True
            time.sleep(interval)
        self.log(f"{name} check FAILED")
        return False

    # ---------- 3. Get running container ----------
    def get_running_container(self):
        code, out, _ = self.run([
            "docker", "ps",
            "--filter", f"name=^{self.container_name}$",
            "--format", "{{.ID}} {{.Image}}",
        ])
        if code != 0 or not out:
            self.log("No running container found (first deployment).")
            return None
        container_id, image = out.split()[:2]
        self.previous_image = image
        self.log(f"Running container: {container_id} (image: {image})")
        return container_id

    # ---------- 4. Start new version ----------
    def start_new_version(self, running_id):
        if running_id:
            self.run(["docker", "rm", "-f", self.backup_name])
            self.run(["docker", "stop", self.container_name])
            self.run(["docker", "rename", self.container_name, self.backup_name])
            self.log("Stopped current version and kept it as backup.")

        self.log(f"Starting new version: {self.new_image}")
        code, _, err = self.run([
            "docker", "run", "-d",
            "--name", self.container_name,
            "-p", f"{self.port}:{self.port}",
            self.new_image,
        ])
        if code != 0:
            self.log(f"Failed to start new version: {err}")
            return False
        return True

    # ---------- 5 & 6. Health and readiness ----------
    def health_check(self):
        return self.check("Health", self.health)

    def readiness_check(self):
        return self.check("Readiness", self.readiness)

    # ---------- 7. Rollback ----------
    def rollback(self, had_previous):
        self.run(["docker", "rm", "-f", self.container_name])

        if not (self.rollback_cfg.get("enabled") and self.rollback_cfg.get("on_failure")):
            self.log("Rollback disabled in config. New version removed, nothing restored.")
            return False

        self.log("ROLLING BACK...")
        if not had_previous:
            self.log("No previous version to restore. Service is down.")
            return False

        self.run(["docker", "rename", self.backup_name, self.container_name])
        code, _, err = self.run(["docker", "start", self.container_name])
        if code != 0:
            self.log(f"Rollback failed: {err}")
            return False
        self.log(f"Rollback complete. Restored image: {self.previous_image}")
        return True

    def finish_success(self):
        # keep_previous: true -> keep the old container (stopped) for manual rollback
        if self.rollback_cfg.get("keep_previous"):
            self.log(f"Previous version kept as '{self.backup_name}'.")
        else:
            self.run(["docker", "rm", "-f", self.backup_name])

    # ---------- 8. Deploy (with retry) ----------
    def deploy(self):
        for attempt in range(1, self.max_attempts + 1):
            self.log(f"===== Deployment attempt {attempt}/{self.max_attempts} =====")
            running_id = self.get_running_container()

            if not self.start_new_version(running_id):
                self.rollback(bool(running_id))
                continue

            if self.health_check() and self.readiness_check():
                self.finish_success()
                self.log(f"DEPLOYMENT SUCCEEDED: {self.new_image} is live.")
                return True

            self.log("Gate FAILED. New version is not safe to release.")
            self.rollback(bool(running_id))

        self.log("DEPLOYMENT BLOCKED: all attempts failed. Previous version restored.")
        return False


def main():
    parser = argparse.ArgumentParser(description="Deploy with health/readiness gate")
    parser.add_argument("--config", default=DEFAULT_CONFIG)
    parser.add_argument("--image", help="Docker image to deploy, e.g. retail-app:v1")
    parser.add_argument("--attempts", type=int, default=2)
    args = parser.parse_args()

    deployer = DeployWithGate(args.config, args.image, args.attempts)
    sys.exit(0 if deployer.deploy() else 1)


if __name__ == "__main__":
    main()
