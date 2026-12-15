# Protected release design

Start with [remaining actions](REMAINING-ACTIONS.md) for the ordered operator commands. The application build, publish and release workflows remain separate. The four application references, UI source revision and expected engine are in [the release manifest](deploy/manifest.json). Only a reviewed infrastructure change can select new values. DEV and PROD use the same commit and references.

## Trust boundaries

```mermaid
sequenceDiagram
  participant Operator
  participant GH as Hosted Actions on main
  participant A as Isolated acceptance
  participant E as Microsoft Entra ID
  participant ARM as Azure Resource Manager
  participant VM as Environment manager
  Operator->>GH: Dispatch reviewed main
  GH->>GH: Check protection, head and manifest
  GH->>A: Run the 13 Auth0 scenarios on candidate images
  A-->>GH: Require every scenario to pass
  loop DEV then optional approved PROD
    GH->>GH: Check job history and environment protections
    GH->>E: Exchange environment-specific GitHub OIDC assertion
    E-->>GH: Short-lived access for one managed identity
    GH->>ARM: Read and verify the exact manager
    GH->>ARM: PUT managed command on that VM
    ARM->>VM: Deliver through Linux VM Agent
    VM->>VM: Verify VM ID, commit and tree, lock and run release.sh
    GH->>ARM: GET command with instance view
    ARM-->>GH: Require execution success, exit zero and fresh receipt
  end
```

The two VMs are independent single-node Swarms. Each owns an NSG, subnet, disk, databases, Redis state, Azurite data, Swarm secrets, TLS certificate, SPA settings and telemetry identifiers. Only Nginx publishes application ports 80 and 443. SSH remains limited to an approved IPv4 /32. No manager hosts a GitHub runner. Empty runner groups confer no access and can stay disabled.

### Why federated managed identities

