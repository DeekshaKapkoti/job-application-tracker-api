from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from . import user_crud
from .database import get_db
from .models import User
from .security import read_access_token

# Reads the "Authorization: Bearer <token>" header and answers 401 if it is missing.
# It also adds the Authorize button to the /docs page.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login")


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Return the logged-in user, or stop the request with a 401."""
    user_id = read_access_token(token)
    # The account may have been deleted after the token was issued.
    user = user_crud.get_user_by_id(db, user_id) if user_id is not None else None
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


# Any endpoint with a parameter of this type requires login.
CurrentUser = Annotated[User, Depends(get_current_user)]
