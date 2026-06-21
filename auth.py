from pydantic import BaseModel, EmailStr


class RegisterTenantRequest(BaseModel):
    tenant_name: str
    admin_email: EmailStr
    admin_password: str
    admin_full_name: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    id: str
    email: str
    full_name: str
    role: str
    tenant_id: str

    class Config:
        from_attributes = True
