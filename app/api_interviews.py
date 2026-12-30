from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from .database import get_db
from . import crud, interview_crud
from .dependencies import CurrentUser
from .schemas import (
    MAX_DB_INTEGER,
    InterviewCreate,
    InterviewResponse,
    InterviewUpdate,
    RecordId,
)


router = APIRouter(
    prefix="/interviews",
    tags=["Interviews"],
    responses={401: {"description": "Missing, invalid or expired token"}},
)


def require_application(db: Session, application_id: int, owner_id: int) -> None:
    """Stop the request with a 404 unless the application exists and belongs to the user."""
    if crud.get_application_by_id(db, application_id, owner_id) is None:
        raise HTTPException(status_code=404, detail="Application not found")


@router.post(
    "/",
    response_model=InterviewResponse,
    status_code=status.HTTP_201_CREATED
)
def create_interview(
    current_user: CurrentUser,
    interview: InterviewCreate,
    db: Session = Depends(get_db)
):
    require_application(db, interview.application_id, current_user.id)
    return interview_crud.create_interview(db, interview)


@router.get("/", response_model=list[InterviewResponse])
def get_all_interviews(
    current_user: CurrentUser,
    page: int = Query(1, ge=1, le=MAX_DB_INTEGER, description="Page number, starting from 1"),
    page_size: int = Query(20, ge=1, le=100, description="Number of records per page"),
    db: Session = Depends(get_db)
):
    return interview_crud.get_all_interviews(
        db, current_user.id, page=page, page_size=page_size
    )


@router.get(
    "/application/{application_id}",
    response_model=list[InterviewResponse]
)
def get_interviews_by_application(
    current_user: CurrentUser,
    application_id: RecordId,
    db: Session = Depends(get_db)
):
    require_application(db, application_id, current_user.id)
    return interview_crud.get_interviews_by_application(
        db, application_id, current_user.id
    )


@router.get("/{interview_id}", response_model=InterviewResponse)
def get_interview(
    current_user: CurrentUser,
    interview_id: RecordId,
    db: Session = Depends(get_db)
):
    interview = interview_crud.get_interview(db, interview_id, current_user.id)

    if interview is None:
        raise HTTPException(status_code=404, detail="Interview not found")

    return interview


@router.put("/{interview_id}", response_model=InterviewResponse)
def update_interview(
    current_user: CurrentUser,
    interview_id: RecordId,
    interview: InterviewUpdate,
    db: Session = Depends(get_db)
):
    if interview_crud.get_interview(db, interview_id, current_user.id) is None:
        raise HTTPException(status_code=404, detail="Interview not found")

    # An interview may only be moved to another application of the same user.
    if interview.application_id is not None:
        require_application(db, interview.application_id, current_user.id)

    return interview_crud.update_interview(
        db, interview_id, interview, current_user.id
    )


@router.delete("/{interview_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_interview(
    current_user: CurrentUser,
    interview_id: RecordId,
    db: Session = Depends(get_db)
):
    deleted = interview_crud.delete_interview(db, interview_id, current_user.id)

    if deleted is None:
        raise HTTPException(status_code=404, detail="Interview not found")

    return None