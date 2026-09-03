# AI Meeting & Call Analyzer - Async Audio Transcription & LLM Summarization Pipeline

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-7-DC382D?logo=redis&logoColor=white)
![RabbitMQ](https://img.shields.io/badge/RabbitMQ-3.13-FF6600?logo=rabbitmq&logoColor=white)
![Celery](https://img.shields.io/badge/Celery-5.4-37814A?logo=celery&logoColor=white)
![vLLM](https://img.shields.io/badge/vLLM-OpenAI--compatible-4B32C3)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![pytest](https://img.shields.io/badge/pytest-8.3-0A9EDC?logo=pytest&logoColor=white)
![CI](https://github.com/sa111nt/ai-meeting-analyzer/actions/workflows/ci.yml/badge.svg)

A FastAPI-based asynchronous pipeline for analyzing meeting and call recordings. Audio files are uploaded through the API, processed in a background worker with faster-whisper, analyzed by an LLM, and returned as a structured summary with action items.

The project is built around asynchronous task processing and communication between independent services: PostgreSQL, Redis, RabbitMQ, MinIO/S3, Celery, faster-whisper, and vLLM.

## Tech Stack

| Layer | Technology |
|---|---|
| Language / Runtime | Python 3.12 |
| API framework | FastAPI, Uvicorn |
| Database | PostgreSQL 16, SQLAlchemy 2.0 (async), Alembic |
| Cache | Redis 7 |
| Message broker / task queue | RabbitMQ 3.13, Celery 5.4 |
| Object storage | MinIO (S3-compatible), aioboto3 |
| Speech-to-text | faster-whisper, ffmpeg |
| LLM inference | vLLM, Meta-Llama-3-8B-Instruct |
| Testing | pytest, pytest-asyncio, httpx (ASGI transport), in-memory SQLite |
| CI | GitHub Actions (Ruff lint & format, Mypy, pytest) |
| Linting / Typing | Ruff, Mypy |
| Infrastructure | Docker, Docker Compose |

## Architecture

The system separates the API from the long-running audio processing pipeline. PostgreSQL stores task state and results, Redis provides fast status access, RabbitMQ transports background jobs, MinIO stores uploaded audio, and the Celery worker runs transcription and LLM inference.

```mermaid
flowchart LR
    Client["Client"]

    API["FastAPI API"]

    DB[("PostgreSQL<br/>Task state & results")]
    Redis[("Redis<br/>Status cache")]
    S3[("MinIO / S3<br/>Audio storage")]
    MQ["RabbitMQ<br/>Task queue"]

    Worker["Celery Worker<br/>Background processing"]
    Whisper["faster-whisper<br/>Speech-to-text"]
    LLM["vLLM<br/>LLM inference"]

    Client -->|"Upload audio"| API

    API -->|"Create task"| DB
    API -->|"Store audio"| S3
    API -->|"Cache status"| Redis
    API -->|"Enqueue task"| MQ

    MQ -->|"Deliver task"| Worker

    Worker -->|"Read / update task"| DB
    Worker -->|"Update status"| Redis
    Worker -->|"Download audio"| S3

    Worker -->|"Audio"| Whisper
    Whisper -->|"Transcript"| Worker

    Worker -->|"Transcript"| LLM
    LLM -->|"Summary + action items"| Worker

    Worker -->|"Delete processed audio"| S3

    Client -->|"Check status / get result"| API
    API -->|"Read status"| Redis
    API -->|"Fallback / result"| DB
```

## Processing Pipeline

```text
1. Upload audio
        ↓
2. Create task in PostgreSQL
        ↓
3. Store audio in MinIO / S3
        ↓
4. Enqueue Celery task through RabbitMQ
        ↓
5. Worker downloads and transcribes audio
        ↓
6. LLM generates summary and action items
        ↓
7. Result is stored in PostgreSQL and task status is updated
```

The API returns `202 Accepted` immediately. Transcription and LLM inference are handled asynchronously by the worker.

## Task States

| Status | Description |
|---|---|
| `PENDING` | Task created and waiting for processing |
| `PROCESSING` | Worker is processing the audio |
| `SUCCESS` | Analysis completed and result stored |
| `FAILED` | Processing failed after retries |

## Reliability & Engineering Decisions

- PostgreSQL is the source of truth for task state and analysis results.
- Celery retries failed background tasks up to 3 times with a 60-second delay.
- Late acknowledgements, worker idempotency checks, and rejection on worker loss prevent task drops and duplicate processing.
- Broker enqueue failures roll back database state, clean up uploaded S3 objects, and return `503`.
- Redis status cache uses differentiated TTLs (10m for intermediate states, 2h for terminal states) with graceful database fallback.
- Audio files are pruned from MinIO/S3 on both successful completion and permanent failure.
- IP-based rate limiting (5 req/min) and strict payload validation (50MB cap, audio whitelist) protect GPU/CPU resources.
- Containers run under an unprivileged non-root user (`appuser`), and LLM weights persist in dedicated Docker volumes.

## Project Structure

```text
ai-meeting-analyzer/
├── .github/
│   └── workflows/ci.yml      # GitHub Actions CI workflow
├── alembic/                  # Database migrations
├── app/
│   ├── api/                  # FastAPI routes and dependencies (RateLimiter)
│   ├── core/                 # Database, Redis, S3, Celery configuration
│   ├── models/               # SQLAlchemy models
│   ├── repositories/         # Database access
│   ├── schemas/              # Pydantic schemas
│   ├── services/             # Application/business logic
│   ├── config.py
│   └── main.py
├── tests/                    # Integration test suite
│   ├── conftest.py           # Fixtures (SQLite in-memory, real Redis, S3/Celery mocks)
│   └── test_tasks.py         # API integration tests
├── worker/
│   ├── ml_models/            # Whisper and LLM integrations
│   ├── tasks.py              # Background processing pipeline
│   └── main.py
├── docker-compose.yaml       # Application and infrastructure services
├── Dockerfile
└── Dockerfile.worker
```

## Getting Started

### Docker

```bash
git clone https://github.com/sa111nt/ai-meeting-analyzer.git
cd ai-meeting-analyzer
cp .env.example .env
docker compose up --build
```

The API will be available at:

- `http://localhost:8000`
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

The default Docker Compose setup includes PostgreSQL, Redis, RabbitMQ, MinIO, the FastAPI API, the Celery worker, and vLLM.

The bundled vLLM setup requires a compatible NVIDIA GPU and NVIDIA Container Toolkit.

## API

Full interactive documentation is available through FastAPI at `/docs`.

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/health` | Service and infrastructure health check |
| `POST` | `/api/v1/tasks/upload` | Upload audio for analysis (Rate limit: 5 req/min, Max size: 50MB) |
| `GET` | `/api/v1/tasks/{task_id}/status` | Fast polling for task status (Redis cache with DB fallback) |
| `GET` | `/api/v1/tasks/{task_id}` | Get task status and full analysis results |

## Analysis Result

A successful task returns a summary and structured action items:

```json
{
  "status": "SUCCESS",
  "result_summary": "Meeting summary...",
  "result_action_items": [
    {
      "task": "Prepare the updated onboarding document",
      "assigned_to": "Anna",
      "deadline": "Friday"
    }
  ]
}
```

## Testing

```bash
pytest -v
```

Integration tests run against an in-memory SQLite database (`sqlite+aiosqlite:///:memory:`) using `StaticPool` and `httpx`'s ASGI transport, requiring zero external database setup. Redis-backed tests run against real Redis with per-test cache isolation (`flushdb`). External storage (MinIO) and background message dispatch (Celery/RabbitMQ) are mocked at the service boundary.

The test suite covers:
- Audio format and extension validation (rejection of non-audio and unsupported extensions)
- File size boundary checks (> 50MB payload rejection with HTTP 413)
- Successful async task creation, database persistence, and Celery dispatch
- IP-based rate limiting (5 req/min quota and HTTP 429 response)
- Redis status cache hit (fast-path polling)
- Database fallback when cache is missed/evicted
- 404 error boundaries for non-existent tasks
- Full task status and LLM analysis result retrieval

## Continuous Integration

CI runs on every push and pull request to `main` via GitHub Actions (`.github/workflows/ci.yml`), executing the following checks in order:

1. Ruff lint check (`ruff check .`)
2. Ruff format check (`ruff format --check .`)
3. Mypy static type checking (`mypy .`)
4. Integration test suite (`pytest -v`)

A green pipeline guarantees that the codebase is linted, formatted, fully type-checked, and all integration tests for audio validation, rate limiting, and task lifecycle pass.

## License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.
