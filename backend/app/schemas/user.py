from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, StringConstraints

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]

# New passwords need at least 8 characters. The upper limit stops huge payloads.
NewPassword = Annotated[str, StringConstraints(min_length=8, max_length=128)]

# Login only checks it isn't empty, so existing accounts with short passwords still work.
Password = Annotated[str, StringConstraints(min_length=1, max_length=128)]


class UserCreate(BaseModel):
    name: Name
    email: EmailStr
    password: NewPassword

class RefreshRequest(BaseModel):
    refresh_token: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    
class UserLogin(BaseModel):
    email: EmailStr
    password: Password


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: EmailStr