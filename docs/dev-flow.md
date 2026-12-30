# Developer workflow

To install and start the project, follow the [README](../README.md#quickstart-with-docker).
This page covers everyday commands and settings.

## Docker commands

Pass `--env-file .env.docker` to every Compose command. Compose rejects the file
without it.

```bash
docker compose --env-file .env.docker config --quiet     # check the configuration
docker compose --env-file .env.docker up --build         # build and start
docker compose --env-file .env.docker ps                 # list containers and health
docker compose --env-file .env.docker logs -f backend    # follow one service
docker compose --env-file .env.docker down               # stop, keep the data
```

The services are `db`, `redis`, `frontend`, `backend`, `worker`, `beat`, and
`flower`.

The backend reloads when files in `backend/` change. After a worker change, restart
`worker`. The frontend code is copied into its image, so rebuild `frontend` after a
change, or run it with `npm run dev`.

## Ports

| Service | Address |
|---|---|
| Frontend | `http://localhost:5173` |
| Backend | `http://localhost:8000` |
| Interview WebSocket | `ws://localhost:8000/ws/interview` |
| Metrics WebSocket | `ws://localhost:8000/ws/metrics` |
| Flower | `http://localhost:5555` |

Compose keeps PostgreSQL and Redis on its internal network.

## Environment files

| File | Used by | Copy from |
|---|---|---|
| `.env.docker` | Compose and the backend containers | `.env.docker.example` |
| `frontend/.env.docker` | The frontend container | `frontend/.env.production` |
| `.env` | A backend run without Docker | The [README example](../README.md#backend) |
| `frontend/.env.local` | A frontend run without Docker | `frontend/.env.production` |

Git ignores all four.

## Database migrations

Migrations are in `backend/db/alembic/versions` and run when the backend starts. To
run them yourself with `DATABASE_URL` set:

```bash
alembic upgrade head
```

## Tests

See [Tests in the README](../README.md#tests) for the commands and current results.
