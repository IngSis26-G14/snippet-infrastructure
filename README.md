# Snippet Searcher

Start with the [release handoff](REMAINING-ACTIONS.md) for verified results,
the release gates and deployment steps. The [host checklist](HOST-CHECKLIST.md)
also covers isolated local testing.

[Acceptance map and verification](ACCEPTANCE.md) · [Azure release runbook](DEPLOYMENT.md) · [New Relic](observability/README.md)

The manual release uses a reviewed [manifest](deploy/manifest.json). Hosted Actions
requires real acceptance before DEV and independent approval for PROD. Each
manager receives its release through Azure Managed Run Command with GitHub
OIDC and a separate VM-scoped identity. No GitHub runner is installed on a VM.

## Components

```mermaid
flowchart LR
  Browser -->|HTTP or HTTPS| Gateway[Nginx]
  Browser <-->|Universal Login| Identity[Auth0]
  Gateway -->|SPA| UI[UI Nginx]
  Gateway -->|API and WebSocket| S[SnippetService]
  S -->|JWT and permissions| A[AuthService]
  A --> AuthDB[(Auth PostgreSQL)]
  S --> DB[(Snippet PostgreSQL)]
  S -->|source and formatted files| B[AssetService]
  B --> Azurite
  S <-->|HTTP and WebSocket| P[PrintScriptService]
  S <-->|analysis events and recovery| Redis[(Redis Streams)]
  Gateway -.-> Vector
  S -.-> Vector
  A -.-> Vector
  P -.-> Vector
  Vector -.-> NR[New Relic]
```

The release workflow requires the dotted log path in both Swarms. Java agents send APM separately.
Local Compose uses the pinned university Asset image. The local Asset
repository is a scaffold without a storage implementation.

## Request flows

- The React SPA protects Snippets and Rules with Auth0. Direct visits to
  /login offer Universal Login. The SDK keeps tokens in memory. The API
  client supplies an audience-bound bearer token. Spring checks JWTs and
  SnippetService consults AuthService for permissions. The UI hides privileged
  actions until the detail response supplies a recognized permission.
- OWNER may share and revoke READ access or delete. READ allows viewing
  and running saved tests. OWNER and WRITE may update source and tests.
  Logout signals socket teardown, clears React Query and requests Auth0
  logout back to /login. Restored pages reload to check the session again.
- The editor and file picker submit source to SnippetService. It validates
  with PrintScript, stores the source, records ownership registration and
  requests the owner permission. Successful creation returns 201 and an ID.
  A 202 response indicates pending reconciliation. The UI displays a notice.
  GET /snippets/{id}/status is restricted to the registering owner.
- PUT /snippets/{id} applies edits after permission and source checks.
  The editor exposes the description and PrintScript language version.
  Changing the version validates the saved source before replacing its revision.
  Detail loads the saved lint status and failed rules from GET /snippets/{id}/lint.
  Loading a file into the detail editor leaves changes unsaved until Save.
  Search, scope, language, lint conformance and sorting are server-side.
  Original download uses the stored detail content. Formatted download
  retrieves the formatted variant and may request formatting if absent.
- The browser sends START or START_TEST on /ws/snippets/execution with
  the access token in the first message. The gateway checks access before
  connecting to PrintScript. OUTPUT and numbered INPUT_REQUIRED events
  drive the terminal. Only the pending request accepts INPUT. CANCEL or
  disconnect stops work. The UI runs one saved test at a time and shows
  streamed output and the final TEST_RESULT with expected and actual
  lines, errors and duration. Closing the drawer disposes the connection.
- Source, test and rule changes enqueue relevant analysis events in a
  transactional PostgreSQL outbox. The relay claims work and publishes
  to snippet-analysis-stream. Redis workers recover idle pending messages,
  use durable event claims to handle duplicates and check revisions before
  applying results. Failed claims can retry and exhausted work can enter
  snippet-analysis-dead-letter. Publication and consumption are separate
  from the initiating HTTP transaction. Monitor the outbox during outages.
- The engine worker discovers the deployed library release from
  /api/printscript/version. It selects active revisions without a completed
  ledger entry for that release and stores validation results separately
  from lint. A source revision check rejects stale completions. Detail
  exposes lastEngineValidation for the displayed saved revision. It can be
  absent or refer to an earlier completed release while a new one retries.
  No real parser semantic change was demonstrated. The regression test
  simulates different results for successive releases.

## Local operation

Keep auth-service, snippet-service, printscript-service and printscript-ui
beside this repository. Preserve the existing .env and UI .env.local.
For a new installation start from their examples and set
SNIPPET_BUILD_CONTEXT=../snippet-service. Use distinct database passwords,
a random SERVICE_API_KEY, and matching Auth0 issuer, audience, namespace,
origin and public SPA settings. Supply GITHUB_ACTOR and a read-only
GITHUB_TOKEN for the private PrintScript build through BuildKit. Keep
.env.cypress.local separate from Compose and Vite.

For a first installation use the checklist's compose_local function and
run `compose_local up -d --build`. For a running stack use the selective
refresh in the checklist.

Open http://localhost:3000. API calls use /api and the gateway removes
that prefix. Host ports 8081 through 8084 map to Auth, Snippet, Asset and
PrintScript. Local dependencies bind to loopback. The assigned library is
1.1.5. Source language versions 1.0 and 1.1 are separate from this release.

Use Java 21 and run ./gradlew check in each Spring repository. Integration
tests require Docker. Coverage reports are under build/reports/jacoco/test.
Run deploy/check.sh for offline stack and log-filter checks and
observability/test.sh with Docker for Vector. For frontend checks see the
[acceptance map](ACCEPTANCE.md). Never reset persistent volumes for testing.
