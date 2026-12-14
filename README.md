# snippet-infrastructure

Deployment and local-environment configuration for Snippet Searcher.

## Local full stack (Docker Compose)

Clone the service repositories next to this one:

```
IngSis2026/
├── auth-service/
├── SnippetService/
├── printscript-service/
├── printscript-ui/
└── snippet-infrastructure/   <- you are here
```

1. `cp .env.example .env` and fill in `SERVICE_API_KEY` (`openssl rand -hex 32`) and
   `AUTH0_CLIENT_ID` (Auth0 → Applications → PrintScript Frontend).
2. Export a GitHub token with `read:packages` (needed to download the PrintScript libraries
   while building `printscript-service`):
   ```bash
   gh auth refresh -s read:packages
   export GITHUB_ACTOR=<your-github-user>
   export GITHUB_TOKEN=$(gh auth token)
   ```
3. `docker compose up --build -d`
4. Open **http://localhost:3000**. Stop `npm run dev` of printscript-ui first: both use port 3000,
   the only origin allowed in Auth0.

### Reverse proxy (nginx)

`proxy` (nginx 1.27, `nginx/default.conf`) is the single entry point:

| Path | Goes to |
|---|---|
| `/api/*` | `snippet-service:8082`, without the `/api` prefix (`/api/snippets` → `/snippets`) |
| `/*` | `ui` (static build of printscript-ui served by its own nginx) |

UI and API share one origin, so the browser sends no CORS preflights. auth, printscript and
asset services are not routed: only snippet-service talks to them. nginx resolves service names
per request through Docker's DNS, so it starts before the services and survives restarts.

| Service | Host port | In-network address |
|---|---|---|
| proxy (nginx) | **3000** | — |
| ui | — | `ui:80` |
| auth-service | 8081 | `auth-service:8081` |
| snippet-service | 8082 | `snippet-service:8082` |
| asset-service | 8083 | `asset-service:8080` |
| printscript-service | 8084 | `printscript-service:8084` |
| auth-db (Postgres) | 5433 | `auth-db:5432` |
| snippet-db (Postgres) | 5434 | `snippet-db:5432` |
| redis | 6379 | `redis:6379` |

All ports bind to `127.0.0.1` only. Service ports other than 3000 stay published for Postman
and debugging. `redis-init` creates the
`snippet-analysis-workers` consumer group on startup.

Health checks: `curl localhost:8081/actuator/health` (same for 8082, 8084).

`docker compose down` keeps data; `docker compose down -v` deletes the volumes.

## Pending

- HTTPS (443 + Let's Encrypt/certbot) and DuckDNS domains
- Images published to GHCR + Swarm stack for Azure DEV/PROD
- CI/CD
