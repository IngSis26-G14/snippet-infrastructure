# Snippet Searcher operator handoff

## Current release decision

The operator reports that [PR #5](https://github.com/IngSis26-G14/snippet-infrastructure/pull/5) reached main at `0fc43c57c24ab69c7c7f1fff4086f6d601d5672e` and DEV passed all 13 acceptance scenarios with OIDC, HTTPS, New Relic, Redis and certificate renewal verified. Keep the [manifest](deploy/manifest.json) and PrintScript 1.1.5 for the first content-addressed config rollout. Plan a maintenance window for that one-time migration. No approval for a live rollout or PROD is implied.

Use [single-service releases](DEPLOYMENT.md#single-service-releases) for subsequent changes and task-ID evidence. The provisioning steps below are for new managers. Do not repeat bootstrap on the existing DEV manager. Recheck live protections and credentials at release time.

The [first PR #6 audit](https://github.com/IngSis26-G14/snippet-infrastructure/actions/runs/49638718681) reported missing PROD reviewer controls. The [subsequent audit](https://github.com/IngSis26-G14/snippet-infrastructure/actions/runs/49639541495) reported one individual PROD reviewer, self-review prevention enabled, main-only branches and disabled admin bypass. These are snapshots. Require the live checks in step 3 and independent approval for each production release. The default workflow token could not read the four GHCR manifests. Preserve the separate package credentials in step 6 and verify candidate pulls through acceptance.

### Historical pre-merge checks for PR #5

| Evidence | Finding |
| --- | --- |
| [Read-only policy audit and CI](https://github.com/IngSis26-G14/snippet-infrastructure/actions/runs/49584263572) | Acceptance allows only the main branch and disables administrator bypass. DEV and PROD have unrestricted deployment refs and permit bypass. Neither has a reviewer rule. PROD lacks self-review prevention. These are release blockers |
| Same CI | 15 offline tests covering mocked Azure CLI, trust, protection, manifests and workflow dependencies, five configuration tests, actionlint, Bicep compile, Swarm renders, temporary gateway certificate rollover, agent checksum and Vector filters passed |
| GHCR | All four anonymous application manifest inspections were denied. [Authenticated audit](https://github.com/IngSis26-G14/snippet-infrastructure/actions/runs/49584695640) also reported four unavailable reads with GITHUB_TOKEN. Configure the dedicated package access in step 6 before release. |
| Prior host and application CI | Post-merge CI and image publication passed per integration checkpoint. The isolated host passed protected routes 3/3, home 3/3, add 2/2 and detail 5/5. These are historical results. No new Cypress run is claimed |
| Awaiting authorization | Merge of this draft, dashboard protections, identity provisioning, credentials, budget, DNS and certificate issuance, final-image acceptance, public smoke tests, telemetry and human production approval |
| Unverified | Student subscription eligibility for this configuration, real OIDC exchange and RBAC, Azure VM Agent execution, public TLS renewal, restore rehearsal and New Relic ingestion |

### Coverage and test history

Local Gradle results from 15 December 2026 use all TEST XMLs under build/test-results/test and the top-level counters in build/reports/jacoco/test/jacocoTestReport.xml. These precede the disconnect fix. Each subsequent backend PR ran Gradle check and enforced coverage in CI.

| Service | Classes | Passed | Lines | Branches | Instructions |
| --- | ---: | ---: | --- | --- | --- |
| Auth | 9 | 62 | 483/586 (82.42%) | 138/243 (56.79%) | 2199/2852 (77.10%) |
| Snippet | 14 | 171 | 3004/4204 (71.46%) | 938/1502 (62.45%) | 14056/19933 (70.52%) |
| PrintScript | 5 | 40 | 476/665 (71.58%) | 182/310 (58.71%) | 2601/3672 (70.83%) |

- 273 passed with zero failures, errors or skips. Do not add the earlier 79 selected cases. The 2026 Snippet Searcher Consigna and Casos de uso text specifies no numerical coverage threshold. Each build requires JaCoCo LINE COVEREDCOUNT ≥ 1. All satisfy it. There is no basis here for a stronger course percentage. Check any separately issued grading rubric before submission.
- [Snippet CI 49483598531](https://github.com/IngSis26-G14/SnippetService/actions/runs/49483598531) failed when the browser received the close frame before the gateway finished disconnect handling. The transport is now checked before connecting and sending START. The test waits for the real server callback during asset retrieval and still forbids downstream connection. The next full CI passed.
- Frontend lint, TypeScript/Vite build and 18 Node tests passed, including logout and the new creation payload test. Vite warns about a 714 kB JS chunk. The four images were built on the host at the earlier checkpoint. The isolated host result was protected routes 3/3, home 3/3, creation 2/2 and detail 5/5. The [13-scenario review](ACCEPTANCE.md) traces the changes from f340e64. The suite and config match 72946af. Inventory passed. The real Auth0 gate runs on every release.
- The UI image makes the default JSON readable. CI renders only domain, clientId and audience with mode 0644, overriding restrictive umasks. Swarm mounts it as 0444. Runtime settings override public build defaults. The build allowlists omit local credentials. None of the four local Cypress username or password values matched the rebuilt dist files. Use BuildKit secret mounts for private Gradle dependencies. Historical example database values must be treated as public. Rotate any reused passwords with the real database roles during backed-up maintenance.
- Infrastructure CI compiled the Azure Bicep template, syntax-checked scripts, ran five offline configuration tests, rendered both Swarm configurations, exercised invalid inputs and the Nginx stderr filter, passed all three Vector tests and checked the downloaded Java agent twice. It started the proxy in a disposable single-node Swarm, checked ACME webroot and 308 redirect and verified a changed TLS certificate fingerprint after running the actual reload hook.
- [Run 49485535940](https://github.com/IngSis26-G14/snippet-infrastructure/actions/runs/49485535940) caught an unsupported node update using self. Bootstrap and hooks now resolve the real node ID. [Run 49485729077](https://github.com/IngSis26-G14/snippet-infrastructure/actions/runs/49485729077) hit Maven HTTP 429. The installer now tries the official vendor endpoint with a Maven fallback, always checks the same SHA and CI avoids duplicate push and PR jobs.

## Operator actions in order

Use a trusted admin workstation with Bash, Git, GitHub CLI, Azure CLI with Bicep, jq, Python 3.9+ and SSH. Keep tracing off. Run each block only after its prerequisites, stopping on any failed command or unexpected output. Preserve the existing local stacks. Stop on any macOS security warning. Keep identities, keys, database contents and certificates independent.

### 1. Check access, providers and cost without creating resources

Confirm the intended release revision is on protected main after approval and that validate and swarm-isolation passed on its PR. Use a fresh checkout after approval.

```bash
REPO=IngSis26-G14/snippet-infrastructure
gh repo clone "$REPO" snippet-release-admin -- --branch main --single-branch
cd snippet-release-admin
REV=$(git rev-parse HEAD)
test "$REV" = "$(gh api "repos/$REPO/branches/main" --jq .commit.sha)"
gh api "repos/$REPO/branches/main" --jq '[.protected,.protection.required_status_checks.contexts]'
python3 -B deploy/azure/policy.py audit
jq . deploy/manifest.json
az login --output none
az account list --query "[?name=='Azure for Students'].{subscription:id,tenant:tenantId,state:state}" -o table
export SUB='REPLACE_APPROVED_SUBSCRIPTION_UUID' REGION='REPLACE_REGION'
az account show --subscription "$SUB" --query '{name:name,state:state,tenant:tenantId}'
for provider in Microsoft.Compute Microsoft.Network Microsoft.ManagedIdentity Microsoft.Resources Microsoft.Authorization
do
  az provider show --subscription "$SUB" --namespace "$provider" --query '[namespace,registrationState]' -o tsv
done
az provider show --subscription "$SUB" -n Microsoft.Compute --query "resourceTypes[?resourceType=='virtualMachines/runCommands'].{locations:locations,versions:apiVersions}"
az rest --method get --url "https://management.azure.com/subscriptions/$SUB/providers/Microsoft.Authorization/permissions?api-version=2022-04-01" --query 'value[].{allow:actions,except:notActions}'
az vm list-skus --subscription "$SUB" --location "$REGION" --size Standard_B2ms --all -o table
az vm list-usage --subscription "$SUB" --location "$REGION" -o table
```

Expect the approved main SHA, protected true with validate, an Enabled Students subscription and access to the necessary services. Check that the VM and child command APIs support 2025-04-01. Check provider registration where required. Inspect Azure portal → Subscriptions → Access control (IAM) → View my access and Policy for deny assignments, inherited scopes, permitted regions and VM restrictions. The permissions query alone cannot prove effective access. Ask the subscription administrator to resolve missing providers or rights. Do not change the spending limit or subscription. A directory administrator may need to permit managed identity creation and federation. See [the operator versus deployment permissions](DEPLOYMENT.md).

### 2. Approve a budget and reserve two names

Verify the active subscription ID against the Azure portal, available credits, region, SKU quota, OS disk cost, two Standard public IPs, egress and storage. No size is guaranteed free. Start by pricing Standard_B2ms, then size from measured memory and CPU headroom. Use an allowed region and a compatible AMD64 SKU available there. Do not change billing, subscription or limits. If hosts already exist, verify their isolation and omit provisioning.

Sign in to [DuckDNS](https://www.duckdns.org/) and reserve two distinct unused labels. Never log its token. Run the following for dev and repeat with prod, using a separate key, address and DNS label. Set SUB, REGION, ADMIN_IP and DOMAIN to the approved subscription UUID, Azure location code, administrator's current public IPv4 and full environment hostname. Replace example values before use.

```bash
export DEPLOY_ENV=dev
export ADMIN_IP='REPLACE_IPV4'
export DOMAIN='REPLACE_LABEL.duckdns.org'
KEY="$HOME/.ssh/snippet-$DEPLOY_ENV"
test -e "$KEY" || ssh-keygen -t ed25519 -f "$KEY"
az account show --subscription "$SUB" --query name -o tsv
az vm list-skus --subscription "$SUB" --location "$REGION" --size Standard_B2ms --all -o table
az bicep build --file deploy/azure/manager.bicep --stdout >/dev/null
plan=(python3 deploy/azure/provision.py "$DEPLOY_ENV" --subscription "$SUB" --location "$REGION" --ssh-ip "$ADMIN_IP" --public-key "$KEY.pub")
"${plan[@]}"
```

Expect Azure for Students and a plan for rg-snippet-dev or rg-snippet-prod ending in “Plan only. No Azure calls.” The plan script checks its inputs locally. The preceding Azure CLI queries access Azure. Ensure the group is new or already managed by this template. Review the [Azure VM prerequisites](https://learn.microsoft.com/en-us/azure/virtual-machines/linux/quick-create-cli) and [static address behavior](https://learn.microsoft.com/en-us/azure/virtual-network/ip-services/public-ip-addresses). Bicep creates one Ubuntu 24.04 x64 VM per group, separate 10.40.0.0/24 and 10.41.0.0/24 networks, a 64 GiB Standard SSD and static IPv4. Only SSH from the administrator /32 and web TCP 80/443 are allowed inbound. Swarm, stores and internal APIs stay private.

**Only after explicit spending approval** run the apply command per environment. It uses incremental deployment. Review any future changes before rerunning it. Save the resulting IP separately for each host.

```bash
"${plan[@]}" --apply
IP=$(az network public-ip show --subscription "$SUB" -g "rg-snippet-$DEPLOY_ENV" -n "snippet-$DEPLOY_ENV-ip" --query ipAddress -o tsv)
python3 deploy/azure/duckdns.py "$DOMAIN" "$IP" --update
python3 deploy/azure/duckdns.py "$DOMAIN" "$IP"
```

Expect “DNS matches” with just the corresponding IPv4. Confirm via an independent resolver. Clear stale AAAA records before issuance. The [DuckDNS update](https://www.duckdns.org/spec.jsp) prompts privately and uses HTTPS. Static addresses do not need a recurring token job. Verify the new host SSH fingerprint through a trusted Azure console before accepting it.

### 3. Protect GitHub and configure federated trust

In Settings → Environments inspect acceptance, dev and prod. For each use Selected branches and tags with exactly one **branch** named main. Remove other patterns including tags. Deselect Allow administrators to bypass configured protection rules. On prod enable Required reviewers, select a specific authorized individual other than the dispatcher, check Prevent self-review and save. A team alone cannot pass the independent reviewer ID check. Keep empty runner groups disabled. The release rechecks the settings through the API. If a required field is unavailable, stop and inspect the GitHub settings and API version.

```bash
python3 -B deploy/azure/policy.py audit
gh api "repos/$REPO/actions/oidc/customization/sub"
OWNER_ID=$(gh api "repos/$REPO" --jq .owner.id)
REPO_ID=$(gh api "repos/$REPO" --jq .id)
python3 -B deploy/azure/trust.py template
python3 -B deploy/azure/trust.py subject "$DEPLOY_ENV" "$OWNER_ID" "$REPO_ID"
```

Expect main-only=True and admin-bypass=False for all three. PROD also needs individual-reviewers ≥ 1 and prevent-self-review=True. Record the existing [repository subject template](https://docs.github.com/en/rest/actions/oidc#set-the-customization-template-for-an-oidc-subject-claim-for-a-repository) and check other consumers before an authorized repository administrator changes it. This affects every OIDC workflow in the repository. The following is a **one-time administrator change** after approval.

```bash
python3 -B deploy/azure/trust.py template | gh api --method PUT "repos/$REPO/actions/oidc/customization/sub" --input -
gh api "repos/$REPO/actions/oidc/customization/sub" --jq '[.use_default,.include_claim_keys]'
```

Expect false with the same ordered keys. Confirm the standard GitHub issuer is in use. The two exact subjects include environment, repository and owner IDs, manual dispatch on main, both workflow paths and hosted execution. If the organization overrides the issuer or rejects these claim keys, have the administrator reconcile the trust model before proceeding. Never fall back to an unrestricted repository subject.

### 4. Create the two Azure deployment identities

Run from the administration checkout after approved VM creation. Repeat once with DEPLOY_ENV=dev and once with DEPLOY_ENV=prod. Keep SUB, REGION, OWNER_ID and REPO_ID from above. Confirm the exact VM, VM agent and group before any write. Names are fixed by the template.

```bash
RG="rg-snippet-$DEPLOY_ENV"
VM="snippet-$DEPLOY_ENV"
MI="mi-snippet-release-$DEPLOY_ENV"
VM_SCOPE=$(az vm show --subscription "$SUB" -g "$RG" -n "$VM" --query id -o tsv)
VM_ID=$(az vm show --subscription "$SUB" -g "$RG" -n "$VM" --query vmId -o tsv)
TENANT=$(az account show --subscription "$SUB" --query tenantId -o tsv)
az vm show --subscription "$SUB" -g "$RG" -n "$VM" --query '{name:name,id:id,vmId:vmId,tags:tags}'
az vm get-instance-view --subscription "$SUB" -g "$RG" -n "$VM" --query 'instanceView.vmAgent.statuses[].displayStatus'
az rest --method get --url "https://management.azure.com/subscriptions/$SUB/resourceGroups/$RG/providers/Microsoft.Authorization/permissions?api-version=2022-04-01" --query 'value[].{allow:actions,except:notActions}'
az identity list --subscription "$SUB" -g "$RG" --query '[].name' -o tsv
SUBJECT=$(python3 -B deploy/azure/trust.py subject "$DEPLOY_ENV" "$OWNER_ID" "$REPO_ID")
ROLE_JSON=$(mktemp)
python3 -B deploy/azure/trust.py role "$DEPLOY_ENV" "$SUB" > "$ROLE_JSON"
cat "$ROLE_JSON"
```

Expect a Ready guest agent, the exact VM resource ID under this group and application=snippet-searcher and environment tags. Require only the three reviewed Compute operations. **After explicit identity and IAM approval** have the authorized operator create the identity and credential below. If already present, inspect their settings and avoid recreating resources. Never attach this identity to a VM.

```bash
az identity create --subscription "$SUB" -g "$RG" -n "$MI" -l "$REGION" --output none
CLIENT=$(az identity show --subscription "$SUB" -g "$RG" -n "$MI" --query clientId -o tsv)
PRINCIPAL=$(az identity show --subscription "$SUB" -g "$RG" -n "$MI" --query principalId -o tsv)
az identity federated-credential create --subscription "$SUB" -g "$RG" --identity-name "$MI" --name "github-$DEPLOY_ENV" --issuer https://token.actions.githubusercontent.com --subject "$SUBJECT" --audiences api://AzureADTokenExchange --output none
az identity federated-credential list --subscription "$SUB" -g "$RG" --identity-name "$MI" --query '[].{issuer:issuer,subject:subject,audiences:audiences}'
```

Expect exactly one matching trust entry. After propagation the authorized RBAC administrator creates the custom role scoped for assignment within this group and grants it on the **single VM**. Keep the role definition ID and principal ID in the private operations record.

```bash
ROLE_ID=$(az role definition create --subscription "$SUB" --role-definition "$ROLE_JSON" --query id -o tsv)
test -n "$ROLE_ID" && test -n "$PRINCIPAL" && test -n "$VM_SCOPE"
az role assignment create --subscription "$SUB" --assignee-object-id "$PRINCIPAL" --assignee-principal-type ServicePrincipal --role "$ROLE_ID" --scope "$VM_SCOPE" --output none
az role assignment list --subscription "$SUB" --assignee "$PRINCIPAL" --all --fill-principal-name false --query '[].{role:roleDefinitionName,scope:scope}' -o table
```

Confirm a single grant on the intended VM and no inherited broad access, opposite-environment access or extra federation. Check directory group membership and effective access in IAM. An operator with restricted directory read can use the portal or a tenant administrator. Do not expand the Actions role to troubleshoot provisioning or account visibility.

### 5. Bootstrap the VM, certificates, telemetry and GHCR

Send only the approved tracked tree. Record the exact SHA. Run commands one at a time and stop on any failure. Use a fresh destination for each revision. The SSH host name should be snippet-dev or snippet-prod.

```bash
REV=$(git rev-parse HEAD)
git archive "$REV" | ssh -i "$KEY" "snippetadmin@$IP" "mkdir -p release-$REV && tar -x -C release-$REV"
ssh -i "$KEY" "snippetadmin@$IP"
```

On that VM set DEPLOY_ENV, DOMAIN and REV again to the matching values. Use the full certificate name. Keep port 80 free until the initial standalone issuance completes.

```bash
cd "$HOME/release-$REV"
sudo bash deploy/azure/host.sh "$DEPLOY_ENV"
sudo docker node ls
systemctl is-active walinuxagent
sudo certbot certonly --standalone --cert-name "$DOMAIN" -d "$DOMAIN"
sudo bash observability/install-agent.sh
bash observability/install-agent.sh --verify
sudo env DEPLOY_ENV="$DEPLOY_ENV" NR_REVISION=1 bash observability/configure.sh
```

Expect one Ready/Leader, a certificate in /etc/letsencrypt/live under the exact domain, and “newrelic.jar: OK”. Use a separate New Relic Ingest – License key per manager at the hidden prompt. The [agent pin](observability/README.md) is 9.5.0 with SHA-256 `411587286dbb83b06fcdd042ad1c9c1818655831366717aef3611962ea2c1b73`. The Java agent and Vector use separate Swarm secret files. Configure once per revision. On an interrupted setup inspect the secret names before proceeding. Keep the previous pair during rotation.

Create separate random auth_password, snippet_password and service_key values in a password manager for each VM. Use 64 hexadecimal characters for each value. The JVM services in one environment share only their internal service key. Use a privileged Bash session with tracing off. Never put a value in history or in a deployment variable.

```bash
set +x
sudo -v
for suffix in auth_password snippet_password service_key
do
  name="${DEPLOY_ENV}_${suffix}_1"
  if sudo docker secret inspect "$name" >/dev/null 2>&1; then continue; fi
  read -rsp "Enter $name from the vault " value
  echo
  [[ $value =~ ^[a-fA-F0-9]{64}$ ]] || { unset value; break; }
  printf '%s' "$value" | sudo docker secret create "$name" -
  unset value
done
sudo docker secret ls --format '{{.Name}}'
```

Require five environment-prefixed entries including nr_apm_1 and nr_log_1. Existing PostgreSQL volumes retain role passwords. Preserve manager disks and test encrypted backups and restore in isolation before updates. Named volumes hold both PostgreSQL databases, Redis AOF and Azurite blobs on each independent manager. A single VM per environment permits downtime and is not high availability.

### 6. Authenticate package pulls and configure the environments

On each manager use a separate short-lived, read-only [GHCR credential](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry) for an approved account with package read access only. With classic PAT authentication select read:packages and authorize SSO if required. Prefer a configured credential helper. Without one, Docker stores a reversible value in root's config. Keep /root/.docker mode 0700 and its config 0600 and rotate before expiry. The manager is a privileged trust boundary. Swarm also retains registry authorization for service pulls. The following commands run **over the administrator's SSH session** in the approved checkout, never through Azure commands. Set GHCR_USER to the login name. Enter the token only at Docker's interactive password prompt.

```bash
sudo -H docker login ghcr.io --username "$GHCR_USER"
sudo chmod 0600 /root/.docker/config.json
while read -r image; do
  sudo -H docker pull --platform linux/amd64 "$image" || break
  sudo -H docker image inspect --format '{{.Os}}/{{.Architecture}} {{index .Config.Labels "org.opencontainers.image.revision"}}' "$image"
done < <(jq -r 'to_entries[] | select(.key | endswith("_IMAGE")) | .value' deploy/manifest.json)
```

Require all four pulls and linux/amd64 with the published revisions. Compare the UI revision with the manifest. Keep tokens out of command lines, Git, current shell variables, Azure Run Command and job outputs. No credential is copied from a manager to GitHub.

For hosted acceptance use a separate package-read account or narrowly entitled credential. In Settings → Environments → acceptance create GHCR_USER as a variable and GHCR_READ as a secret. The workflow checks the pair and logs Docker out before running Cypress. If package owners have separately approved and verified GITHUB_TOKEN access, omit both. Consider the [fork access risk of a public repository](https://docs.github.com/en/packages/learn-github-packages/configuring-a-packages-access-control-and-visibility) before granting it access to restricted packages. A read-only audit warning does not validate a release. Actual image pulls are mandatory.

1. Create separate Auth0 SPAs and isolated API audiences for acceptance, DEV and PROD using approved tenants. Use the existing database connection and the approved Post Login action for each. Mirror the established access-token claims under AUTH0_CLAIMS_NAMESPACE with no trailing slash. Require /user as Boolean true for authorized users, /email and /name as strings, plus sub, correct issuer and audience. Do not grant a role to every login. Use only dedicated Owner and Reader credentials for acceptance. Confirm API consent and that Reader's login is its email.
2. In each SPA's Settings enter its origin as both Allowed Callback URLs and Allowed Web Origins. Use https:// followed by that environment's DuckDNS hostname. Allowed Logout URLs must include the same origin plus /login. Only the acceptance SPA needs http://localhost:3000 and http://localhost:3100 plus each /login return URL. Preserve the existing development SPA.

Set these **environment** variables and secrets, keeping dev and prod values separate. Back on the admin workstation, use the matching SUB, TENANT, CLIENT, VM_ID and DOMAIN for the VM just checked. Use lowercase UUIDs. VM_ID is the immutable UUID, distinct from VM_SCOPE.

```bash
gh variable set AZURE_SUBSCRIPTION_ID --repo "$REPO" --env "$DEPLOY_ENV" --body "$SUB"
gh variable set AZURE_TENANT_ID --repo "$REPO" --env "$DEPLOY_ENV" --body "$TENANT"
gh variable set AZURE_CLIENT_ID --repo "$REPO" --env "$DEPLOY_ENV" --body "$CLIENT"
gh variable set AZURE_VM_ID --repo "$REPO" --env "$DEPLOY_ENV" --body "$VM_ID"
gh variable set DOMAIN --repo "$REPO" --env "$DEPLOY_ENV" --body "$DOMAIN"
```

| Environment | Additional variables | Secrets |
| --- | --- | --- |
| All three | AUTH0_ISSUER_URI including https and trailing slash, AUTH0_CLIENT_ID, AUTH0_AUDIENCE, AUTH0_CLAIMS_NAMESPACE | No Auth0 management secret |
| acceptance | AUTH0_DOMAIN equal to issuer hostname, GHCR_USER for the protected package login | AUTH0_USERNAME, AUTH0_PASSWORD, AUTH0_READER_USERNAME, AUTH0_READER_PASSWORD, GHCR_READ |
| dev and prod | SECRET_REVISION=1, ENABLE_NEW_RELIC=true, NR_REGION=us or eu, numeric NR_ACCOUNT, NR_REVISION=1 | No Azure, SSH, GHCR or New Relic secret in Actions |

Use Settings → Environments → the matching environment → Add environment secret or variable. Keep unknown values unset until verified. No UI_CONTENTS_READ token is needed. The reviewed manifest is the single source of expected engine version. Repeat steps 2–6 with the other environment before requesting promotion. The repository-wide OIDC template is set only once.

### 7. Run final-image acceptance and DEV

Only after release authorization, from the approved main checkout, verify policy and dispatch the manual workflow. The dispatch accepts only the promotion flag. A manifest change needs its own reviewed PR.

```bash
python3 -B deploy/azure/policy.py audit
test "$(git rev-parse HEAD)" = "$(gh api "repos/$REPO/branches/main" --jq .commit.sha)"
gh workflow run release.yml --repo "$REPO" --ref main -f promote=false
gh run list --repo "$REPO" --workflow release.yml --limit 3 --json databaseId,headSha,status,createdAt
```

Use the matching databaseId as RUN_ID. Check the head SHA against REV.

```bash
gh run watch "$RUN_ID" --repo "$REPO" --exit-status
gh run view "$RUN_ID" --repo "$REPO" --json jobs --jq '.jobs[] | [.name,.conclusion]'
```

Expect validate, acceptance and dev / deploy success with prod skipped. Confirm protected routes 3/3, home 3/3, add 2/2 and detail 5/5. Capture the step summary with SHA, digests and release ID. Confirm OIDC login to the intended identity and the exact target VM. Hosted CI alone cannot establish Azure connectivity. Use an independent external resolver and browser for the public probes below.

### 8. Verify each running environment

On the matching VM from the approved checkout after first deployment run the following. The [Certbot switch to webroot](https://eff-certbot.readthedocs.io/en/stable/using.html) lets Nginx keep port 80 while renewal serves challenges. The hook validates configuration, checks the lineage and reloads the running proxy.

```bash
sudo docker stack services "snippet_$DEPLOY_ENV"
sudo docker service ps "snippet_${DEPLOY_ENV}_redis-init"
curl -sSI "http://$DOMAIN/login"
curl -fsS "https://$DOMAIN/api/actuator/health"
curl -fsS "https://$DOMAIN/rules" | grep 'id="root"'
curl -sS -o /dev/null -w '%{http_code}\n' "https://$DOMAIN/api/snippets"
sudo certbot reconfigure --cert-name "$DOMAIN" --authenticator webroot --webroot-path /var/www/acme
sudo install -D -m 0755 deploy/renew-hook.sh /etc/letsencrypt/renewal-hooks/deploy/snippet-reload
sudo certbot renew --cert-name "$DOMAIN" --dry-run --run-deploy-hooks
systemctl is-active certbot.timer
```

Expect 11 long-running services at 1/1 including Vector, redis-init Complete, only gateway ports 80 and 443, 308 to HTTPS, UP, the SPA root, 401, successful simulated renewal and active timer. Repeat web checks externally. On DEV use dedicated test accounts with disposable data. Verify both logout locations and account switching, Reader denial and revocation, the new version fields and saved lint diagnostics, invalid source diagnostics, file replacement, both downloads, live WSS output, two sequential prompts, cancellation, saved tests and automatic rule reprocessing. Keep destructive scenarios off PROD.

### 9. Verify New Relic ingestion

Check APM for auth-service-dev, snippet-service-dev and printscript-service-dev. In each service check JVM heap, garbage collection, request rate and error rate. Follow a real Snippet to Auth or PrintScript trace. Generate an anonymous denial, authorized creation and edit, execution and asynchronous analysis. In Query Builder use the matching account and time window. Repeat with prod suffix and environment after approval. No ingest keys are needed in queries.

```sql
SELECT count(*) FROM Transaction WHERE appName IN ('auth-service-dev','snippet-service-dev','printscript-service-dev') FACET appName SINCE 30 minutes ago

SELECT uniqueCount(appName) FROM Transaction WHERE appName LIKE '%-dev' AND traceId IS NOT NULL FACET traceId SINCE 30 minutes ago LIMIT 10

SELECT count(*) FROM TransactionError WHERE appName LIKE '%-dev' FACET appName, error.class SINCE 30 minutes ago

SELECT count(*) FROM Log WHERE environment = 'dev' FACET service, message SINCE 30 minutes ago LIMIT MAX

SELECT count(*) FROM Log WHERE environment = 'dev' AND analysis IS NOT NULL FACET analysis SINCE 30 minutes ago

SELECT count(*) FROM Log WHERE environment = 'dev' AND engine IS NOT NULL FACET engine, message SINCE 24 hours ago

SELECT count(*) FROM Log WHERE environment = 'dev' AND (request_uri IS NOT NULL OR authorization IS NOT NULL OR password IS NOT NULL OR input IS NOT NULL OR content IS NOT NULL) SINCE 30 minutes ago
```

Expect transactions for three services, a trace crossing service boundaries and filtered events from proxy-dev and the exercised services. A quiet error stream can legitimately be empty. Compare a known number of denied requests with logs. The last query should return zero. Inspect field names and a small sanitized sample in the console for unexpected values. Do not export raw logs. Agent log forwarding is disabled, Vector alone forwards allowlisted Logback and Nginx events. UDP and Unix datagrams can drop events during restarts. Retries can duplicate events. The supplied Asset image has no verified agent or secure logging interface. Its own logs stay local. Check storage via real uploads, downloads and upstream traces. Never attest to ingestion from a filter test alone.

### 10. Production approval and recovery

After DEV, record the approved main SHA, manifest, configuration revisions, image digests, backups, restore evidence, HTTPS, telemetry and acceptance results. Obtain explicit production authorization. Confirm main is unchanged and dispatch with the same approved manifest. This runs acceptance and DEV again before the protected production job.

```bash
test "$REV" = "$(gh api "repos/$REPO/branches/main" --jq .commit.sha)"
gh workflow run release.yml --repo "$REPO" --ref main -f promote=true
gh run list --repo "$REPO" --workflow release.yml --limit 3
```

Require an independent configured reviewer to inspect that run and approve only prod in Review deployments. Do not bypass. Watch the new RUN_ID as in step 7. Confirm all jobs succeeded. Repeat steps 8 and 9 for PROD and retain sanitized evidence. Never run destructive test cases on PROD.

If a job fails, stop promotion. Check the command from the authorized admin workstation with the matching VM_SCOPE. This query avoids displaying script bodies, command output and error streams.

```bash
az rest --method get --url "https://management.azure.com$VM_SCOPE/runCommands/snippet-release?api-version=2025-04-01&\$expand=instanceView" --query '{provisioning:properties.provisioningState,execution:properties.instanceView.executionState,exit:properties.instanceView.exitCode,ended:properties.instanceView.endTime}'
```

On the matching host use `sudo docker stack services "snippet_$DEPLOY_ENV"` and `sudo docker service ps "snippet_${DEPLOY_ENV}_snippet-service"`. A timed-out or canceled workflow may leave the guest running. Wait for a terminal result and inspect actual service digests. Never resubmit on unknown state. A previous receipt cannot pass a fresh dispatch. Inspect manager-local logs privately if needed. Check provisioning failures against Linux guest agent health, exact federation claims, scoped RBAC, registry credentials and GitHub connectivity.

Do not delete data or secrets. Check Flyway compatibility before restoring any older release. Individual Swarm updates can roll back while other services remain changed. If necessary, restore the last approved manifest and compatible infrastructure, configuration and secret revisions through a new reviewed main PR. Dispatch a **new** workflow run. Re-running a previous attempt is intentionally rejected. The same DEV checks and independent approval apply to PROD rollback. If no known-good release exists, keep the environment isolated and repair forward after review.

## Assignment acceptance matrix

| Requirement | Implemented | Evidence and remaining verification |
| --- | --- | --- |
| Architecture and user stories | Component diagram in README and sequences below | 16 use cases mapped here |
| Stories 1–4, file/editor creation and edits | Validated source, description, version, saved source revalidation | Creation and editor update passed on host. Latest metadata, file update and invalid diagnostics need browser review |
| Stories 5–6, list and detail | Ownership, search, pagination, language and compliance filters and order, saved lint diagnostics, detail and tests | Search, rows and detail passed. Check language order, permissions and all filter combinations on DEV |
| Story 7, sharing | OWNER grants and revokes READ | Share passed. Verify real Reader access and subsequent revocation |
| Stories 8–10, tests and interactive execution | Ordered I/O, per-test streaming, authentication, cancellation and disconnect handling | CI and host execution passed. Verify multi-input and insufficient-input behavior over public WSS |
| Stories 11–16, rules, downloads and analysis | Persisted rules, both downloads, outbox, retries, recovery and revision protection | Backend CI and manual format scenario passed. Verify live recovery on isolated infrastructure and automatic updates |
| Authentication and logout | Auth0, JWT audience and claims, query and socket cleanup | Host login and Node logout tests passed. Repeat account switching in deployed browser |
| New parser release | Engine discovery and validation ledger distinct from lint | Published version discovery previously exercised. Changed semantics simulated by regression tests. Keep engine 1.1.5 |
| Monitoring and logging | Agent, filtered Java and Nginx events, trace and error configuration | DEV ingestion verified by operator. Check PROD separately. Asset visibility remains limited |
| Two environments, Swarm and TLS | Template, DNS utility, proxy, renewal hook, persistent volumes | Operator verified Azure DEV HTTPS and renewal. Verify PROD separately |
| Release and rollback | Protected promotion using four immutable references | DEV and final-image acceptance verified by operator. Check isolated task replacement after migration. Restore rehearsal and production approval pending |

## Important sequences

```mermaid
sequenceDiagram
  participant UI
  participant S as SnippetService
  participant A as AuthService
  participant P as PrintScript
  participant B as AssetService
  participant DB as PostgreSQL
  UI->>S: Create or edit with JWT
  opt Edit
    S->>A: Check write permission
  end
  S->>P: Validate saved language version and source
  alt Invalid
    S-->>UI: Diagnostics
  else Valid
    S->>B: Store source revision
    S->>DB: Persist metadata and revision
    opt Creation
      S->>A: Register owner
    end
    S-->>UI: Receipt, pending registration or update response
  end
```

```mermaid
sequenceDiagram
  participant UI
  participant S as Authorized gateway
  participant P as PrintScript
  UI->>S: WSS START or START_TEST with JWT
  S->>S: Verify access and load immutable source
  S->>P: Start interpreter
  loop Until terminal event
    P-->>S: Output or numbered input request
    S-->>UI: Stream progress
    opt Input requested
      S->>P: Matching user input or next saved input
    end
  end
  S-->>UI: Completion, test comparison, cancellation or error
```

```mermaid
sequenceDiagram
  participant DB as PostgreSQL
  participant Relay
  participant Redis
  participant Worker
  participant P as PrintScript
  Relay->>DB: Claim committed outbox event
  Relay->>Redis: Publish
  Redis-->>Worker: Deliver or recover pending message
  Worker->>DB: Claim event and check revision
  Worker->>P: Lint, format or test
  Worker->>DB: Record result if revision still matches
  Worker->>Redis: Acknowledge completed work
  Note over DB,Worker: Retry transient failures and isolate exhausted events
```
