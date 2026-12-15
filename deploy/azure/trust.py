"""Render administrator inputs offline. This tool makes no API calls."""
import argparse
import json
from uuid import UUID

from policy import MAIN, REPO


def claims(environment, owner_id, repository_id):
    return {
        "repository_owner_id": str(owner_id),
        "repository_id": str(repository_id),
        "environment": environment,
        "ref": MAIN,
        "event_name": "workflow_dispatch",
        "workflow_ref": REPO + "/.github/workflows/release.yml@" + MAIN,
        "job_workflow_ref": REPO + "/.github/workflows/deploy.yml@" + MAIN,
        "runner_environment": "github-hosted",
    }


def subject(environment, owner_id, repository_id):
    if environment not in ("dev", "prod") or owner_id <= 0 or repository_id <= 0:
        raise ValueError("Invalid environment or repository identifiers")
    return ":".join(f"{key}:{value}" for key, value in claims(environment, owner_id, repository_id).items())


def role(environment, subscription):
    return {
        "Name": f"Snippet {environment} managed command operator",
        "IsCustom": True,
        "Description": "Run and verify reviewed releases on one Snippet Searcher manager",
        "Actions": [
            "Microsoft.Compute/virtualMachines/read",
            "Microsoft.Compute/virtualMachines/runCommands/read",
            "Microsoft.Compute/virtualMachines/runCommands/write",
        ],
        "NotActions": [],
        "DataActions": [],
        "NotDataActions": [],
        "AssignableScopes": [f"/subscriptions/{subscription}/resourceGroups/rg-snippet-{environment}"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_subparsers(dest="mode", required=True)
    mode.add_parser("template")
    fic = mode.add_parser("subject")
    fic.add_argument("environment", choices=("dev", "prod"))
    fic.add_argument("owner_id", type=int)
    fic.add_argument("repository_id", type=int)
    rbac = mode.add_parser("role")
    rbac.add_argument("environment", choices=("dev", "prod"))
    rbac.add_argument("subscription", type=UUID)
    args = parser.parse_args()
    if args.mode == "template":
        print(json.dumps({"use_default": False, "include_claim_keys": list(claims("dev", 1, 1))}))
    elif args.mode == "subject":
        print(subject(args.environment, args.owner_id, args.repository_id))
    else:
        print(json.dumps(role(args.environment, args.subscription), indent=2))


if __name__ == "__main__":
    main()
