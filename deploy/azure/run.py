"""Submit one Managed Run Command. Only public configuration crosses ARM."""
import json
import os
from pathlib import Path
import re
import secrets
import shlex
import subprocess
import sys
import tempfile
import time

from policy import REPO, manifest, require

API = "2025-04-01"
UUID = r"[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}"
PUBLIC = {
    "DOMAIN": r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?[.]duckdns[.]org",
    "AUTH0_ISSUER_URI": r"https://(?:[a-z0-9][a-z0-9-]*[.])+[a-z]{2,}/",
    "AUTH0_CLIENT_ID": r"[a-zA-Z0-9_-]+",
    "AUTH0_AUDIENCE": r"[a-zA-Z0-9_./:~-]+",
    "AUTH0_CLAIMS_NAMESPACE": r"[a-zA-Z0-9_./:~-]+",
    "SECRET_REVISION": r"[0-9]+",
    "ENABLE_NEW_RELIC": "true",
    "NR_ACCOUNT": r"[0-9]+",
    "NR_REVISION": r"[0-9]+",
    "NR_REGION": "eu|us",
}


def setting(key, pattern):
    value = os.environ.get(key, "")
    require(len(value) <= 255 and re.fullmatch(pattern, value), "Missing or invalid " + key)
    return value


def inputs():
    for key in ["AZURE_SUBSCRIPTION_ID", "AZURE_TENANT_ID", "AZURE_CLIENT_ID", "AZURE_VM_ID"]:
        setting(key, UUID)
    public = {key: setting(key, pattern) for key, pattern in PUBLIC.items()}
    public["DEPLOY_ENV"] = setting("DEPLOY_ENV", "dev|prod")
    public["RELEASE_ID"] = setting("GITHUB_RUN_ID", "[0-9]{1,20}") + "-" + setting("GITHUB_RUN_ATTEMPT", "1")
    return {**manifest(), **public}


def cli(*args):
    # Never forward Azure responses, guest streams or exception payloads into Actions.
    try:
        res = subprocess.run(["az", *args, "--only-show-errors", "-o", "json"],
                             capture_output=True, timeout=90, check=False)
    except subprocess.TimeoutExpired:
        raise SystemExit("Azure CLI timeout. Inspect the manager before retrying.") from None
    require(res.returncode == 0, "Azure CLI failed. Check identity, RBAC and command status.")
    try:
        result = json.loads(res.stdout)
    except ValueError:
        raise SystemExit("Incomplete Azure response") from None
    require(isinstance(result, dict), "Unexpected Azure response")
    return result


def arm(resource, *, body=None, expand=False):
    url = "https://management.azure.com" + resource + "?api-version=" + API
    if expand:
        url += "&$expand=instanceView"
    if body is None:
        return cli("rest", "--method", "get", "--url", url)
    with tempfile.TemporaryDirectory() as tmp:
        request = Path(tmp, "command.json")
        request.write_text(json.dumps(body))
        return cli("rest", "--method", "put", "--url", url, "--body", "@" + str(request),
                   "--headers", "Content-Type=application/json")


def target(name):
    subscription = os.environ["AZURE_SUBSCRIPTION_ID"]
    account = cli("account", "show")
    require(account.get("id") == subscription and account.get("tenantId") == os.environ["AZURE_TENANT_ID"]
            and account.get("user", {}).get("name") == os.environ["AZURE_CLIENT_ID"]
            and account["user"].get("type") == "servicePrincipal", "Wrong Azure login")
    vm_id = (f"/subscriptions/{subscription}/resourceGroups/rg-snippet-{name}"
             f"/providers/Microsoft.Compute/virtualMachines/snippet-{name}")
    vm = arm(vm_id)
    props = vm.get("properties", {})
    tags = vm.get("tags", {})
    require(vm.get("id", "").lower() == vm_id.lower() and vm.get("name") == "snippet-" + name
            and props.get("vmId") == os.environ["AZURE_VM_ID"] and props.get("provisioningState") == "Succeeded"
            and tags.get("application") == "snippet-searcher" and tags.get("environment") == name
            and re.fullmatch("[a-z0-9]+", vm.get("location", "")), "Unexpected Azure VM")
    return vm_id, vm["location"]


