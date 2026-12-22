"""
File: routes/auth.py
Operations:
  POST /auth/login    log in with mobile number and password
  POST /auth/logout   end the current session
Also shared by all other route files:
  current_user()      finds the logged-in user from the token
  require_role()      blocks users who do not have an allowed role
Calls: services/auth_service.py
"""
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])
bearer = HTTPBearer(auto_error=False)


class LoginRequest(BaseModel):
    phone: str = Field(pattern=r"^[0-9]{10}$")
    password: str = Field(min_length=1, max_length=128)


def get_token(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)) -> str:
    if not credentials:
        raise HTTPException(401, "Please log in.")
    return credentials.credentials


def current_user(token: str = Depends(get_token)) -> dict:
    try:
        return auth_service.user_from_token(token)
    except auth_service.AuthError as error:
        raise HTTPException(401, str(error))


def require_role(*roles: str):
    """Use in other routes: user = Depends(require_role("owner", "warden"))."""
    def check(user: dict = Depends(current_user)) -> dict:
        if user["role"] not in roles:
            raise HTTPException(403, "You are not allowed to do this.")
        return user
    return check


@router.post("/login")
def login(body: LoginRequest):
    try:
        return auth_service.login(body.phone, body.password)
    except auth_service.AuthError as error:
        raise HTTPException(401, str(error))


@router.post("/logout", status_code=204)
def logout(token: str = Depends(get_token)):
    auth_service.logout(token)