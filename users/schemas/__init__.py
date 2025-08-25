from pydantic import BaseModel, EmailStr, constr, validator
from typing import Optional
from datetime import datetime

class RegisterSchema(BaseModel):
    email: EmailStr
    password: constr(min_length=8, max_length=128)
    password_confirm: str
    first_name: constr(max_length=50)
    last_name: constr(max_length=50)
    phone_number: Optional[str] = None
    terms_accepted: bool
    
    @validator('password_confirm')
    def passwords_match(cls, v, values):
        if 'password' in values and v != values['password']:
            raise ValueError('Passwords do not match')
        return v
    
    @validator('terms_accepted')
    def terms_must_be_accepted(cls, v):
        if not v:
            raise ValueError('You must accept terms and conditions')
        return v

class LoginSchema(BaseModel):
    email: EmailStr
    password: str
class TokenRefreshSchema(BaseModel):
    refresh_token: str

class AuthResponse(BaseModel):
    user: dict
    tokens: dict
    message: str

class ProfileResponse(BaseModel):
    id: int
    email: str
    first_name: str
    last_name: str
    phone_number: Optional[str]
    is_verified: bool
    created_at: datetime
    updated_at: datetime

class ProfileUpdateSchema(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    phone_number: Optional[str] = None