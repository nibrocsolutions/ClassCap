"""Request and response shapes for the JSON API."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator


def _collapse(value: str) -> str:
    return " ".join(value.split())


class ClassIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    instructor: str = Field(min_length=1, max_length=120)
    schedule: str = Field(min_length=1, max_length=160)
    location: str = Field(min_length=1, max_length=120)
    description: str = Field(min_length=1, max_length=2000)
    capacity: int = Field(ge=1, le=500)

    @field_validator("name", "instructor", "schedule", "location")
    @classmethod
    def collapse_spaces(cls, value: str) -> str:
        cleaned = _collapse(value)
        if not cleaned:
            raise ValueError("This field is required.")
        return cleaned

    @field_validator("description")
    @classmethod
    def strip_description(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("This field is required.")
        return cleaned


class CapacityIn(BaseModel):
    capacity: int = Field(ge=1, le=500)


class SignupIn(BaseModel):
    student_name: str = Field(min_length=1, max_length=120)
    email: str = Field(min_length=1, max_length=200)

    @field_validator("student_name")
    @classmethod
    def collapse_name(cls, value: str) -> str:
        cleaned = _collapse(value)
        if not cleaned:
            raise ValueError("Student name is required.")
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        cleaned = _collapse(value).lower()
        if not cleaned:
            raise ValueError("Email or student ID is required.")
        return cleaned


class SignupOut(BaseModel):
    id: int
    student_name: str
    email: str
    created_at: str


FillStatus = Literal["open", "almost_full", "full"]


class ClassOut(BaseModel):
    id: int
    name: str
    instructor: str
    schedule: str
    location: str
    description: str
    capacity: int
    enrolled: int
    seats_remaining: int
    fill_ratio: float
    status: FillStatus
    signups: list[SignupOut] | None = None
