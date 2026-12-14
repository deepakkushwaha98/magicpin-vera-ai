from fastapi import APIRouter

from config import settings
from schemas.system import HealthResponse, MetadataResponse
from services.context_service import context_counts
from storage.store import store
from utils.helpers import utc_now

router = APIRouter()


@router.get("/v1/healthz", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        uptime_seconds=store.uptime_seconds(),
        contexts_loaded=context_counts(),
    )


@router.get("/v1/metadata", response_model=MetadataResponse)
def metadata() -> MetadataResponse:
    return MetadataResponse(
        team_name=settings.team_name,
        team_members=[settings.team_member],
        model=settings.model_name if settings.gemini_api_key else "rule-based fallback",
        approach=(
            "Versioned context retrieval, consent-aware trigger selection, "
            "Gemini and deterministic fallback"
        ),
        contact_email=settings.contact_email,
        version="1.0.0",
        submitted_at=settings.submitted_at or utc_now(),
    )


@router.post("/v1/teardown")
def teardown() -> dict[str, str]:
    store.clear()
    return {"status": "ok"}


@router.get("/")
def root() -> dict[str, str]:
    return {"message": "Vera AI Bot is running"}
