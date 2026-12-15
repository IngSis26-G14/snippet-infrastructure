# DEV and PROD release settings

Use two independent Linux AMD64 single-manager Swarms on existing hosts.
Each environment owns a DNS name, Auth0 SPA, manager, stack, runner, secrets
and local volumes. Restrict public application ingress to TCP 80 and 443.
Keep Swarm and administrative traffic private. Only the gateway publishes
ports. Back up PostgreSQL, Redis and blob volumes and test restoration.
This design has one replica per service and can interrupt traffic on updates.

See [remaining actions](REMAINING-ACTIONS.md) for the Azure plan, setup and verification.
No infrastructure has been provisioned by these changes.

## Build, release and run

Application workflows compile, test and publish AMD64 images to GHCR.
Give PrintScriptService permission to read the published 1.1.5 packages.
Set UI repository variables AUTH0_DOMAIN, AUTH0_CLIENT_ID and AUTH0_AUDIENCE
for public build defaults. Spring checks require nonempty JaCoCo coverage.
The available Snippet Searcher assignment and use cases specify no minimum
percentage. UI checks run lint, Cypress type checking, the build and Node tests.

Record the infrastructure commit, UI commit and full GHCR digests under
ghcr.io/ingsis26-g14 for auth-service, snippetservice, printscript-service
and printscript-ui. Keep the release ID, secret revisions, agent checksum
and environment settings with the release record. Public Auth0 settings are
mounted at runtime. DEV and PROD promote identical application digests.
The supplied Asset image is pinned independently. Base dependencies such
as PostgreSQL and Redis use version tags. Record their resolved digests too.

## GitHub configuration

Protect main on the infrastructure repository. Restrict the acceptance,
dev and prod environments to that branch. Configure independent required
reviewers and prevent self-review for prod. Keep production disabled until
the approval rules are active. Only authorize reviewed commits for acceptance
because the UI repository code will run with dedicated test credentials.

Use separate trusted runner groups restricted to the reviewed deployment
workflow on main. Label the manager runners snippet-dev and snippet-prod.
Docker access is privileged. Never execute pull request code on these hosts.
Authenticate each runner account to GHCR with package read access only.
The release workflow does not require SSH keys.

| Where | Values to configure |
| --- | --- |
| All three environments | AUTH0_ISSUER_URI with trailing slash, AUTH0_CLIENT_ID, AUTH0_AUDIENCE, AUTH0_CLAIMS_NAMESPACE, EXPECTED_ENGINE_VERSION set to 1.1.5 |
| acceptance | AUTH0_DOMAIN without scheme, UI_CONTENTS_READ secret scoped to the private UI repository, AUTH0_USERNAME, AUTH0_PASSWORD, AUTH0_READER_USERNAME and AUTH0_READER_PASSWORD secrets |
| dev and prod | DOMAIN under duckdns.org without scheme, SECRET_REVISION initially 1, ENABLE_NEW_RELIC set to true |
| Telemetry enabled | NR_REGION set to us or eu, numeric NR_ACCOUNT and NR_REVISION. Keep the license in manager secrets. |

Grant the infrastructure workflow package read access to all images.
The hosted acceptance job uses new Compose volumes and disposable internal
credentials for each run. It verifies the UI commit and image revision,
compares the 13 scenarios against the versioned acceptance inventory and
requires every case to pass. Test data comes from real authenticated UI
operations. No existing DEV data is copied. Review assertion changes against
the [acceptance map](ACCEPTANCE.md) before approving a UI revision.

Dispatch Promote release on main with reviewed digests and the full UI
commit on the UI dev branch. Acceptance must pass before DEV starts. Production requires the
promote flag, successful DEV and acceptance jobs, and the configured
environment approval. Check the host evidence before approving.

## Readiness and rollback

PostgreSQL and Redis have health probes. Spring services can restart while
dependencies initialize. The Redis initializer tolerates an existing group.
Readiness checks include replicas, update state, application image references,
engine discovery, TLS API health and public client settings. Asset and
Azurite have no application-level readiness probe here. Verify storage
with a disposable create and download before promotion.

Swarm rolls an individual service back on update failure. A failed external
check stops promotion but does not revert the whole stack. For authorized
recovery use the previous reviewed infrastructure revision, application
digests, public settings and secret revisions with a fresh RELEASE_ID.
Check database migration compatibility and backups first. Service rollback
cannot undo migrations. The manager entry point is deploy/release.sh with
the deploy argument and the environment defined in deploy.yml. Retain old
secrets and configs until rollback is no longer needed. Disabling an existing
telemetry overlay also requires retiring its orphaned forwarder after review.

## Credential hygiene

Local database passwords matched values in tracked examples during review.
The examples now use placeholders. Treat historical values as public and
never reuse them outside this installation. Rotate the actual database
roles and untracked environment settings together during an approved
maintenance window with backups. PostgreSQL initializes its password only
on an empty volume. Editing an environment file alone cannot rotate it.
