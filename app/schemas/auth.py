import re
from typing import Annotated

from pydantic import BaseModel, EmailStr, Field, ValidatorFunctionWrapHandler, WrapValidator, field_validator, model_validator
from pydantic_core import PydanticCustomError

PHONE_PATTERN = re.compile(r"^\+7\d{10}$")


def validate_account_email(value: object, validate: ValidatorFunctionWrapHandler) -> str:
    message = "Укажите один действительный e-mail в формате имя@домен."
    try:
        if not isinstance(value, str):
            raise ValueError
        email = value.strip(" ")
        if email.count("@") != 1 or any(
            character.isspace() or character in "<>" or ord(character) < 32 or ord(character) == 127
            for character in email
        ):
            raise ValueError
        normalized = validate(email)
        if len(normalized) > 254:
            raise ValueError
        return normalized
    except ValueError as exc:
        raise PydanticCustomError("account_email", message) from exc


AccountEmail = Annotated[EmailStr, WrapValidator(validate_account_email)]


class _PasswordValidatorsMixin(BaseModel):

    @field_validator("password", check_fields=False)
    @classmethod
    def validate_password(cls, v: str | None) -> str | None:
        if v is None:
            return v
        if len(v) < 8 or not any(c.isalpha() for c in v) or not any(c.isdigit() for c in v):
            raise ValueError("Пароль должен минимум содержать: 8 символов, одну букву и одну цифру.")
        return v

    @field_validator("phone", check_fields=False)
    @classmethod
    def validate_phone(cls, v: str | None) -> str | None:
        if v is None:
            return v
        if not PHONE_PATTERN.match(v):
            raise ValueError("Укажите номер в формате +7ХХХХХХХХХХ")
        return v

class _PasswordsMatchMixin(BaseModel):
    @model_validator(mode="after")
    def passwords_match(self):
        pwd = getattr(self, "password", None)
        if pwd is not None:
            if pwd != getattr(self, "password_confirm", None):
                raise ValueError("Пароли не совпадают")
        return self

class UserRegister(_PasswordValidatorsMixin, _PasswordsMatchMixin):
    full_name: str = Field(..., min_length=1, max_length=120)
    email: AccountEmail
    phone: str
    password: str
    password_confirm: str

class OrganizationRegister(_PasswordValidatorsMixin, _PasswordsMatchMixin):
    name: str = Field(..., min_length=1, max_length=200)
    email: AccountEmail
    phone: str
    description: str = Field(default="", max_length=2000)
    website: str | None = Field(default=None, max_length=500)
    password: str
    password_confirm: str

class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str="bearer"

class RefreshRequest(BaseModel):
    refresh_token: str


class UserRead(BaseModel):
    id: int
    full_name: str
    email: EmailStr
    phone: str
    
    model_config = {"from_attributes": True}

class OrganizationRead (BaseModel):
    id: int
    name: str
    email: EmailStr
    phone: str
    description: str
    website: str | None = None

    model_config = {"from_attributes": True}

class _AccountUpdate(_PasswordValidatorsMixin, _PasswordsMatchMixin):
    email: AccountEmail | None = None
    phone: str | None = None
    password: str | None = None
    password_confirm: str | None = None
    current_password: str | None = Field(default=None, max_length=4096)

    @field_validator("name", "full_name", mode="before", check_fields=False)
    @classmethod
    def strip_account_name(cls, value):
        return value.strip() if isinstance(value, str) else value

    @field_validator("password")
    @classmethod
    def check_password_byte_length(cls, value: str | None) -> str | None:
        if value is not None and len(value.encode("utf-8")) > 72:
            raise ValueError("Новый пароль должен занимать не больше 72 байт.")
        return value


class UserUpdate(_AccountUpdate):
    full_name: str | None = Field(default=None, min_length=1, max_length=120)


class OrganizationUpdate(_AccountUpdate):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    website: str | None = Field(default=None, max_length=500)

class AccountDeleteRequest(BaseModel):
    password: str
