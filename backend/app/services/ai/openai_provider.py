import json
import logging
from typing import Any, Dict
import httpx
from app.core.config import settings
from app.services.ai.base import AIProvider
from app.services.ai.mock_provider import MockProvider
from app.services.ai.prompt_builder import PromptBuilder

logger = logging.getLogger(__name__)


class OpenAIProvider(AIProvider):
    """
    OpenAI AI provider implementation using chat completions.
    Sends privacy-preserving schema descriptions only (zero raw data rows).
    Includes automatic deterministic fallback to MockProvider on any network/API failure.
    """

    def __init__(self, api_key: str, model_name: str = "gpt-4o-mini", temperature: float = 0.2):
        self.api_key = api_key
        self.model_name = model_name
        self.temperature = temperature
        self.fallback = MockProvider()

    async def interpret_question(self, question: str, schema_info: Dict[str, Any]) -> Dict[str, Any]:
        if not self.api_key:
            logger.info("No OpenAI API key configured; using deterministic MockProvider.")
            return await self.fallback.interpret_question(question, schema_info)

        prompts = PromptBuilder.build_interpretation_prompt(question, schema_info)

        payload = {
            "model": self.model_name,
            "messages": [
                {"role": "system", "content": prompts["system"]},
                {"role": "user", "content": prompts["user"]},
            ],
            "response_format": {"type": "json_object"},
            "temperature": self.temperature,
            "max_tokens": 500,
        }

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                res = await client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type": "application/json",
                    },
                    json=payload,
                )

            if res.status_code == 200:
                data = res.json()
                content = data["choices"][0]["message"]["content"]
                parsed = json.loads(content)
                # Schema safety validation
                if "intent" in parsed:
                    return parsed
                logger.warning("OpenAI response missing 'intent' field; falling back to mock provider.")
            else:
                logger.warning(f"OpenAI API returned HTTP {res.status_code}: {res.text[:100]}; falling back.")
        except Exception as e:
            logger.warning(f"OpenAI call failed ({type(e).__name__}: {e}); using deterministic fallback.")

        # Safe fallback
        return await self.fallback.interpret_question(question, schema_info)

    async def explain_results(
        self,
        question: str,
        plan: Dict[str, Any],
        results_summary: Dict[str, Any]
    ) -> str:
        if not self.api_key:
            return await self.fallback.explain_results(question, plan, results_summary)

        prompts = PromptBuilder.build_explanation_prompt(question, plan, results_summary)

        payload = {
            "model": self.model_name,
            "messages": [
                {"role": "system", "content": prompts["system"]},
                {"role": "user", "content": prompts["user"]},
            ],
            "temperature": self.temperature,
            "max_tokens": 300,
        }

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                res = await client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type": "application/json",
                    },
                    json=payload,
                )

            if res.status_code == 200:
                data = res.json()
                explanation = data["choices"][0]["message"]["content"].strip()
                if explanation:
                    return explanation
        except Exception as e:
            logger.warning(f"OpenAI explanation call failed ({type(e).__name__}: {e}); using fallback.")

        return await self.fallback.explain_results(question, plan, results_summary)
