from fastapi import APIRouter

from app.core.config import settings
from app.services.image_detector_service import image_detector_service
from app.services.ocr_service import ocr_service
from app.services.text_detector_service import text_detector_service

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check() -> dict:
    return {"status": "ok", "app": settings.APP_NAME, "environment": settings.ENVIRONMENT}


@router.get("/models/status")
def models_status() -> dict:
    llm_configured = (
        (settings.LLM_PROVIDER == "gemini" and bool(settings.GEMINI_API_KEY))
        or (settings.LLM_PROVIDER == "openai" and bool(settings.OPENAI_API_KEY))
        or settings.LLM_PROVIDER == "ollama"
    )
    return {
        "text_detector": text_detector_service.get_status(),
        "image_detector": image_detector_service.get_status(),
        "ocr": ocr_service.get_status(),
        "rag_llm": {
            "provider": settings.LLM_PROVIDER,
            "configured": llm_configured,
            "fallback_mode": "grounded_deterministic_template",
        },
    }
