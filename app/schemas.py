from datetime import date, datetime, timezone
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    EmailStr,
    Field,
    SecretStr,
    StringConstraints,
    field_validator,
)

AllowedStatus = Literal["applied", "interviewing", "offer", "rejected", "withdrawn"]

# Largest value a standard SQL INTEGER column can hold.
MAX_DB_INTEGER = 2_147_483_647

# An ID the database can hold. Larger numbers would crash the query.
RecordId = Annotated[int, Field(ge=1, le=MAX_DB_INTEGER)]

# Text that is trimmed first, so a value of only spaces counts as empty.
RequiredText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)
]


def to_utc(value: datetime) -> datetime:
    """Convert a time to UTC, the one time zone used for storage and responses."""
    try:
        return value.astimezone(timezone.utc)
    except OverflowError:
        # Only happens at the very edges of the calendar (years 1 and 9999).
        raise ValueError("is out of range when converted to UTC") from None


# AwareDatetime refuses a time without a zone, such as 2026-11-15T10:00:00.
UtcDatetime = Annotated[
    AwareDatetime,
    AfterValidator(to_utc),
    Field(description="Must include a time zone, e.g. +05:30 or Z. Returned in UTC."),
]


# Lowercase, so Alice@example.com and alice@example.com are the same account.
NormalizedEmail = Annotated[EmailStr, AfterValidator(str.lower)]


def reject_null(value):
    """Refuse an explicit null for a field the database requires.

    Leaving the field out of an update is still fine: Pydantic does not run
    this check on default values.
    """
    if value is None:
        raise ValueError("must not be null; leave the field out to keep its value")
    return value


class UserCreate(BaseModel):
    model_config = {"extra": "forbid"}

    email: NormalizedEmail
    # SecretStr is shown as ********** if it is ever printed or logged.
    password: SecretStr = Field(min_length=12, max_length=128)

    @field_validator("password")
    @classmethod
    def reject_broken_text(cls, value: SecretStr) -> SecretStr:
        """Refuse text that cannot be encoded, such as half an emoji."""
        try:
            value.get_secret_value().encode("utf-8")
        except UnicodeEncodeError:
            # "from None" keeps the password out of the chained error.
            raise ValueError("contains invalid characters") from None
        return value


class UserResponse(BaseModel):
    """What the API may show about a user. Never add a password or hash here."""

    id: int
    email: str
    created_at: datetime

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ApplicationBase(BaseModel):
    company_name: str = Field(..., min_length=1, max_length=120)
    job_title: str = Field(..., min_length=1, max_length=120)
    application_date: date
    status: AllowedStatus = "applied"
    interview_round: int = Field(0, ge=0, le=10)
    notes: str | None = Field(default=None, max_length=2000)
    result: str | None = Field(default="pending", max_length=100)


class ApplicationCreate(ApplicationBase):
    # Refuse unknown field names, so a typo is reported instead of ignored.
    model_config = {"extra": "forbid"}

    company_name: RequiredText
    job_title: RequiredText


class ApplicationUpdate(BaseModel):
    model_config = {"extra": "forbid"}

    company_name: RequiredText | None = None
    job_title: RequiredText | None = None
    application_date: date | None = None
    status: AllowedStatus | None = None
    interview_round: int | None = Field(default=None, ge=0, le=10)
    notes: str | None = Field(default=None, max_length=2000)
    result: str | None = Field(default=None, max_length=100)

    # notes and result are not listed because they may be cleared with null.
    _reject_null = field_validator(
        "company_name", "job_title", "application_date", "status", "interview_round"
    )(reject_null)


class ApplicationResponse(ApplicationBase):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ApplicationSummaryResponse(BaseModel):
    total_applications: int
    status_breakdown: dict[str, int]
    result_breakdown: dict[str, int]
    average_interview_round: float


class InterviewBase(BaseModel):
    application_id: RecordId
    interview_date: UtcDatetime
    interview_round: int = Field(..., ge=1, le=10)
    interview_type: Literal["technical", "hr", "managerial"]
    status: Literal["scheduled", "completed", "cancelled"] = "scheduled"
    notes: str | None = Field(default=None, max_length=2000)


class InterviewCreate(InterviewBase):
    model_config = {"extra": "forbid"}


class InterviewUpdate(BaseModel):
    model_config = {"extra": "forbid"}

    application_id: RecordId | None = None
    interview_date: UtcDatetime | None = None
    interview_round: int | None = Field(default=None, ge=1, le=10)
    interview_type: Literal["technical", "hr", "managerial"] | None = None
    status: Literal["scheduled", "completed", "cancelled"] | None = None
    notes: str | None = Field(default=None, max_length=2000)

    # notes is not listed because it may be cleared with null.
    _reject_null = field_validator(
        "application_id", "interview_date", "interview_round", "interview_type", "status"
    )(reject_null)


class InterviewResponse(InterviewBase):
    id: int
    created_at: datetime

    model_config = {"from_attributes": True}