[Microsoft supports GitHub OIDC with a user-assigned managed identity](https://learn.microsoft.com/en-us/azure/developer/github/connect-from-azure-openid-connect). Resource Manager creates its backing service principal. An operator can configure this path without registering an Entra application, keeping a client secret, or attaching the deployment identity to the VM. The tenant must permit managed identities and federation. [Azure for Students](https://azure.microsoft.com/en-us/pricing/offers/ms-azr-0170p) is a credit-limited offer. Its name provides no guarantee of specific VM capacity, regions, identity access, policy permissions or RBAC authority. Verify these for the actual subscription before committing funds.

The human administrator needs provider and resource provisioning rights at the appropriate scopes. [Managed Identity Contributor](https://learn.microsoft.com/en-us/azure/role-based-access-control/built-in-roles/identity#managed-identity-contributor) includes the identity and federated credential operations. The RBAC administrator needs [roleDefinitions/write](https://learn.microsoft.com/en-us/azure/role-based-access-control/custom-roles#who-can-create-delete-update-or-view-a-custom-role) for the assignable group and [roleAssignments/write](https://learn.microsoft.com/en-us/azure/role-based-access-control/role-assignments-cli) on the VM. These administrator rights stay outside Actions. If the school tenant blocks this, request tenant administrator assistance. A separately approved app registration with the same federated subject and VM role is an alternative when managed identities alone are unavailable. It would require app creation rights and permission to manage its federation. Do not substitute a subscription-wide deployment role, stored service principal password or public SSH rule.

### GitHub and OIDC

[GitHub Free supports environment reviewers and protection on public repositories](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments). Require a single branch rule for main, no matching tags and administrator bypass disabled on each environment. Require an individual prod reviewer and prevent self-review. A sole developer needs a second authorized reviewer. Team membership would require additional directory access, so this implementation checks an individual reviewer ID against the [approval history](https://docs.github.com/en/rest/actions/workflow-runs#get-the-review-history-for-a-workflow-run). An absent protection field, denied read, missing approval or stale head blocks deployment. Use a new dispatch after failure to prevent reuse of a previous attempt's approval.

The release jobs read the manifest from the exact checkout. Acceptance uses a new hosted Compose project, short-lived generated internal credentials, the published UI revision on dev and dedicated Owner and Reader accounts. The public UI checkout uses no cross-repository PAT. The gate checks [all 13 scenarios](ACCEPTANCE.md), real login, no skips and clean test files. The published UI label must match the reviewed revision. Only production promotion requests require the prod environment. Both deploy calls verify actual successful upstream jobs through the Actions API.

Only the DEV and PROD callers and their called deploy job grant id-token write. The reusable job validates delegation by checking for both GitHub OIDC request variables before the pinned Azure Login action obtains an assertion. [GitHub documents delegated permissions and subject customization](https://docs.github.com/en/actions/reference/security/oidc). The repository-specific [subject template](deploy/azure/trust.py) uses immutable owner and repository IDs, environment, ref, manual event, caller workflow, reusable workflow and hosted runner type. This avoids guessing between GitHub's legacy and immutable default subject formats. The issuer and audience must exactly match the [federated credential](https://learn.microsoft.com/en-us/entra/workload-id/workload-identity-federation-create-trust-user-assigned-managed-identity). Do not add a broad default subject alongside it. Subject customization applies repository-wide. Check for other consumers before enabling it.

Changes to main, workflow dependencies or administrators can still affect privileged execution. Require review of every such change. Keep GitHub debug logging off. Code in an OIDC-enabled job can request tokens, so the deploy job executes only pinned actions and protected infrastructure code. The token capability checks are live release checks. PR tests verify the permissions wiring without requesting a cloud token.

## Azure command protocol

Use [Managed Run Command](https://learn.microsoft.com/en-us/azure/virtual-machines/linux/run-command-managed) through ARM API 2025-04-01. The older [action command](https://learn.microsoft.com/en-us/azure/virtual-machines/linux/run-command) has a 90-minute limit, one active command and limited output. The managed child resource provides an explicit timeout, status and exit code without listing command definitions or using a storage SAS.

| Granted at the single VM resource | Use |
| --- | --- |
| Microsoft.Compute/virtualMachines/read | Verify exact resource path, immutable VM ID, environment and application tags, name, state and location |
| Microsoft.Compute/virtualMachines/runCommands/write | [Create or update](https://learn.microsoft.com/en-us/rest/api/compute/virtual-machine-run-commands/create-or-update?view=rest-compute-2025-04-01) the managed child |
| Microsoft.Compute/virtualMachines/runCommands/read | [Read its instance view](https://learn.microsoft.com/en-us/rest/api/compute/virtual-machine-run-commands/get-by-virtual-machine?view=rest-compute-2025-04-01) |

These are the [provider operations](https://learn.microsoft.com/en-us/azure/role-based-access-control/permissions/compute) for the selected calls. The role has no wildcard, command deletion, extension management, data-plane or role assignment grants. The resource group is the role definition's assignable scope. The actual assignment is only on its VM. A managed command writer can execute arbitrary root commands and obtain host secrets. Treat a compromised VM identity or trusted release path as a compromise of the environment. The two identities must never inherit permissions over one another's VM. Validate the minimal role live before sign-off.

The hosted job verifies the signed-in principal, tenant and subscription. The guest checks hostname and Azure instance metadata, takes a nonblocking lock, fetches the public commit over HTTPS into a fresh directory, verifies both commit and tree and runs the existing release script with a restricted environment. That script verifies the Swarm label, Java agent checksum, service replicas, update state, application digests, Redis initialization, engine, HTTPS health, SPA and anonymous denial. TLS keys, database passwords, service key and New Relic licenses stay on the manager. The public ARM script contains only public deployment configuration and a correlation value. Anyone authorized to read the command can see it. GitHub package credentials are never serialized into this script.

The release script gets 25 minutes, the Azure command 30 minutes, polling 33 minutes and the hosted job 40 minutes. The Linux VM Agent must be healthy and able to reach Azure over HTTPS. GitHub, GHCR and image registries require outbound connectivity. ARM retains only the last 4 KB of each guest stream. The script suppresses raw guest output and prints one fresh completion receipt after success. A zero CLI status or successful provisioning alone cannot pass. Missing, stale, malformed or truncated success evidence fails the job. CLI errors and timeouts leave the outcome uncertain. Stopping Actions may leave the guest running. Inspect the command and service states before a fresh dispatch.

## Single-service releases

[Swarm configs are immutable](https://docs.docker.com/engine/swarm/configs/). On every checked-out revision, `prepare_stack` renders the public gateway and Auth0 settings, then hashes the exact bytes of each of the seven files individually. Names use `<environment>_<key>_<first 40 SHA-256 hex digits>` (160 bits, at most 63 characters). The same stack reuses the same Docker config ID for unchanged bytes. A fresh release ID still identifies the workflow attempt and Azure receipt. It never enters the stack. The [stack deploy image policy](https://docs.docker.com/reference/cli/docker/stack/deploy/) is `--resolve-image changed`. Update dependency tags or pins explicitly when taking patches. The four application references must always be digests.

**First deployment after migration.** Plan one maintenance window per existing environment. The old release-specific references become content-based once, replacing proxy, UI and, with monitoring enabled, all three JVM services and the forwarder. These are single-replica stop-first updates. Deploy the migration alone with the unchanged approved manifest. Wait for the complete release checks before taking the baseline for the first independent update. Do not prune configs, secrets or volumes.

| Change in a later release | Expected replacements |
| --- | --- |
| New run ID only | None |
| One application digest | That application |
| Public Auth0 client ID only | UI |
| Nginx startup, main, rendered gateway or proxy telemetry file only | Proxy |
| Logback only | Auth, PrintScript and Snippet |
| Vector file only | Log forwarder |

The table assumes healthy services and no other inputs changed. For example, changing the site domain also changes CORS settings and certificate mounts. Keep `SECRET_REVISION` and `NR_REVISION` stable outside deliberate rotations. Those revisions still select external secrets independently of config hashes. Coordinate database password changes with the actual roles. Replacing a host-mounted agent binary also needs a planned JVM restart.

### Update one image

1. Start from a clean checkout of current protected main. Choose an already published, reviewed AMD64 digest for the correct package. Verify the source revision and engine contract. The example uses Auth. For PrintScript select `PRINTSCRIPT_IMAGE` and retain engine 1.1.5. For a new UI also set `UI_REVISION` to its exact approved dev commit for Cypress.

```bash
set -euo pipefail
REPO=IngSis26-G14/snippet-infrastructure
git fetch origin main
git switch -c release/auth-only origin/main
test -z "$(git status --porcelain)"
key=AUTH_IMAGE
read -r -p 'Approved sha256 digest including sha256 prefix: ' digest
[[ $digest =~ ^sha256:[0-9a-f]{64}$ ]]
file=deploy/manifest.json
ref=$(jq -er --arg k "$key" '.[$k] | split("@")[0]' "$file")
docker buildx imagetools inspect "$ref@$digest"
jq --arg k "$key" --arg v "$ref@$digest" '.[$k]=$v' "$file" > "$file.new"
mv "$file.new" "$file"
git diff -- "$file"
git add -- "$file"
git commit -m "Update $key to reviewed digest"
git push -u origin HEAD
gh pr create --repo "$REPO" --base main --fill
```

2. Review the one-line manifest diff and require green `validate` and `swarm-isolation`. The latter logs task IDs for a disposable hosted Swarm. It uses the merged stacks, synthetic secrets and Alpine processes with two distinct digests. No Azure credentials, persistent mounts, published ports or application images are needed. It checks digest changes, identical releases, UI and shared Logback updates, telemetry secret rotation and restoration of the earlier versions. The initializer runs as a sleeping stand-in. Application behavior and the real Redis completion check remain release gates.
3. After approved merge, take the before snapshot below. Only with release authorization, follow [steps 7–9](REMAINING-ACTIONS.md#7-run-final-image-acceptance-and-dev) at the new main SHA. Dispatch `release.yml` with `promote=false`, require all 13 Cypress scenarios and wait for DEV smoke checks. The workflow still uses OIDC and Managed Run Command without SSH. Compare the after snapshot before requesting promotion. Follow step 10 for any separately authorized PROD run, with the same revision, fresh acceptance, DEV verification and independent approval.
4. To revert, restore the previous digest or exact configuration bytes and compatible secret revisions through another reviewed PR and fresh release. Existing content-based configs can be reused. Retain old secrets and database backups through the rollback window.

### Compare task IDs

Use the same authorized Bash session on the manager before and after the release. This optional read-only Docker inspection is separate from the deployment workflow. Set the correct stack and keep the two snapshots outside the checkout.

```bash
set -euo pipefail
stack=snippet_dev
evidence=$(mktemp -d)
snapshot() {
  sudo docker stack services "$stack" --format '{{.Name}}' | LC_ALL=C sort |
  while read -r service; do
    task=$(sudo docker service ps --no-trunc --format '{{.ID}} {{.CurrentState}}' "$service" | sed -n '1p')
    case "$service" in
      *_redis-init) [[ $task == *" Complete "* ]] || return 1 ;;
      *) [[ $task == *" Running "* ]] || return 1 ;;
    esac
    printf '%s %s\n' "$service" "${task%% *}"
  done
}
snapshot > "$evidence/before"
```

Wait for the authorized release to finish successfully before continuing in the same shell.

```bash
snapshot > "$evidence/after"
test -s "$evidence/before"
diff -u <(cut -d' ' -f1 "$evidence/before") <(cut -d' ' -f1 "$evidence/after")
changed=$(paste "$evidence/before" "$evidence/after" | awk '$2 != $4 {print $1}')
printf 'Replaced services [%s]\n' "$changed"
test "$changed" = "${stack}_auth-service"
```

For PrintScript expect `${stack}_printscript-service`. For an identical redeployment use `test -z "$changed"`. Check the requested digest via `sudo docker service inspect --format '{{.Spec.TaskTemplate.ContainerSpec.Image}}' "${stack}_auth-service"`. Investigate any unexpected replacements with `docker service ps` and health history before promotion. Service version counters and update timestamps alone do not show task replacement.

## Data protection and recovery

Existing volumes and database role passwords survive updates. Keep backups and secret revisions and check schema compatibility. Treat old database example values as public. Rotate reused values together with their real database roles in an authorized maintenance window. Swarm can roll back an individual service. An external smoke failure blocks promotion without reversing database migrations or rolling back the entire stack. Follow the [recovery procedure](REMAINING-ACTIONS.md) for a reviewed previous manifest and the same approval gates.

The supplied Asset image runs at its existing digest without a verified agent contract. Verify storage through real uploads and downloads. Dependency version tags outside the four application images may resolve differently over time. Retain their resolved digests with operational evidence.
