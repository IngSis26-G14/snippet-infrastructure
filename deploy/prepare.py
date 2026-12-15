"""Validate public deployment inputs and render only non-secret configs."""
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


check("DEPLOY_ENV", "dev|prod")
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
