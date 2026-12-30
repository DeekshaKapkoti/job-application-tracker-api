from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from .. import schemas, user_crud
from ..database import get_db
from ..dependencies import get_current_user
from ..models import User
from ..security import create_access_token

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


@router.post(
    "/login",
    response_model=schemas.TokenResponse,
    summary="Log in",
    description="Send your email in the `username` field. Returns a token valid for 30 minutes.",
    responses={401: {"description": "Incorrect email or password"}},
)
def login(
    response: Response,
    form: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    user = user_crud.authenticate_user(db, form.username, form.password)
    if user is None:
        # The same message for both mistakes, so it does not reveal who has an account.
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Browsers and proxies must not keep a copy of the token.
    response.headers["Cache-Control"] = "no-store"
    return schemas.TokenResponse(access_token=create_access_token(user.id))


@router.get(
    "/me",
    response_model=schemas.UserResponse,
    summary="Get my account",
    description="Return the account that the token belongs to.",
    responses={401: {"description": "Missing, invalid or expired token"}},
)
def read_me(current_user: User = Depends(get_current_user)):
    return current_user
