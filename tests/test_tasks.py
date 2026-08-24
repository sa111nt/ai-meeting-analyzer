import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.redis import get_redis_client
from app.models.task import Task
from app.schemas.task import TaskStatusEnum


@pytest.mark.asyncio
class TestTaskUpload:
    async def test_upload_rejects_non_audio(self, client: AsyncClient):
        resp = await client.post(
            "/api/v1/tasks/upload",
            files={"file": ("document.pdf", b"fake pdf content", "application/pdf")},
        )
        assert resp.status_code == 400
        assert "Invalid file format" in resp.json()["detail"]

    async def test_upload_rejects_invalid_extension(self, client: AsyncClient):
        resp = await client.post(
            "/api/v1/tasks/upload",
            files={"file": ("song.exe", b"fake audio content", "audio/mpeg")},
        )
        assert resp.status_code == 400
        assert "Invalid file format" in resp.json()["detail"]

    async def test_upload_rejects_oversized_file(self, client: AsyncClient):
        oversized = b"0" * (50 * 1024 * 1024 + 1024)
        resp = await client.post(
            "/api/v1/tasks/upload",
            files={"file": ("large_meeting.mp3", oversized, "audio/mpeg")},
        )
        assert resp.status_code == 413
        assert "exceeds maximum allowed limit" in resp.json()["detail"]

    async def test_upload_audio_success(
        self, client: AsyncClient, db_session: AsyncSession
    ):
        audio_content = b"ID3-fake-mp3-audio-bytes"
        resp = await client.post(
            "/api/v1/tasks/upload",
            files={"file": ("meeting_recording.mp3", audio_content, "audio/mpeg")},
        )
        assert resp.status_code == 202
        data = resp.json()
        assert "id" in data
        assert data["status"] == TaskStatusEnum.PENDING.value
        assert data["filename"].endswith("_meeting_recording.mp3")

        # Verify task is in DB
        task_id = uuid.UUID(data["id"])
        db_task = await db_session.get(Task, task_id)
        assert db_task is not None
        assert db_task.status == TaskStatusEnum.PENDING.value

    async def test_upload_audio_rate_limiter(self, client: AsyncClient):
        audio_content = b"fake-audio"
        for _ in range(5):
            resp = await client.post(
                "/api/v1/tasks/upload",
                files={"file": ("audio.mp3", audio_content, "audio/mpeg")},
            )
            assert resp.status_code == 202

        # 6th request should hit rate limiter (429)
        blocked_resp = await client.post(
            "/api/v1/tasks/upload",
            files={"file": ("audio.mp3", audio_content, "audio/mpeg")},
        )
        assert blocked_resp.status_code == 429
        assert "Rate limit exceeded" in blocked_resp.json()["detail"]
        assert "Retry-After" in blocked_resp.headers


@pytest.mark.asyncio
class TestTaskStatus:
    async def test_poll_status_from_redis_cache(self, client: AsyncClient):
        task_id = uuid.uuid4()
        redis = get_redis_client()
        await redis.setex(f"task:{task_id}:status", 600, "PROCESSING")

        resp = await client.get(f"/api/v1/tasks/{task_id}/status")
        assert resp.status_code == 200
        data = resp.json()
        assert data["id"] == str(task_id)
        assert data["status"] == "PROCESSING"

    async def test_poll_status_fallback_to_db(
        self, client: AsyncClient, db_session: AsyncSession
    ):
        task = Task(
            id=uuid.uuid4(),
            filename="test_file.mp3",
            status=TaskStatusEnum.SUCCESS.value,
        )
        db_session.add(task)
        await db_session.commit()

        # Redis is empty, should hit DB
        resp = await client.get(f"/api/v1/tasks/{task.id}/status")
        assert resp.status_code == 200
        data = resp.json()
        assert data["id"] == str(task.id)
        assert data["status"] == TaskStatusEnum.SUCCESS.value

    async def test_get_task_not_found(self, client: AsyncClient):
        random_id = uuid.uuid4()
        resp = await client.get(f"/api/v1/tasks/{random_id}")
        assert resp.status_code == 404
        assert resp.json()["detail"] == "Task not found"

    async def test_get_task_details_success(
        self, client: AsyncClient, db_session: AsyncSession
    ):
        task = Task(
            id=uuid.uuid4(),
            filename="team_sync.mp3",
            status=TaskStatusEnum.SUCCESS.value,
            result_summary="Project deadline agreed on Friday.",
            result_action_items=["Deploy to staging", "Run integration tests"],
        )
        db_session.add(task)
        await db_session.commit()

        resp = await client.get(f"/api/v1/tasks/{task.id}")
        assert resp.status_code == 200
        data = resp.json()
        assert data["id"] == str(task.id)
        assert data["status"] == TaskStatusEnum.SUCCESS.value
        assert data["result_summary"] == "Project deadline agreed on Friday."
        assert len(data["result_action_items"]) == 2