def guest_script(settings, sha, tree, marker):
    # No shell interpolation of arbitrary workflow input. The script is visible
    # to ARM readers. This allowlist must only contain public values.
    values = " ".join(k + "=" + shlex.quote(v) for k, v in sorted(settings.items()))
    return f"""#!/bin/sh
set -eu
umask 077
exec 3>&1
exec >/dev/null 2>&1
test "$(id -u)" = 0
test "$(hostname -s)" = "snippet-{settings['DEPLOY_ENV']}"
test "$(curl --noproxy '*' -fsS --max-time 10 -H Metadata:true 'http://169.254.169.254/metadata/instance/compute/vmId?api-version=2021-02-01&format=text')" = "{os.environ['AZURE_VM_ID']}"
exec 9>/run/lock/snippet-release.lock
flock -n 9
work=$(mktemp -d /var/tmp/snippet-release.XXXXXXXX)
trap 'rm -rf -- "$work"' EXIT
cd "$work"
export GIT_TERMINAL_PROMPT=0 GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null
git init -q
timeout 120 git -c http.followRedirects=false fetch --quiet --no-tags --depth=1 https://github.com/{REPO}.git {sha}
test "$(git rev-parse FETCH_HEAD)" = "{sha}"
test "$(git rev-parse 'FETCH_HEAD^{{tree}}')" = "{tree}"
git checkout -q --detach FETCH_HEAD
test -z "$(git status --porcelain)"
timeout -k 30 1500 env -i HOME=/root DOCKER_CONFIG=/root/.docker PATH=/usr/sbin:/usr/bin:/sbin:/bin {values} bash deploy/release.sh deploy 3>&-
printf '%s\\n' '{marker}' >&3
"""


def status(result, resource, marker):
    require(result.get("id", "").lower() == resource.lower(), "Wrong Run Command resource")
    props = result.get("properties", {})
    view = props.get("instanceView") or {}
    state = props.get("provisioningState")
    execution = view.get("executionState")
    require(state in {"Creating", "Updating", "Accepted", "Running", "Succeeded"}
            and execution in {None, "Unknown", "Pending", "Running", "Succeeded"},
            "Run Command failed, timed out or returned an unexpected state")
    if state != "Succeeded" or execution != "Succeeded":
        return False
    require(type(view.get("exitCode")) is int and view["exitCode"] == 0
            and view.get("output", "").strip() == marker and not view.get("error"),
            "Guest did not confirm a successful release")
    return True


def deploy(settings, sha, tree):
    vm, location = target(settings["DEPLOY_ENV"])
    marker = "verified-" + settings["RELEASE_ID"] + "-" + secrets.token_hex(16)
    resource = vm + "/runCommands/snippet-release"
    script = guest_script(settings, sha, tree, marker)
    # A changed marker forces an update and rejects a stale successful instanceView.
    submitted = arm(resource, body={"location": location, "properties": {
        "source": {"script": script}, "timeoutInSeconds": 1800,
        "asyncExecution": False, "treatFailureAsDeploymentFailure": True,
    }})
    require(submitted.get("id", "").lower() == resource.lower(), "Incomplete Run Command submission")
    deadline = time.monotonic() + 1980
    while time.monotonic() < deadline:
        time.sleep(15)
        if status(arm(resource, expand=True), resource, marker):
            return
    raise SystemExit("Run Command deadline exceeded. Check VM state before redispatch.")


def main():
    settings = inputs()
    sha = setting("GITHUB_SHA", "[a-f0-9]{40}")
    head, tree = subprocess.check_output(["git", "rev-parse", "HEAD", "HEAD^{tree}"], text=True).splitlines()
    require(head == sha and re.fullmatch("[a-f0-9]{40}", tree), "Unexpected checkout")
    require(not subprocess.check_output(["git", "status", "--porcelain"]), "Modified release checkout")
    if sys.argv[1:] == ["check"]:
        return
    require(sys.argv[1:] == ["deploy"], "Choose check or deploy")
    deploy(settings, sha, tree)
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as summary:
        print("Verified", settings["DEPLOY_ENV"], settings["RELEASE_ID"], sha, file=summary)
        for key, value in manifest().items():
            print(f"- {key} `{value}`", file=summary)


if __name__ == "__main__":
    main()
