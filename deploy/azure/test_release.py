"""Offline tests only. No Azure token, network, VM, Docker or browser required."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import policy
import run
import trust

ID = "12345678-1234-1234-1234-123456789abc"
SHA = "1" * 40
TREE = "2" * 40
ENV = dict(GITHUB_REPOSITORY=policy.REPO, GITHUB_REF=policy.MAIN, GITHUB_REF_PROTECTED="true",
           RUNNER_ENVIRONMENT="github-hosted", GITHUB_RUN_ID="123", GITHUB_RUN_ATTEMPT="1",
           GITHUB_EVENT_NAME="workflow_dispatch", GITHUB_SHA=SHA, GITHUB_ACTOR_ID="10",
           GITHUB_WORKFLOW_REF=policy.REPO + "/.github/workflows/release.yml@" + policy.MAIN,
           DEPLOY_ENV="prod", ACCEPTANCE_RESULT="success", DEV_RESULT="success", PROMOTE="true",
           AZURE_TENANT_ID=ID, AZURE_CLIENT_ID=ID, AZURE_VM_ID=ID, AZURE_SUBSCRIPTION_ID=ID,
           DOMAIN="example.duckdns.org", AUTH0_ISSUER_URI="https://login.example.org/",
           AUTH0_CLIENT_ID="public", AUTH0_AUDIENCE="https://api.example.org",
           AUTH0_CLAIMS_NAMESPACE="https://example.org", ENABLE_NEW_RELIC="true",
           SECRET_REVISION="1", NR_REVISION="1", NR_ACCOUNT="1", NR_REGION="eu")
VM = f"/subscriptions/{ID}/resourceGroups/rg-snippet-prod/providers/Microsoft.Compute/virtualMachines/snippet-prod"
COMMAND = VM + "/runCommands/snippet-release"


class Release(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, ENV)
        env.start()
        self.addCleanup(env.stop)
        output = patch("builtins.print")
        output.start()
        self.addCleanup(output.stop)
        self.rule = {"type": "required_reviewers", "prevent_self_review": True,
                     "reviewers": [{"type": "User", "reviewer": {"id": 42}}]}
        self.info = {"name": "prod", "id": 7, "deployment_branch_policy": {
            "protected_branches": False, "custom_branch_policies": True},
            "protection_rules": [self.rule], "can_admins_bypass": False}
        self.reviews = [{"state": "approved", "environments": [{"id": 7}], "user": {"id": 42}}]
        self.jobs = [{"name": n, "conclusion": "success"} for n in ["acceptance", "dev / deploy"]]
        self.paths = {
            "branches/main": {"protected": True, "commit": {"sha": SHA},
                              "protection": {"required_status_checks": {"contexts": ["validate"]}}},
            "environments/prod": self.info,
            "environments/prod/deployment-branch-policies": {
                "total_count": 1, "branch_policies": [{"name": "main", "type": "branch"}]},
            "actions/runs/123/approvals": self.reviews,
            "actions/runs/123/jobs?per_page=100": {"jobs": self.jobs}}
        gh = patch.object(policy, "github", side_effect=self.paths.__getitem__)
        gh.start()
        self.addCleanup(gh.stop)

    def test_independent_approval(self):
        policy.main("deploy")

    def test_trust_is_bound_to_repo_caller_ref_runner_and_environment(self):
        dev = trust.subject("dev", 12, 34)
        prod = trust.subject("prod", 12, 34)
        self.assertNotEqual(dev, prod)
        self.assertIn(":environment:prod:", prod)
        self.assertIn("repository_owner_id:12:repository_id:34:", dev)
        self.assertIn(":ref:refs/heads/main:event_name:workflow_dispatch:", dev)
        self.assertIn("workflow_ref:" + ENV["GITHUB_WORKFLOW_REF"], dev)
        self.assertIn(":job_workflow_ref:" + policy.REPO + "/.github/workflows/deploy.yml@refs/heads/main", dev)
        self.assertTrue(prod.endswith(":runner_environment:github-hosted"))
        self.assertLess(len(prod), 600)
        with self.assertRaises(ValueError):
            trust.subject("staging", 12, 34)

    def test_least_privilege_role(self):
        role = trust.role("prod", ID)
        self.assertEqual(role["AssignableScopes"], [VM.split("/providers")[0]])
        self.assertEqual(role["DataActions"], [])
        self.assertEqual(set(role["Actions"]), {
            "Microsoft.Compute/virtualMachines/" + action
            for action in ("read", "runCommands/read", "runCommands/write")
        })

    def test_manifest_is_the_only_release_input_source(self):
        for name in ("dev", "prod"):
            with patch.dict(os.environ, DEPLOY_ENV=name, UI_IMAGE="unapproved", EXPECTED_ENGINE_VERSION="1.1.4"):
                settings = run.inputs()
                self.assertEqual(settings["UI_IMAGE"], policy.manifest()["UI_IMAGE"])
                self.assertEqual(settings["EXPECTED_ENGINE_VERSION"], policy.manifest()["EXPECTED_ENGINE_VERSION"])

    def test_wrong_branch_trigger_or_stale_authorization(self):
        for k, v in dict(GITHUB_REF="refs/heads/dev", GITHUB_REF_PROTECTED="false",
                         GITHUB_RUN_ATTEMPT="2", GITHUB_SHA="0" * 40, GITHUB_EVENT_NAME="push",
                         GITHUB_WORKFLOW_REF="other", RUNNER_ENVIRONMENT="self-hosted").items():
            with self.subTest(k), patch.dict(os.environ, {k: v}), self.assertRaises(SystemExit):
                policy.main("deploy")

    def test_wrong_environment_and_skipped_gates(self):
        for key, val in dict(DEPLOY_ENV="test", ACCEPTANCE_RESULT="skipped", DEV_RESULT="failure",
                             PROMOTE="false").items():
            with self.subTest(key), patch.dict(os.environ, {key: val}), self.assertRaises(SystemExit):
                policy.main("deploy")
        for job in self.jobs:
            with patch.dict(job, conclusion="skipped"), self.assertRaises(SystemExit):
                policy.main("deploy")

    def test_fail_closed_on_protection_gaps(self):
        for change in [dict(protection_rules=[]), dict(can_admins_bypass=True),
                       dict(can_admins_bypass=None), dict(deployment_branch_policy=None)]:
            with patch.dict(self.info, change), self.assertRaises(SystemExit):
                policy.main("deploy")
        for change in [dict(prevent_self_review=False), dict(reviewers=[])]:
            with patch.dict(self.rule, change), self.assertRaises(SystemExit):
                policy.main("deploy")
        self.paths["environments/prod/deployment-branch-policies"]["branch_policies"][0]["type"] = "tag"
        with self.assertRaises(SystemExit):
            policy.main("deploy")

    def test_approval_must_be_independent_and_for_prod(self):
        for change in [dict(state="rejected"), dict(environments=[{"id": 3}]), dict(user={"id": 99})]:
            with patch.dict(self.reviews[0], change), self.assertRaises(SystemExit):
                policy.main("deploy")
        with patch.dict(os.environ, GITHUB_ACTOR_ID="42"), self.assertRaises(SystemExit):
            policy.main("deploy")
        self.reviews.clear()
        with self.assertRaises(SystemExit):
            policy.main("deploy")

    def test_invalid_digest_or_package(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, "manifest.json")
            data = policy.manifest()
            for image in ["latest", data["UI_IMAGE"][:-1], data["AUTH_IMAGE"], data["UI_IMAGE"] + "\nX=1"]:
                path.write_text(json.dumps({**data, "UI_IMAGE": image}))
                with self.assertRaises(SystemExit):
                    policy.manifest(path)

    def test_configuration_is_allowlisted(self):
        for key in list(run.PUBLIC) + ["AZURE_VM_ID", "AZURE_CLIENT_ID", "AZURE_TENANT_ID", "AZURE_SUBSCRIPTION_ID"]:
            with patch.dict(os.environ, {key: ""}), self.assertRaises(SystemExit):
                run.inputs()
        with patch.dict(os.environ, AUTH0_AUDIENCE="x; echo BAD"), self.assertRaises(SystemExit):
            run.inputs()
        with patch.dict(os.environ, GH_TOKEN="PRIVATE", NR_LICENSE="PRIVATE", AUTH0_PASSWORD="PRIVATE"):
            script = run.guest_script(run.inputs(), SHA, TREE, "receipt")
        self.assertNotIn("PRIVATE", script)
        for required in [SHA, TREE, "vmId", "flock", "env -i", "deploy/release.sh deploy"]:
            self.assertIn(required, script)
        self.assertLess(script.index("release.sh deploy"), script.index("receipt"))
        subprocess.run(["sh", "-n"], input=script, text=True, check=True)

    def test_reject_wrong_vm_or_login_before_write(self):
        login = {"id": ID, "tenantId": ID, "user": {"name": ID, "type": "servicePrincipal"}}
        for vm in [dict(name="snippet-dev"), dict(tags={"environment": "dev"}),
                   dict(properties={"vmId": "other"}), dict(id=VM + "2")]:
            with patch.object(run, "cli", return_value=login), patch.object(run, "arm", return_value={
                    **self.vm(), **vm}) as arm, self.assertRaises(SystemExit):
                run.deploy(run.inputs(), SHA, TREE)
            arm.assert_called_once_with(VM)
        with patch.object(run, "cli", return_value={}), patch.object(run, "arm") as arm, self.assertRaises(SystemExit):
            run.deploy(run.inputs(), SHA, TREE)
        arm.assert_not_called()

    @staticmethod
    def vm():
        return dict(id=VM, name="snippet-prod", location="eastus",
                    tags=dict(application="snippet-searcher", environment="prod"),
                    properties=dict(vmId=ID, provisioningState="Succeeded"))

    @staticmethod
    def result(**changes):
        view = dict(executionState="Succeeded", exitCode=0, output="confirmed\n")
        view.update(changes)
        return dict(id=COMMAND, properties=dict(provisioningState="Succeeded", instanceView=view))

    def test_failures_and_incomplete_or_stale_guest_results(self):
        for bad in [{}, {"id": COMMAND}, self.result(exitCode=None), self.result(exitCode=False),
                    self.result(exitCode=9), self.result(error="error"), self.result(output="stale"),
                    self.result(output="truncated confirmed"), self.result(executionState="Failed"),
                    self.result(executionState="TimedOut"), self.result(executionState="Canceled"),
                    {"id": COMMAND, "properties": {"provisioningState": "Failed"}}]:
            with self.subTest(bad), self.assertRaises(SystemExit):
                run.status(bad, COMMAND, "confirmed")
        self.assertFalse(run.status(self.result(executionState="Running"), COMMAND, "confirmed"))
        self.assertFalse(run.status(dict(id=COMMAND, properties=dict(provisioningState="Succeeded")),
                                    COMMAND, "confirmed"))

    def test_mock_cli_end_to_end(self):
        replies = iter([dict(id=ID, tenantId=ID, user=dict(name=ID, type="servicePrincipal")),
                        self.vm(), dict(id=COMMAND), self.result(executionState="Running"),
                        self.result(output="verified-123-1-nonce")])

        def fake(command, **kwargs):
            self.assertEqual(command[0], "az")
            if "put" in command:
                path = command[command.index("--body") + 1]
                self.assertTrue(path.startswith("@"))
                body = json.loads(Path(path[1:]).read_text())
                self.assertTrue(body["properties"]["treatFailureAsDeploymentFailure"])
                self.assertIn("verified-123-1-nonce", body["properties"]["source"]["script"])
            return subprocess.CompletedProcess(command, 0, stdout=json.dumps(next(replies)).encode())

        with patch.object(run.subprocess, "run", side_effect=fake) as az, \
                patch.object(run.secrets, "token_hex", return_value="nonce"), patch.object(run.time, "sleep"):
            run.deploy(run.inputs(), SHA, TREE)
        self.assertEqual(az.call_count, 5)
        self.assertIn("$expand=instanceView", " ".join(az.call_args.args[0]))

    def test_timeout_and_cli_error(self):
        with patch.object(run, "target", return_value=(VM, "eastus")), \
                patch.object(run, "arm", return_value={"id": COMMAND}), \
                patch.object(run.time, "monotonic", side_effect=[0, 2000]), self.assertRaises(SystemExit):
            run.deploy(run.inputs(), SHA, TREE)
        with patch.object(run.subprocess, "run", return_value=subprocess.CompletedProcess([], 1)), \
                self.assertRaises(SystemExit):
            run.cli("account", "show")


def workflow(name):
    # Ruby's standard library YAML parser is present on macOS and hosted Ubuntu.
    return json.loads(subprocess.check_output(["ruby", "-ryaml", "-rjson", "-e",
        "puts JSON.generate(YAML.safe_load(File.read(ARGV[0])))", ".github/workflows/" + name + ".yml"]))


class Workflow(unittest.TestCase):
    def test_acceptance_startup_environment(self):
        jobs = workflow("release")["jobs"]
        validate, acceptance = jobs["validate"], jobs["acceptance"]
        start, = [step for step in acceptance["steps"] if "deploy/acceptance.sh" in step.get("run", "")]
        contract, = [step for step in validate["steps"] if step.get("id") == "contract"]
        self.assertIn("policy.py validate", contract["run"])
        self.assertEqual(acceptance["environment"], "acceptance")

        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            output = work / "outputs"
            # Exercise the real manifest producer without querying GitHub protection settings.
            with patch.dict(os.environ, GITHUB_OUTPUT=str(output), PROMOTE="false"), \
                    patch.object(policy, "dispatch"), patch.object(policy, "enforce"):
                policy.main("validate")
            emitted = dict(line.split("=", 1) for line in output.read_text().splitlines())
            self.assertEqual(emitted, policy.manifest())

            # Resolve only the workflow expressions used for startup. No inherited release
            # settings, developer .env files or Cypress secrets may fill missing variables.
            variables = {key: ENV[key] for key in ("AUTH0_ISSUER_URI", "AUTH0_CLIENT_ID",
                                                   "AUTH0_AUDIENCE", "AUTH0_CLAIMS_NAMESPACE")}
            expressions = {"${{ vars." + key + " }}": value for key, value in variables.items()}
            for key, value in emitted.items():
                self.assertEqual(validate["outputs"][key], "${{ steps.contract.outputs." + key + " }}")
                expressions["${{ needs.validate.outputs." + key + " }}"] = value
            expressions["${{ github.run_id }}-${{ github.run_attempt }}"] = "12345-2"
            env = dict(PATH=os.environ["PATH"], GITHUB_ACTIONS="true", RUNNER_ENVIRONMENT="github-hosted",
                       GITHUB_RUN_ID="12345", GITHUB_RUN_ATTEMPT="2")
            for key, value in {**acceptance["env"], **start["env"]}.items():
                env[key] = expressions.get(value, value)

            (work / "deploy").mkdir()
            for name in ("prepare.py", "verify-engine.py", "acceptance.sh"):
                (work / "deploy" / name).symlink_to(Path("deploy", name).resolve())
            (work / "nginx").symlink_to(Path("nginx").resolve(), target_is_directory=True)
            # Run the real startup through preparation and engine validation. Stop at
            # the first pull with a distinct exit code, without calling Docker.
            boundary = """
            docker() {
                [[ $1 == compose && $2 == -p && $3 == acceptance-12345-2 ]] || exit 1
                [[ $VITE_AUTH0_DOMAIN == login.example.org && $VITE_AUTH0_CLIENT_ID == public ]]
                [[ $VITE_AUTH0_AUDIENCE == "$AUTH0_AUDIENCE" && $CORS_ALLOWED_ORIGINS == http://localhost:3000 ]]
                [[ $AUTH_DB_USER == auth && $SNIPPET_DB_USER == snippet ]]
                [[ -n $AUTH_DB_PASSWORD && -n $SNIPPET_DB_PASSWORD && -n $SERVICE_API_KEY ]]
                exit 77
            }
            source deploy/acceptance.sh
            """
            result = subprocess.run(["bash", "-c", boundary], cwd=work, env=env,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
            self.assertEqual(result.returncode, 77, result.stderr)
            expected = dict(**emitted, **variables, DEPLOY_ENV="dev", DOMAIN="acceptance.example.org",
                            SECRET_REVISION="1", RELEASE_ID="12345-2")
            self.assertEqual({key: env.get(key) for key in expected}, expected)
            self.assertEqual(json.loads((work / "deploy/generated/auth-settings.json").read_text()),
                             dict(domain="login.example.org", clientId="public", audience="https://api.example.org"))

    def test_chain_and_id_token_delegation(self):
        release = workflow("release")
        reusable = workflow("deploy")
        jobs = release["jobs"]
        self.assertEqual(jobs["acceptance"]["needs"], "validate")
        self.assertEqual(set(jobs["dev"]["needs"]), {"validate", "acceptance"})
        self.assertEqual(set(jobs["prod"]["needs"]), {"validate", "acceptance", "dev"})
        self.assertIn("inputs.promote", jobs["prod"]["if"])
        self.assertIn("needs.dev.result", jobs["prod"]["with"]["dev_result"])
        self.assertIn("verify-acceptance.mjs --run", json.dumps(jobs["acceptance"]))
        for doc in [release, reusable, workflow("check")]:
            self.assertNotIn("id-token", doc["permissions"])
            for name, job in doc["jobs"].items():
                delegated = name in {"dev", "prod", "deploy"}
                self.assertEqual(job.get("permissions", {}).get("id-token"), "write" if delegated else None)
                if "runs-on" in job:
                    self.assertEqual(job["runs-on"], "ubuntu-latest")
                for step in job.get("steps", []):
                    if "uses" in step:
                        self.assertRegex(step["uses"], r"^[\w/-]+@[a-f0-9]{40}$")
        for name in ["dev", "prod"]:
            self.assertEqual(jobs[name]["uses"], "./.github/workflows/deploy.yml")
            self.assertEqual(jobs[name]["with"]["environment"], name)
            self.assertIn("needs.acceptance.result", jobs[name]["with"]["acceptance_result"])
        deploy = reusable["jobs"]["deploy"]
        self.assertEqual(deploy["environment"], "${{ inputs.environment }}")
        self.assertIn("github.ref_protected", deploy["if"])
        steps = deploy["steps"]
        self.assertIn("policy.py deploy", steps[1]["run"])
        self.assertIn("ACTIONS_ID_TOKEN_REQUEST_TOKEN", steps[1]["run"])
        self.assertTrue(steps[2]["uses"].startswith("azure/login@"))
        self.assertIn("run.py deploy", steps[3]["run"])


if __name__ == "__main__":
    unittest.main()
