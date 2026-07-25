import json
import logging

import httpx

from app.config import settings

logger = logging.getLogger(__name__)


class LLMAnalyzer:
    def __init__(self):
        self.api_url = settings.llm_api_url
        self.model_name = settings.llm_model_name

    def analyze(self, transcript: str) -> dict:
        logger.info(f"Sending transcript to LLM ({self.model_name}) for analysis...")

        prompt = (
            "Analyze the following meeting transcript and provide a JSON response with two keys: "
            "'summary' (a brief overview of the meeting) and "
            "'action_items' (a list of tasks or next steps assigned). "
            f"Transcript: {transcript}"
        )

        payload = {
            "model": self.model_name,
            "messages": [
                {
                    "role": "system",
                    "content": "You are a helpful meeting assistant. Always output your response in raw JSON format with exactly two keys: 'summary' (string) and 'action_items' (list of objects with 'task', 'assigned_to', and 'deadline').",
                },
                {"role": "user", "content": prompt},
            ],
            "stream": False,
            "response_format": {"type": "json_object"},
        }

        # Handle OpenAI / vLLM API authorization if needed
        headers = {}
        if settings.hf_token:
            headers["Authorization"] = f"Bearer {settings.hf_token}"

        try:
            with httpx.Client(timeout=120.0) as client:
                response = client.post(self.api_url, json=payload, headers=headers)
                response.raise_for_status()

                data = response.json()

                if "choices" in data:
                    raw_result = data["choices"][0]["message"]["content"]
                elif "response" in data:
                    # Fallback for old Ollama /api/generate just in case
                    raw_result = data["response"]
                else:
                    raise ValueError(f"Unknown LLM API response format: {data}")

                result = json.loads(raw_result)
                return result

        except Exception as e:
            logger.error(f"LLM analysis failed: {e}")
            raise


analyzer = LLMAnalyzer()
