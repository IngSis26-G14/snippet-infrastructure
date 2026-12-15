"""Validate public deployment inputs and render only non-secret configs."""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path
from urllib.parse import urlparse


def check(name, pattern):
    value = os.environ.get(name, "")
    if not re.fullmatch(pattern, value):
        raise SystemExit(f"Invalid or missing {name}")
    return value


parser = argparse.ArgumentParser()
parser.add_argument("--swarm", action="store_true", help="emit public Docker config name assignments")
args = parser.parse_args()
environment = check("DEPLOY_ENV", "dev|prod")
check("RELEASE_ID", "[A-Za-z0-9_-]{1,40}")
check("SECRET_REVISION", "[0-9]+")
for name, repo in [("UI", "printscript-ui"), ("AUTH", "auth-service"),
                   ("PRINTSCRIPT", "printscript-service"), ("SNIPPET", "snippetservice")]:
    check(name + "_IMAGE", rf"ghcr\.io/ingsis26-g14/{repo}@sha256:[a-f0-9]{{64}}")

hostname = r"(?:[a-z0-9][a-z0-9-]*\.)+[a-z]{2,}"
domain = check("DOMAIN", hostname)
issuer = check("AUTH0_ISSUER_URI", "https://" + hostname + "/")
settings = {
    "domain": urlparse(issuer).hostname,
    "clientId": check("AUTH0_CLIENT_ID", "[A-Za-z0-9_-]+"),
    "audience": check("AUTH0_AUDIENCE", r"\S+"),
}
check("AUTH0_CLAIMS_NAMESPACE", r"\S+")
out = Path("deploy/generated")
out.mkdir(exist_ok=True)
template = Path("nginx/https.conf.template").read_text()
(out / "gateway.conf").write_text(template.replace("DOMAIN_NAME", domain))
public_config = out / "auth-settings.json"
public_config.write_text(json.dumps(settings))
# The CI mount masks the file permissions set during the UI image build.
public_config.chmod(0o644)

if args.swarm:
    # Hash exactly the bytes mounted by Swarm. Keep the longest name below
    # Docker's 64-character limit, including the environment and logical key.
    configs = {
        "nginx_start": Path("nginx/start.sh"),
        "nginx_main": Path("nginx/swarm.conf"),
        "gateway": out / "gateway.conf",
        "auth_settings": public_config,
        "telemetry_logback": Path("observability/logback.xml"),
        "telemetry_vector": Path("observability/vector.yaml"),
        "telemetry_nginx": Path("observability/nginx.conf"),
    }
    for key, path in configs.items():
        digest = hashlib.sha256(path.read_bytes()).hexdigest()[:40]
        print(f"{key.upper()}_CONFIG={environment}_{key}_{digest}")
