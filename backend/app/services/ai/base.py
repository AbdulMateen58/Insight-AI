from abc import ABC, abstractmethod
from typing import Any, Dict


class AIProvider(ABC):
    """Abstract interface for AI analytical interpreters and explainers."""

    @abstractmethod
    async def interpret_question(self, question: str, schema_info: Dict[str, Any]) -> Dict[str, Any]:
        """
        Interprets a natural language question into a structured analytical plan.
        Only metadata schema is supplied (no raw data rows).
        """
        pass

    @abstractmethod
    async def explain_results(
        self,
        question: str,
        plan: Dict[str, Any],
        results_summary: Dict[str, Any]
    ) -> str:
        """
        Generates a factual, grounded natural language explanation of the computed results.
        """
        pass
