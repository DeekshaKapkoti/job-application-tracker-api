from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from .. import crud, schemas
from ..database import get_db
from ..dependencies import CurrentUser

router = APIRouter(
    prefix="/applications",
    tags=["Job Applications"],
    responses={401: {"description": "Missing, invalid or expired token"}},
)


@router.post(
    "",
    response_model=schemas.ApplicationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create application",
    description="Create a new job application record.",
)
def create_application(
    current_user: CurrentUser,
    payload: schemas.ApplicationCreate,
    db: Session = Depends(get_db),
):
    return crud.create_application(db, payload, current_user.id)


@router.get(
    "",
    response_model=list[schemas.ApplicationResponse],
    status_code=status.HTTP_200_OK,
    summary="List all applications",
    description="Return application records with optional pagination.",
)
def get_all_applications(
    current_user: CurrentUser,
    page: int = Query(1, ge=1, le=schemas.MAX_DB_INTEGER, description="Page number, starting from 1"),
    page_size: int = Query(20, ge=1, le=100, description="Number of records per page"),
    db: Session = Depends(get_db),
):
    return crud.get_all_applications(db, current_user.id, page=page, page_size=page_size)


@router.get(
    "/filter",
    response_model=list[schemas.ApplicationResponse],
    status_code=status.HTTP_200_OK,
    summary="Filter applications by status",
    description="Return applications that match a status value.",
)
def filter_applications_by_status(
    current_user: CurrentUser,
    status_value: schemas.AllowedStatus = Query(..., alias="status"),
    db: Session = Depends(get_db),
):
    return crud.filter_applications_by_status(db, status_value, current_user.id)


@router.get(
    "/search",
    response_model=list[schemas.ApplicationResponse],
    status_code=status.HTTP_200_OK,
    summary="Search applications",
    description="Search by company name or job title using a keyword.",
)
def search_applications(
    current_user: CurrentUser,
    keyword: str = Query(..., min_length=1, description="Search text for company or job title"),
    db: Session = Depends(get_db),
):
    cleaned = keyword.strip()
    if not cleaned:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Search keyword must not be empty.",
        )
    return crud.search_applications(db, cleaned, current_user.id)


@router.get(
    "/summary",
    response_model=schemas.ApplicationSummaryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get application summary",
    description="Return simple statistics for application progress.",
)
def get_application_summary(current_user: CurrentUser, db: Session = Depends(get_db)):
    return crud.get_application_summary(db, current_user.id)


@router.get(
    "/{application_id}",
    response_model=schemas.ApplicationResponse,
    status_code=status.HTTP_200_OK,
    summary="Get application by ID",
    description="Return one application record by its ID.",
)
def get_application_by_id(
    current_user: CurrentUser,
    application_id: schemas.RecordId,
    db: Session = Depends(get_db),
):
    application = crud.get_application_by_id(db, application_id, current_user.id)
    if application is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found")
    return application


@router.put(
    "/{application_id}",
    response_model=schemas.ApplicationResponse,
    status_code=status.HTTP_200_OK,
    summary="Update application",
    description="Update an existing application record.",
)
def update_application(
    current_user: CurrentUser,
    application_id: schemas.RecordId,
    payload: schemas.ApplicationUpdate,
    db: Session = Depends(get_db),
):
    application = crud.update_application(db, application_id, payload, current_user.id)
    if application is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found")
    return application


@router.delete(
    "/{application_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete application",
    description="Delete an application record by ID.",
)
def delete_application(
    current_user: CurrentUser,
    application_id: schemas.RecordId,
    db: Session = Depends(get_db),
):
    deleted = crud.delete_application(db, application_id, current_user.id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
