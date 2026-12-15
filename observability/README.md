# New Relic telemetry for the Swarm release

Use separate ingest license keys on the DEV and PROD managers. The base local
Compose project stays offline from New Relic. This overlay adds the official
Java agent to Auth, Snippet and PrintScript at runtime. The supplied Asset image
has no verified agent or secret-file contract, so its agent stays disabled.
Inspect calls to it from Snippet through APM.

## Prepare DEV

1. Select the New Relic account and region. Under **API keys** create an
   Ingest – License key. Record the numeric account ID separately. Do not put
   the key in the release manifest, shell command line, Git or Docker image.
2. Run `sudo bash observability/install-agent.sh` for
   [Java agent 9.5.0](https://github.com/newrelic/newrelic-java-agent/releases/tag/v9.5.0).
   The [New Relic download](https://download.newrelic.com/newrelic/java-agent/newrelic-agent/9.5.0/)
   or Maven Central fallback must match [agent.sha256](agent.sha256),
   sourced from the [pinned Paketo metadata](https://github.com/paketo-buildpacks/new-relic/blob/923c0a1987defcf6dc0c906000a5154611e04301/buildpack.toml).
   Run `bash observability/install-agent.sh --verify` on both hosts. The
   deploy script repeats verification before updating a monitored stack.
3. On the DEV manager, from the infrastructure repo, set
   `export DEPLOY_ENV=dev NR_REVISION=1 NR_REGION=us` (or `eu`) and export
   `NR_ACCOUNT` with the numeric account ID. Run `./observability/configure.sh`
   and enter the ingest key at the hidden prompt. This creates two Swarm
   secrets, an agent YAML file and a Vector JSON file. Increment NR_REVISION
   for rotation and retain the previous pair through the rollback window.
4. Run `./observability/test.sh` to exercise the filters offline with Docker.
   With the public release inputs exported, run
   `ENABLE_NEW_RELIC=true bash deploy/release.sh check` to render and
   validate both stack files. Each telemetry config gets its own content
   hash. A Logback edit updates all three JVM services, a Vector edit updates
   the forwarder and an Nginx telemetry edit updates the proxy. Keep the
   same agent binary and images for promotion, with independent secrets.
   Follow the [release procedure](../DEPLOYMENT.md#single-service-releases)
   for rollout and rollback.

## What to validate before promotion

The [agent configuration](https://docs.newrelic.com/docs/apm/agents/java-agent/configuration/java-agent-configuration-config-file/)
enables distributed traces, errors and JVM metrics. SQL capture, exception
messages and attributes are restricted. Check account-side overrides before
sending traffic. Agent log shipping is disabled to avoid double ingestion.
Logback reduces events to fixed labels and typed fields before emitting
internal UDP syslog. Nginx sends route categories and raw errors over a
private Unix socket. Vector reconstructs events from allowed fields before
using its [New Relic sink](https://vector.dev/docs/reference/configuration/sinks/new_relic/).
Unknown messages are discarded. Keep debug logging off. Datagram delivery
can lose events during restarts, and retries may duplicate an event.

Generate DEV traffic including an unauthenticated API request and a test
account snippet upload and edit. Verify the following in New Relic before
considering telemetry operational.

- Inspect the three APM services ending in `-dev`, JVM memory and request
  throughput. Follow a distributed trace across an actual service call.
- Check `SELECT count(*) FROM Log WHERE environment = 'dev' FACET service, message SINCE 30 minutes ago`.
  Look for the gateway denial, snippet creation and analysis categories.
  Check engine discovery on a fresh worker start and proxy error handling
  during a controlled DEV failure.
- Inspect sample events and exceptions for sensitive values, confirm no raw
  request URI, authorization data, source or input, and compare gateway event
  counts with the requests sent. Do not enable another log shipper.
- No live ingestion or deployment has been verified in this workspace.
