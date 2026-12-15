# Snippet Searcher host verification

Run individual checks only on a trusted host with permission for that step.
Stop at any security warning and record the exact command and time. Leave
macOS protections enabled. Do not run the release steps on the local Mac.
Do not post credentials, raw callback URLs or unfiltered runner logs.

## 1. Existing local workspace

Use Node 22 and JDK 21. The diff against f340e64 is intentional. Review it
against the acceptance map. The working tree should match the approved UI commit.

```sh
cd ~/Desktop/Facultad/IngSis/Grupo11/printscript-ui
git diff --stat f340e64 -- cypress/
git diff --exit-code HEAD -- cypress/ cypress.config.ts
git ls-files --others -- cypress/
git check-ignore .env.cypress.local
npm ci
node ../snippet-infrastructure/deploy/verify-acceptance.mjs
npx --no-install tsc --noEmit --strict --skipLibCheck -p cypress/tsconfig.json
npm run build
node --experimental-strip-types --test tests/*.test.mjs
```

The last local build passed and 18 Node tests passed. The complete Gradle
reports contain 273 passing tests. See [the handoff](REMAINING-ACTIONS.md)
for report dates, coverage and the later CI checks. To repeat Gradle checks
use a trusted host with Docker and read-only package access.

```sh
cd ../auth-service
./gradlew check
cd ../printscript-service
./gradlew check
cd ../snippet-service
./gradlew check
cd ../snippet-infrastructure
deploy/check.sh
observability/test.sh
```

Keep existing .env files. Make GITHUB_ACTOR and GITHUB_TOKEN available for
BuildKit through your normal private environment. Confirm the snippet build
context points at ../snippet-service. The refresh interrupts active sessions.
Only refresh when the local team is ready. Never remove persistent volumes.

```sh
compose_local() {
  docker compose -p snippet-v14 --env-file .env --env-file ../printscript-ui/.env.local \
    -f docker-compose.yml -f compose.frontend.yml "$@"
}
compose_local config --quiet
compose_local ps
compose_local up -d --no-deps --build auth-service printscript-service snippet-service ui proxy
compose_local ps
compose_local exec -T proxy nginx -t
compose_local exec -T ui nginx -t
curl -fsS http://localhost:3000/api/actuator/health
curl -fsS http://localhost:8081/actuator/health
curl -fsS http://localhost:8082/actuator/health
curl -fsS http://localhost:8084/api/printscript/version
curl -sS -o /dev/null -w '%{http_code}\n' http://localhost:3000/api/snippets
```

Expect health UP, engineVersion 1.1.5 and a denied anonymous list request.
Verify both /login and /rules load through the gateway. The local UI uses
the public Vite settings unless overridden by mounted runtime settings.

## 2. Auth0 and disposable test data

- [ ] For the test SPA in Auth0 Applications → Settings, allow
  http://localhost:3100 and http://localhost:3000 in Allowed Callback URLs
  and Allowed Web Origins. Add http://localhost:3100/login and
  http://localhost:3000/login to Allowed Logout URLs. Preserve existing
  valid entries. Repeat for the individual DEV and PROD HTTPS origins.
  Confirm the database connection, API audience and custom claims action.
- [ ] On an isolated database sign in as Reader, create and remove a disposable
  program to register the account, then open Snippets and Rules
  and log out. Verify arrival at /login and that Back does not show prior
  private data. Sign in as Owner in the same tab. Repeat from Snippets.
- [ ] Create a uniquely named disposable snippet with `println(1);` and a
  test expecting 1. Create another from a .ps file. Exercise editor and file
  updates, search, sort, pagination, scope, language, lint status, detail
  and both downloads. Share only the first fixture with the dedicated Reader.
- [ ] Verify Reader can view and execute the saved test but cannot update,
  delete or change permissions. Confirm denial at the API using the team's
  authenticated client without copying tokens into logs. Revoke as Owner
  and verify loss of access on reload as Reader.
- [ ] Exercise a known valid two-prompt program, intermediate output and
  sequential input. Try cancellation, runtime failure and closing the drawer.
  Confirm terminal sockets close. Check ordered inputs, pass, mismatch,
  insufficient input, editing, deleting and one-at-a-time saved test runs.
- [ ] Verify analysis after source and rule changes. In an isolated lab
  only, check the outbox drains after a simulated Redis outage and a stale
  revision cannot overwrite current results. Compare the last completed
  engine result with lint status. Never disrupt a shared Redis instance.

## 3. Isolated Cypress suite

Use Docker Compose with support for !reset and !override, Node 22 and the
private credentials described in [ACCEPTANCE.md](ACCEPTANCE.md). Complete
the Auth0 settings in section 2. The test SPA must use the dedicated
database connection and have API consent already granted. The local
overlay removes host service ports and exposes only localhost:3100.
Each project name gets its own databases, Redis and Azurite volumes.
Keep snippet-v14 running separately. Stop if any check fails, if port
3100 is already occupied or if the displayed stack includes shared data.

```sh
cd ~/Desktop/Facultad/IngSis/Grupo11/snippet-infrastructure
acceptance_project="snippet-acceptance-$(date +%s)"
compose_acceptance() {
  docker compose -p "$acceptance_project" --env-file .env --env-file ../printscript-ui/.env.local \
    -f docker-compose.yml -f compose.frontend.yml -f compose.acceptance-local.yml "$@"
}
compose_acceptance config --quiet
compose_acceptance up -d --build
compose_acceptance ps
compose_acceptance port proxy 80
curl -fsS --retry 20 --retry-delay 3 --retry-all-errors http://localhost:3100/api/actuator/health
compose_acceptance exec -T printscript-service curl -fsS http://localhost:8084/api/printscript/version
```

