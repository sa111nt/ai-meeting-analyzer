# AI Meeting & Call Analyzer - Async Audio Transcription & LLM Summarization Pipeline

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-7-DC382D?logo=redis&logoColor=white)
![RabbitMQ](https://img.shields.io/badge/RabbitMQ-3.13-FF6600?logo=rabbitmq&logoColor=white)
![Celery](https://img.shields.io/badge/Celery-5.4-37814A?logo=celery&logoColor=white)
![vLLM](https://img.shields.io/badge/vLLM-OpenAI--compatible-4B32C3)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)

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
| Infrastructure | Docker, Docker Compose |
| Linting | Ruff |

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
- Late acknowledgements and worker-loss handling prevent an in-progress task from being silently dropped.
- Redis is used as a fast status cache and does not contain the only copy of task state.
- Temporary audio files are removed after processing.
- Successfully processed objects are removed from MinIO/S3.

## Project Structure

```text
ai-meeting-analyzer/
├── alembic/                  # Database migrations
├── app/
│   ├── api/                  # FastAPI routes and dependencies
│   ├── core/                 # Database, Redis, S3, Celery configuration
│   ├── models/               # SQLAlchemy models
│   ├── repositories/         # Database access
│   ├── schemas/              # Pydantic schemas
│   ├── services/             # Application/business logic
│   ├── config.py
│   └── main.py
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
| `POST` | `/api/v1/tasks/upload` | Upload an audio file and create an asynchronous analysis task |
| `GET` | `/api/v1/tasks/{task_id}/status` | Get the current task status |
| `GET` | `/api/v1/tasks/{task_id}` | Get task status and analysis result |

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

## License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.
