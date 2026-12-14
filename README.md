# snippet-infrastructure

Deployment and local-environment configuration for Snippet Searcher.

## Local full stack (Docker Compose)

Clone the service repositories next to this one:

```
IngSis2026/
├── auth-service/
├── SnippetService/
├── printscript-service/
└── snippet-infrastructure/   <- you are here
```

1. `cp .env.example .env` and fill in `SERVICE_API_KEY` (`openssl rand -hex 32`).
2. Export a GitHub token with `read:packages` (needed to download the PrintScript libraries
   while building `printscript-service`):
   ```bash
   gh auth refresh -s read:packages
   export GITHUB_ACTOR=<your-github-user>
   export GITHUB_TOKEN=$(gh auth token)
   ```
3. `docker compose up --build -d`

| Service | Host port | In-network address |
|---|---|---|
| auth-service | 8081 | `auth-service:8081` |
| snippet-service | 8082 | `snippet-service:8082` |
| asset-service | 8083 | `asset-service:8080` |
| printscript-service | 8084 | `printscript-service:8084` |
| auth-db (Postgres) | 5433 | `auth-db:5432` |
| snippet-db (Postgres) | 5434 | `snippet-db:5432` |
| redis | 6379 | `redis:6379` |

All ports bind to `127.0.0.1` only. `redis-init` creates the
`snippet-analysis-workers` consumer group on startup.

Health checks: `curl localhost:8081/actuator/health` (same for 8082, 8084).

`docker compose down` keeps data; `docker compose down -v` deletes the volumes.

## Pending

- Reverse proxy (nginx) + HTTPS
- University frontend container
- Images published to GHCR + Swarm stack for Azure DEV/PROD
- CI/CD
