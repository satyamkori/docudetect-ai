from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.models import InstitutionalPolicy, User
from app.db.session import get_db
from app.schemas.settings import (
    InstitutionalPolicyCreate,
    InstitutionalPolicyOut,
    RagQueryRequest,
    RagQueryResponse,
)
from app.services.rag_service import rag_service

router = APIRouter(prefix="/rag", tags=["rag"])


def _user_policies_dicts(db: Session, user_id: str) -> List[dict]:
    rows = (
        db.query(InstitutionalPolicy)
        .filter(InstitutionalPolicy.owner_id == user_id, InstitutionalPolicy.is_active.is_(True))
        .all()
    )
    return [
        {"id": r.id, "title": r.title, "organization": r.organization, "content": r.content}
        for r in rows
    ]


@router.get("/sources")
def list_rag_sources(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return {"sources": rag_service.list_sources(_user_policies_dicts(db, current_user.id))}


@router.post("/query", response_model=RagQueryResponse)
def query_rag(
    payload: RagQueryRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    res = rag_service.retrieve(
        payload.query,
        top_k=payload.top_k,
        policies=_user_policies_dicts(db, current_user.id),
    )
    return RagQueryResponse(
        query=payload.query,
        retrieval_backend=res["retrieval_backend"],
        chunks=res["chunks"],
    )


@router.get("/policies", response_model=List[InstitutionalPolicyOut])
def list_policies(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(InstitutionalPolicy)
        .filter(InstitutionalPolicy.owner_id == current_user.id)
        .order_by(InstitutionalPolicy.created_at.desc())
        .all()
    )
    return [InstitutionalPolicyOut.model_validate(r) for r in rows]


@router.post("/policies", response_model=InstitutionalPolicyOut, status_code=status.HTTP_201_CREATED)
def create_policy(
    payload: InstitutionalPolicyCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    policy = InstitutionalPolicy(
        owner_id=current_user.id,
        title=payload.title.strip(),
        organization=payload.organization.strip(),
        content=payload.content.strip(),
    )
    db.add(policy)
    db.commit()
    db.refresh(policy)
    return InstitutionalPolicyOut.model_validate(policy)


@router.delete("/policies/{policy_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_policy(
    policy_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = (
        db.query(InstitutionalPolicy)
        .filter(InstitutionalPolicy.id == policy_id, InstitutionalPolicy.owner_id == current_user.id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Policy not found.")
    db.delete(row)
    db.commit()
