from fastapi import APIRouter, Depends, status
from app.core.config import settings
from app.core.security import validate_session_id
from app.models.schemas import (
    AIStatusResponse,
    NLQueryRequest,
    NLQueryResponse,
    QuerySuggestionsResponse,
)
from app.services.nlq_service import NLQService

router = APIRouter()


@router.post(
    "/datasets/{dataset_id}/query",
    response_model=NLQueryResponse,
    status_code=status.HTTP_200_OK,
    summary="Ask a natural language question about the dataset",
    description="Translates natural language questions into safe, read-only analytical operations via DuckDB and returns computed answers with verified statistics and charts.",
)
async def ask_natural_language_question(
    dataset_id: str,
    request: NLQueryRequest,
    session_id: str = Depends(validate_session_id),
) -> NLQueryResponse:
    return await NLQService.process_query(
        session_id=session_id,
        dataset_id=dataset_id,
        question=request.question,
        conversation_id=request.conversation_id,
    )


@router.get(
    "/datasets/{dataset_id}/query/suggestions",
    response_model=QuerySuggestionsResponse,
    status_code=status.HTTP_200_OK,
    summary="Get suggested analytical questions",
    description="Returns dynamically generated natural language questions grounded in the actual dataset's column types and metrics.",
)
async def get_query_suggestions(
    dataset_id: str,
    session_id: str = Depends(validate_session_id),
) -> QuerySuggestionsResponse:
    suggestions = NLQService.suggest_questions(
        session_id=session_id,
        dataset_id=dataset_id,
    )
    return QuerySuggestionsResponse(
        dataset_id=dataset_id,
        suggestions=suggestions,
    )


@router.get(
    "/query/status",
    response_model=AIStatusResponse,
    status_code=status.HTTP_200_OK,
    summary="Get AI provider engine status",
    description="Returns current configuration status of the AI provider and analytical engine without exposing secret credentials.",
)
async def get_ai_status() -> AIStatusResponse:
    is_external = bool(settings.AI_PROVIDER != "mock" and settings.AI_API_KEY)
    return AIStatusResponse(
        provider=settings.AI_PROVIDER,
        is_external=is_external,
        model_name=settings.AI_MODEL_NAME,
        is_active=True,
    )
