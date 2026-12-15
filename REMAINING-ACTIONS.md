# Snippet Searcher release handoff

## Decision and evidence

All deployment work remains pre-release. Keep the current snippet-v14 data and isolated acceptance stack intact. No Azure resources, live DNS changes, certificates, external accounts, image releases, protected merges or production promotions were requested from a provider. The five drafts below target dev. Hold promotion for a green run against the actual GHCR digests and the independent environment checks below.

### Review order

| Order | Local repository and branch | Local source | Reviewed remote head | Base dev | Draft | Successful check |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | auth-service · feature/release-checks | `4f2b2b6` | `eb6d42a` | `db08b53` | [#6](https://github.com/IngSis26-G14/auth-service/pull/6) | [49483581333](https://github.com/IngSis26-G14/auth-service/actions/runs/49483581333) |
| 2 | printscript-service · feature/release-checks | `1591d6f` | `d186d3d` | `1af5f0a` | [#6](https://github.com/IngSis26-G14/printscript-service/pull/6) | [49483603946](https://github.com/IngSis26-G14/printscript-service/actions/runs/49483603946) |
| 3 | snippet-service · feature/engine-revalidation-regression | `5264484` | `375d7dc` | `eb96cc0` | [#14](https://github.com/IngSis26-G14/SnippetService/pull/14) | [49484672656](https://github.com/IngSis26-G14/SnippetService/actions/runs/49484672656) |
| 4 | printscript-ui · feature/cypress-acceptance | `0047a8a` | `68fc748` | `30d7ead` | [#5](https://github.com/IngSis26-G14/printscript-ui/pull/5) | [49486370624](https://github.com/IngSis26-G14/printscript-ui/actions/runs/49486370624) |
| 5 | snippet-infrastructure · feature/swarm-release | `5bfa9a2` | `09ad211` | `853860b` | [#3](https://github.com/IngSis26-G14/snippet-infrastructure/pull/3) | [49486064442](https://github.com/IngSis26-G14/snippet-infrastructure/actions/runs/49486064442) |

These are implementation checkpoints before this handoff. Remote branches use the prefix `feature/release-review-` with suffixes `4f2b2b6`, `1591d6f`, `171de58`, `ef6c473`, `ab058e6` in table order. Shell fetch could not resolve GitHub. GitHub's connector supplied branch and comparison data and published identical Git trees with separate commit IDs, preserving the local history. Fetch before continuing on the remote branches. Avoid pushing the divergent local histories over them. At inspection each dev matched main (UI uses master). AssetService local main `e94c50d` trails remote main/dev `416aa4e` by two commits. It is a scaffold outside the image path. The supplied university AssetService digest is unchanged.

```bash
cd ~/Desktop/Facultad/IngSis/Grupo11
for repo in auth-service printscript-service snippet-service printscript-ui snippet-infrastructure asset-service
do
  git -C "$repo" fetch origin
  git -C "$repo" status -sb
done
cd snippet-infrastructure
gh pr checks 3 --repo IngSis26-G14/snippet-infrastructure
```

Expect no modified files and a green Check deployment. Review each draft in order, including migrations and the acceptance diff. Freeze unrelated pushes. Require CI on dev and the default branch. Only after explicit approval mark ready and merge each to dev using GitHub. Wait for CI and Publish image on each application dev commit. Record each **Verified image** digest and source SHA from the job summary. Verify the four package access grants first. Require the infrastructure check and review a separate dev to main infrastructure PR before merging it with approval. Dispatch is restricted to infrastructure main. Production uses the same digests. App default branch publication is unnecessary for promotion.

### Test evidence

Local Gradle results from 15 December 2026 use all TEST XMLs under build/test-results/test and the top-level counters in build/reports/jacoco/test/jacocoTestReport.xml. These precede the disconnect fix. Each subsequent backend PR ran Gradle check and enforced coverage in CI.

| Service | Classes | Passed | Lines | Branches | Instructions |
| --- | ---: | ---: | --- | --- | --- |
| Auth | 9 | 62 | 483/586 (82.42%) | 138/243 (56.79%) | 2199/2852 (77.10%) |
| Snippet | 14 | 171 | 3004/4204 (71.46%) | 938/1502 (62.45%) | 14056/19933 (70.52%) |
| PrintScript | 5 | 40 | 476/665 (71.58%) | 182/310 (58.71%) | 2601/3672 (70.83%) |

- 273 passed with zero failures, errors or skips. Do not add the earlier 79 selected cases. The 2026 Snippet Searcher Consigna and Casos de uso text specifies no numerical coverage threshold. Each build requires JaCoCo LINE COVEREDCOUNT ≥ 1. All satisfy it. There is no basis here for a stronger course percentage. Check any separately issued grading rubric before submission.
- [Snippet CI 49483598531](https://github.com/IngSis26-G14/SnippetService/actions/runs/49483598531) failed when the browser received the close frame before the gateway finished disconnect handling. The transport is now checked before connecting and sending START. The test waits for the real server callback during asset retrieval and still forbids downstream connection. The next full CI passed.
- Frontend lint, TypeScript/Vite build and 18 Node tests passed, including logout and the new creation payload test. Vite warns about a 714 kB JS chunk. The four images were built on the host at the earlier checkpoint. The isolated host result was protected routes 3/3, home 3/3, creation 2/2 and detail 5/5. The [13-scenario review](ACCEPTANCE.md) traces the changes from f340e64. The suite and config match 72946af. Inventory passed. The latest application edits still need the hosted real Auth0 gate.
- The UI image makes the default JSON readable. CI renders only domain, clientId and audience with mode 0644, overriding restrictive umasks. Swarm mounts it as 0444. Runtime settings override public build defaults. The build allowlists omit local credentials. None of the four local Cypress username or password values matched the rebuilt dist files. Use BuildKit secret mounts for private Gradle dependencies. Historical example database values must be treated as public. Rotate any reused passwords with the real database roles during backed-up maintenance.
- Infrastructure CI compiled the Azure Bicep template, syntax-checked scripts, ran five offline configuration tests, rendered both Swarm configurations, exercised invalid inputs and the Nginx stderr filter, passed all three Vector tests and checked the downloaded Java agent twice. It started the proxy in a disposable single-node Swarm, checked ACME webroot and 308 redirect and verified a changed TLS certificate fingerprint after running the actual reload hook.
- [Run 49485535940](https://github.com/IngSis26-G14/snippet-infrastructure/actions/runs/49485535940) caught an unsupported node update using self. Bootstrap and hooks now resolve the real node ID. [Run 49485729077](https://github.com/IngSis26-G14/snippet-infrastructure/actions/runs/49485729077) hit Maven HTTP 429. The installer now tries the official vendor endpoint with a Maven fallback, always checks the same SHA and CI avoids duplicate push and PR jobs.
- No developer-machine Docker socket or Electron retry. Keep macOS protections intact. Stop on any new security alert and record the command and time. [Host checks](HOST-CHECKLIST.md) cover optional local verification. Hosted checks are separate from the local stack.

## Operator actions in order

Start a separate clean checkout on the admin machine after approved integration. The existing local working copies can stay on their feature branches.

```bash
gh repo clone IngSis26-G14/snippet-infrastructure snippet-release-admin -- --branch main --single-branch
cd snippet-release-admin
git log -1 --format='%H %s'
```

Verify that this is the approved main revision. Stop on a failed command or an unexpected environment.

### 1. Approve a budget and reserve two names

Use a trusted admin workstation with Bash, Python 3.9+, Azure CLI with Bicep, SSH and GitHub CLI. Work from an approved infrastructure main checkout after the reviews above. Verify the active subscription ID against the Azure portal, available credits, region, SKU quota, OS disk cost, two Standard public IPs, egress and storage. No size is guaranteed free. Start by pricing Standard_B2ms, then size from measured memory and CPU headroom. Use an allowed region and a compatible AMD64 SKU available there. Do not change billing, subscription or limits. If hosts already exist, verify their isolation and omit provisioning.

Sign in to [DuckDNS](https://www.duckdns.org/) and reserve two distinct unused labels. Never log its token. Run the following for dev and repeat with prod, using a separate key, address and DNS label. Set SUB, REGION, ADMIN_IP and DOMAIN to the approved subscription UUID, Azure location code, administrator's current public IPv4 and full environment hostname. Replace example values before use.

```bash
export DEPLOY_ENV=dev
export SUB='REPLACE_UUID' REGION='REPLACE_REGION' ADMIN_IP='REPLACE_IPV4'
export DOMAIN='REPLACE_LABEL.duckdns.org'
KEY="$HOME/.ssh/snippet-$DEPLOY_ENV"
test -e "$KEY" || ssh-keygen -t ed25519 -f "$KEY"
az login --output none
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

### 2. Bootstrap each approved host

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

### 3. Configure identity, registry and runners

1. Create separate Auth0 SPAs and isolated API audiences for acceptance, DEV and PROD using approved tenants. Use the existing database connection and the approved Post Login action for each. Mirror the established access-token claims under AUTH0_CLAIMS_NAMESPACE with no trailing slash. Require /user as Boolean true for authorized users, /email and /name as strings, plus sub, correct issuer and audience. Do not grant a role to every login. Use only dedicated Owner and Reader credentials for acceptance. Confirm API consent and that Reader's login is its email.
2. In each SPA's Settings enter its origin as both Allowed Callback URLs and Allowed Web Origins. Use https:// followed by that environment's DuckDNS hostname. Allowed Logout URLs must include the same origin plus /login. Only the acceptance SPA needs http://localhost:3000 and http://localhost:3100 plus each /login return URL. Preserve the existing development SPA.
3. In GitHub Packages grant the PrintScript service access to the published 1.1.5 libraries and grant infrastructure Actions read access to all four image packages. In the UI repository set public Actions variables AUTH0_DOMAIN, AUTH0_CLIENT_ID, AUTH0_AUDIENCE before image publication. Use public defaults only.
4. In infrastructure Settings → Environments create acceptance, dev and prod, restricted to main. Require an independent reviewer and prevent self-review on prod. Disable administrative bypass. The release checks the [reviewer rule](https://docs.github.com/en/rest/deployments/environments) before requesting PROD. With one developer arrange an authorized independent reviewer. If the plan or organization cannot enforce protection, keep PROD blocked.
5. Create two [restricted runner groups](https://docs.github.com/en/actions/how-tos/manage-runners/self-hosted-runners/manage-access), one per environment. Allow only this private repository and its reviewed `IngSis26-G14/snippet-infrastructure/.github/workflows/deploy.yml@refs/heads/main`. Docker control is equivalent to privileged host access. Do not register unrestricted manager runners or allow pull request jobs. If workflow restrictions are unavailable, leave deployments disabled.

| Scope | Variables | Secrets |
| --- | --- | --- |
| Each environment | AUTH0_ISSUER_URI=https://tenant-host/ with trailing slash, AUTH0_CLIENT_ID, AUTH0_AUDIENCE, AUTH0_CLAIMS_NAMESPACE, EXPECTED_ENGINE_VERSION=1.1.5 | Separate credentials below |
| acceptance | AUTH0_DOMAIN equal to the issuer hostname | UI_CONTENTS_READ scoped to read UI contents, AUTH0_USERNAME, AUTH0_PASSWORD, AUTH0_READER_USERNAME, AUTH0_READER_PASSWORD |
| dev and prod | DOMAIN, SECRET_REVISION=1, ENABLE_NEW_RELIC=true, NR_REGION=us or eu, numeric NR_ACCOUNT, NR_REVISION=1 | Keep all service and ingest secrets on the manager |

On each VM use the snippet-runner user created by [Docker bootstrap](https://docs.docker.com/engine/install/ubuntu/). Sign in to GHCR with a dedicated read:packages token at the password prompt. Keep its Docker configuration private. Use the Linux x64 download URL, SHA-256 and short-lived registration token displayed under organization Settings → Actions → Runners → New self-hosted runner. Set RUNNER_URL, RUNNER_SHA256, RUNNER_GROUP, GHCR_USER and DEPLOY_ENV inside the runner shell. Enter the registration token interactively.

```bash
sudo -iu snippet-runner
umask 077
docker login ghcr.io --username "$GHCR_USER"
mkdir -p actions-runner && cd actions-runner
curl -fL "$RUNNER_URL" -o runner.tar.gz
printf '%s  runner.tar.gz\n' "$RUNNER_SHA256" | sha256sum -c -
tar xzf runner.tar.gz
./config.sh --url https://github.com/IngSis26-G14 --runnergroup "$RUNNER_GROUP" --name "snippet-$DEPLOY_ENV" --labels "snippet-$DEPLOY_ENV"
exit
sudo bash -c 'cd /home/snippet-runner/actions-runner && ./svc.sh install snippet-runner && ./svc.sh start && ./svc.sh status'
```

The runner must show Online and Idle with Linux, X64 and only its matching custom label. Confirm separate package access by pulling one reviewed digest under each runner account. Keep SSH keys outside Actions.

### 4. Release DEV

From approved infrastructure main set UI_REVISION to the full published UI dev SHA. Set UI_IMAGE, AUTH_IMAGE, SNIPPET_IMAGE and PRINTSCRIPT_IMAGE to the four verified references, including **ghcr.io/ingsis26-g14/**, package name and @sha256 with all 64 hex digits. Expected packages are printscript-ui, auth-service, snippetservice and printscript-service. Reject tags. Compare the summaries with the intended dev commits and save the previous known-good manifest first.

```bash
REPO=IngSis26-G14/snippet-infrastructure
release=(gh workflow run release.yml --repo "$REPO" --ref main -f "ui=$UI_IMAGE" -f "ui_revision=$UI_REVISION" -f "auth=$AUTH_IMAGE" -f "snippet=$SNIPPET_IMAGE" -f "printscript=$PRINTSCRIPT_IMAGE")
"${release[@]}" -f promote=false
gh run list --repo "$REPO" --workflow release.yml --limit 3
gh run watch "$RUN_ID" --repo "$REPO" --exit-status
```

Set RUN_ID from the matching dispatch in the list before watching. Require validate, all 13 real Cypress cases on the hosted disposable stack and DEV success. PROD should be skipped. The release rejects an unrelated UI revision, missing cases, failed, pending or skipped tests, rolled-back services, mismatched images, wrong engine, failed TLS, wrong public settings or anonymous API access. CI checks application image labels and linux/amd64 after publishing. No rebuild occurs on the manager. Check public DNS from outside Azure as the deployment smoke test resolves the manager locally.

### 5. Verify each running environment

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

### 6. Verify New Relic ingestion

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

### 7. Production decision and recovery

After reviewing backups, the DEV smoke results, the acceptance record and actual telemetry, obtain explicit authorization to request promotion. With the **same** manifest and infrastructure revision run `"${release[@]}" -f promote=true` from the administration shell. This reruns acceptance and DEV before waiting for the protected prod job. Require an independent human to approve that exact run. Repeat sections 5 and 6 on PROD and retain the deployment summary and certificate expiry. No prod run has been initiated.

If an update fails, stop promotion. Inspect `sudo docker stack services "snippet_$DEPLOY_ENV"` and `sudo docker service ps "snippet_${DEPLOY_ENV}_snippet-service"`. Preserve the failing release ID and sanitized states. Automatic rollback applies to individual services. A failed smoke check does not undo database migrations. Review schema compatibility and restore evidence before redeploying the prior recorded digests, UI revision, approved infrastructure and secret revisions with a fresh run ID. Revert incompatible infrastructure via a reviewed PR. Use the same approval process for PROD recovery. Never remove volumes or reuse DEV credentials.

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
| Monitoring and logging | Agent, filtered Java and Nginx events, trace and error configuration | Checksum and Vector tests passed. Real ingestion and Asset visibility remain limited as above |
| Two environments, Swarm and TLS | Template, DNS utility, proxy, renewal hook, persistent volumes | CI exercised a disposable Swarm and temporary certificate. Azure, public DNS, Let's Encrypt and renewal timer remain pending |
| Release and rollback | Protected promotion using four immutable references | Draft checks only. Actual image publication, hosted acceptance, manager deployments, restore rehearsal and production approval remain pending |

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
