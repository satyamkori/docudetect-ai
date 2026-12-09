from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.models import User
from app.db.session import get_db
from app.schemas.auth import UserOut
from app.schemas.settings import UserSettingsUpdate

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("", response_model=UserOut)
def get_settings(current_user: User = Depends(get_current_user)):
    return UserOut.model_validate(current_user)


@router.patch("", response_model=UserOut)
def update_settings(
    payload: UserSettingsUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.retention_hours is not None:
        current_user.retention_hours = payload.retention_hours
    if payload.preferred_theme is not None:
        current_user.preferred_theme = payload.preferred_theme
    if payload.auto_delete_raw_files is not None:
        current_user.auto_delete_raw_files = payload.auto_delete_raw_files
    db.commit()
    db.refresh(current_user)
    return UserOut.model_validate(current_user)
