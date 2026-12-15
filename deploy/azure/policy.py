"""Read-only release checks. The audit reports configuration, never permits deployment."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys

REPO = "IngSis26-G14/snippet-infrastructure"
MAIN = "refs/heads/main"
PACKAGES = {"UI": "printscript-ui", "AUTH": "auth-service", "SNIPPET": "snippetservice",
            "PRINTSCRIPT": "printscript-service"}


def require(condition, reason):
    if not condition:
        raise SystemExit(reason)


def manifest(path=Path("deploy/manifest.json")):
    data = json.loads(path.read_text())
    require(set(data) == {k + "_IMAGE" for k in PACKAGES} | {"UI_REVISION", "EXPECTED_ENGINE_VERSION"},
            "Unexpected manifest keys")
    for key, package in PACKAGES.items():
        require(re.fullmatch("ghcr[.]io/ingsis26-g14/" + package + "@sha256:[0-9a-f]{64}",
                             data[key + "_IMAGE"]), "Invalid " + key + " image")
    require(re.fullmatch("[0-9a-f]{40}", data["UI_REVISION"]), "Invalid UI revision")
    require(re.fullmatch(r"[0-9]+[.][0-9]+[.][0-9]+", data["EXPECTED_ENGINE_VERSION"]), "Invalid engine")
    return data


def github(path):
    result = subprocess.run(["gh", "api", "repos/" + REPO + "/" + path],
                            capture_output=True, timeout=30, check=False)
    require(result.returncode == 0, "Could not verify GitHub policy at " + path)
    return json.loads(result.stdout)


def dispatch():
    expected = {"GITHUB_REPOSITORY": REPO, "GITHUB_REF": MAIN, "GITHUB_REF_PROTECTED": "true",
                "GITHUB_EVENT_NAME": "workflow_dispatch", "RUNNER_ENVIRONMENT": "github-hosted",
                "GITHUB_WORKFLOW_REF": REPO + "/.github/workflows/release.yml@" + MAIN,
                "GITHUB_RUN_ATTEMPT": "1"}
    for name, value in expected.items():
        require(os.environ.get(name) == value, "Unauthorized release context: " + name)
    head = github("branches/main")
    require(head.get("protected") is True and head["commit"]["sha"] == os.environ["GITHUB_SHA"]
            and "validate" in head["protection"]["required_status_checks"]["contexts"],
            "Require current protected main with validate")


def inspect_environment(name):
    info = github("environments/" + name)
    require(info["name"] == name, "Unexpected environment")
    policy = info.get("deployment_branch_policy") or {}
    restricted = False
    if policy.get("custom_branch_policies") is True and policy.get("protected_branches") is False:
        rules = github("environments/" + name + "/deployment-branch-policies")
        branches = rules["branch_policies"]
        restricted = (rules["total_count"] == len(branches) == 1 and
                      branches[0].get("type") == "branch" and branches[0]["name"] == "main")
    reviewers = [r for r in info["protection_rules"] if r["type"] == "required_reviewers"]
    rule = reviewers[0] if len(reviewers) == 1 else {}
    users = {x["reviewer"]["id"] for x in rule.get("reviewers", []) if x["type"] == "User"}
    bypass = info.get("can_admins_bypass")
    print(f"{name} main-only={restricted} policy={'custom' if policy.get('custom_branch_policies') else 'protected' if policy.get('protected_branches') else 'unrestricted'} "
          f"individual-reviewers={len(users)} review-rules={len(reviewers)} "
          f"prevent-self-review={rule.get('prevent_self_review') is True} "
          f"admin-bypass={bypass if type(bypass) is bool else 'not-reported'}")
    return info["id"], restricted, users, rule.get("prevent_self_review"), bypass


def enforce(name, deploying=False):
    env_id, restricted, users, no_self, bypass = inspect_environment(name)
    require(restricted, name + " must allow only the main branch")
    require(bypass is False, name + " must explicitly prohibit administrator bypass")
    if name != "prod":
        return
    require(users and no_self is True,
            "Required independent production review is missing or bypassable")
    if not deploying:
        return
    actor = int(os.environ["GITHUB_ACTOR_ID"])
    history = github("actions/runs/" + os.environ["GITHUB_RUN_ID"] + "/approvals")
    reviews = [entry for entry in history if any(e["id"] == env_id for e in entry["environments"])]
    require(len(reviews) == 1 and reviews[0]["state"].lower() == "approved"
            and reviews[0]["user"]["id"] in users - {actor},
            "No independent approval by a configured production reviewer for this run")


def main(mode):
    data = manifest()
    if mode == "audit":
        for name in ["acceptance", "dev", "prod"]:
            inspect_environment(name)
        return
    dispatch()
    promote = os.environ["PROMOTE"]
    require(promote in {"true", "false"}, "Missing promotion choice")
    if mode == "validate":
        enforce("acceptance")
        enforce("dev")
        if promote == "true":
            enforce("prod")
        with open(os.environ["GITHUB_OUTPUT"], "a") as out:
            for key, value in data.items():
                print(key + "=" + value, file=out)
    elif mode == "deploy":
        name = os.environ["DEPLOY_ENV"]
        require(name == "dev" or (name == "prod" and promote == "true"), "Unauthorized target")
        require(os.environ.get("ACCEPTANCE_RESULT") == "success", "Acceptance is required")
        require(name != "prod" or os.environ.get("DEV_RESULT") == "success", "DEV is required")
        # Check the actual jobs as well as the reusable workflow's caller inputs.
        jobs = github("actions/runs/" + os.environ["GITHUB_RUN_ID"] + "/jobs?per_page=100")["jobs"]
        for expected in (["acceptance", "dev / deploy"] if name == "prod" else ["acceptance"]):
            matches = [j for j in jobs if j["name"] == expected]
            require(len(matches) == 1 and matches[0].get("conclusion") == "success",
                    "Missing successful prerequisite " + expected)
        enforce(name, deploying=True)
    else:
        raise SystemExit("Invalid mode")


if __name__ == "__main__":
    main(sys.argv[1])
