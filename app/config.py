from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", case_sensitive=False, extra="ignore"
    )

    # --- Application ---
    app_title: str = "AI Meeting & Call Analyzer"
    app_version: str = "1.0.0"
    debug: bool = False

    # --- Database ---
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/analyzer"

    # --- Redis ---
    redis_url: str = "redis://localhost:6379/0"

    # --- Celery / RabbitMQ ---
    celery_broker_url: str = "amqp://guest:guest@localhost:5672//"
    celery_result_backend: str = "redis://localhost:6379/1"

    # --- S3 / MinIO ---
    s3_endpoint_url: str = "http://localhost:9000"
    s3_access_key: str = "minioadmin"
    s3_secret_key: str = "minioadmin"
    s3_bucket_name: str = "audio-uploads"
    s3_region: str = "us-east-1"

    # --- ML ---
    whisper_model_size: str = "small"
    whisper_device: str = "auto"
    whisper_compute_type: str = "default"

    # --- LLM ---
    llm_api_url: str = "http://localhost:11434/api/generate"
    llm_model_name: str = "llama3"
    hf_token: str | None = None


# Singleton instance
settings = Settings()