Confirm the port is 127.0.0.1:3100, health is UP and the engine is 1.1.5.
Use the same terminal. The exported URLs override the existing local
credential file for this session only. The Node gate executes the full
suite and rejects missing, failed, skipped and pending scenarios.

```sh
cd ~/Desktop/Facultad/IngSis/Grupo11/printscript-ui
export ACCEPTANCE_ISOLATED=true FRONTEND_URL=http://localhost:3100 BACKEND_URL=/api
node ../snippet-infrastructure/deploy/verify-acceptance.mjs
npx --no-install cypress verify
node ../snippet-infrastructure/deploy/verify-acceptance.mjs --run
git diff --exit-code HEAD -- cypress/ cypress.config.ts
git ls-files --others -- cypress/
```

For individual diagnostics or the standard full Electron report, keep the
same variables and isolated project. The following are alternatives to
the full gate above.

```sh
npx --no-install cypress run --spec cypress/e2e/protectedRoutes.cy.ts --browser electron --config screenshotOnRunFailure=false
npx --no-install cypress run --spec cypress/e2e/home.cy.ts --browser electron --config screenshotOnRunFailure=false
npx --no-install cypress run --spec cypress/e2e/addSnippet.cy.ts --browser electron --config screenshotOnRunFailure=false
npx --no-install cypress run --spec cypress/e2e/snippetDetail.cy.ts --browser electron --config screenshotOnRunFailure=false
npx --no-install cypress run --browser electron --config screenshotOnRunFailure=false
```

Record passing, failing, pending and skipped counts by spec. Do not count a
runner startup failure as a test result. Delete only your own disposable
fixtures through the application. A failed test can leave data in the
isolated project. Stop that project without removing its volumes when done.

```sh
unset ACCEPTANCE_ISOLATED FRONTEND_URL BACKEND_URL
cd ../snippet-infrastructure
compose_acceptance stop
```

## 4. Authorized Linux manager setup

Use existing approved hosts only. Follow [DEPLOYMENT.md](DEPLOYMENT.md)
for repository and environment settings. Install Docker with Compose, curl,
Python 3 and Certbot. Set DOMAIN to the individual DNS hostname and
DEPLOY_ENV to dev or prod. Confirm the private manager address and that
this host is a dedicated single-node Swarm. Initialize only a new manager.

```sh
docker swarm init --advertise-addr "$PRIVATE_MANAGER_IP" >/dev/null
docker node update --label-add "snippet.environment=$DEPLOY_ENV" "$(docker info --format '{{.Swarm.NodeID}}')"
docker node ls
```

On a new installation use three independent random values from your approved
secret store. Pipe each value directly to Docker without printing it, adding
a newline or storing it in shell history. For revision 1 use these names.

| Secret suffix | Consumers |
| --- | --- |
| auth_password_1 | Auth database and AuthService |
| snippet_password_1 | Snippet database and SnippetService |
| service_key_1 | All three JVM applications |

Prefix each suffix with dev_ or prod_. The Docker command accepting a value
on standard input is `docker secret create "$SECRET_NAME" -`. Confirm backups,
registry credentials and package permissions. Do not recreate existing
secrets or change live role passwords during deployment.

After DNS points at the authorized host and before the first proxy starts,
obtain a certificate named exactly after DOMAIN. HTTP port 80 must be free.

```sh
sudo mkdir -p /var/www/acme
sudo certbot certonly --standalone --cert-name "$DOMAIN" -d "$DOMAIN"
```

## 5. Telemetry and release

- [ ] Follow [New Relic preparation](observability/README.md) on the correct
  labeled host. Verify the approved agent checksum and region. Export
  NR_ACCOUNT, NR_REGION and NR_REVISION. Use the hidden prompt for the
  ingest license. Never include it in repository variables or workflow logs.

```sh
observability/configure.sh
observability/test.sh
```

- [ ] With reviewed SHA and application digests, run Promote release for DEV
  only. Confirm the expected engine is 1.1.5. Keep PROD gated. After DEV is
  healthy run these checks from the manager.

```sh
docker stack services "snippet_$DEPLOY_ENV"
docker service ps "snippet_${DEPLOY_ENV}_proxy"
curl -sSI "http://$DOMAIN/"
curl -fsS "https://$DOMAIN/api/actuator/health"
curl -fsSI "https://$DOMAIN/rules"
sudo certbot reconfigure --cert-name "$DOMAIN" --authenticator webroot --webroot-path /var/www/acme
sudo install -D -m 0755 deploy/renew-hook.sh /etc/letsencrypt/renewal-hooks/deploy/snippet-reload
sudo certbot renew --cert-name "$DOMAIN" --dry-run --run-deploy-hooks
systemctl list-timers --all | grep certbot
```

- [ ] Confirm HTTP 308, a trusted certificate, SPA fallback, denied anonymous
  access and an authenticated WSS connection with a real execution. Verify
  only ports 80 and 443 are published. The one-shot Redis initializer should
  be Complete. Confirm the certificate renewer is scheduled on this host.
- [ ] Trigger a denied request, authorized snippet creation, update and
  execution. Inspect APM throughput, JVM metrics, distributed traces,
  gateway errors, Redis processing and engine events. In New Relic run
  `SELECT count(*) FROM Log WHERE environment = 'dev' FACET service, message SINCE 30 minutes ago`.
  Check sample records for absence of credentials, raw URIs, source, inputs
  and duplicate shipping. Record the time range and counts, never raw secrets.
- [ ] Require successful CI, acceptance, DEV checks, backups, rollback
  evidence and separate human approval before any production deployment.
  Confirm PROD telemetry appears under prod with no DEV state or credentials.
