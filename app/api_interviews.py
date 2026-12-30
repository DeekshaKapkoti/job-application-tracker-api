from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from .database import get_db
from . import interview_crud
from .models import Application
from .schemas import (
    MAX_DB_INTEGER,
    InterviewCreate,
    InterviewResponse,
    InterviewUpdate,
    RecordId,
)


router = APIRouter(
    prefix="/interviews",
    tags=["Interviews"]
)


def require_application(db: Session, application_id: int) -> None:
    """Stop the request with a 404 if the application does not exist."""
    # TODO: interviews are not protected by login yet, so this ignores the owner.
    if db.get(Application, application_id) is None:
        raise HTTPException(status_code=404, detail="Application not found")


@router.post(
    "/",
    response_model=InterviewResponse,
    status_code=status.HTTP_201_CREATED
)
def create_interview(
    interview: InterviewCreate,
    db: Session = Depends(get_db)
):
    require_application(db, interview.application_id)
    return interview_crud.create_interview(db, interview)


@router.get("/", response_model=list[InterviewResponse])
def get_all_interviews(
    page: int = Query(1, ge=1, le=MAX_DB_INTEGER, description="Page number, starting from 1"),
    page_size: int = Query(20, ge=1, le=100, description="Number of records per page"),
    db: Session = Depends(get_db)
):
    return interview_crud.get_all_interviews(db, page=page, page_size=page_size)


@router.get(
    "/application/{application_id}",
    response_model=list[InterviewResponse]
)
def get_interviews_by_application(
    application_id: RecordId,
    db: Session = Depends(get_db)
):
    require_application(db, application_id)
    return interview_crud.get_interviews_by_application(db, application_id)


@router.get("/{interview_id}", response_model=InterviewResponse)
def get_interview(
    interview_id: RecordId,
    db: Session = Depends(get_db)
):
    interview = interview_crud.get_interview(db, interview_id)

    if interview is None:
        raise HTTPException(status_code=404, detail="Interview not found")

    return interview


@router.put("/{interview_id}", response_model=InterviewResponse)
def update_interview(
    interview_id: RecordId,
    interview: InterviewUpdate,
    db: Session = Depends(get_db)
):
    if interview_crud.get_interview(db, interview_id) is None:
        raise HTTPException(status_code=404, detail="Interview not found")

    # Only check the application when the request moves the interview to one.
    if interview.application_id is not None:
        require_application(db, interview.application_id)

    return interview_crud.update_interview(db, interview_id, interview)


@router.delete("/{interview_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_interview(
    interview_id: RecordId,
    db: Session = Depends(get_db)
):
    deleted = interview_crud.delete_interview(db, interview_id)

    if deleted is None:
        raise HTTPException(status_code=404, detail="Interview not found")

    return None