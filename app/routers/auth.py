from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from .. import schemas, user_crud
from ..database import get_db

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=schemas.UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register",
    description="Create a user account. The password is never returned.",
    responses={409: {"description": "Email is already registered"}},
)
def register(payload: schemas.UserCreate, db: Session = Depends(get_db)):
    user = user_crud.create_user(db, payload)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email is already registered",
        )
    return user
