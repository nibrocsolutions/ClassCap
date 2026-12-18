"""Class catalog, signups, and the seat-cap rules.

Every change runs in one database transaction. SQLite takes a reserved lock
when that transaction starts (see database.py), so a class cannot be booked
past its cap even when two signups arrive together.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Class, Signup

# 80% full (and not yet closed) is "almost full" on the catalog.
ALMOST_FULL_AT = 0.8


class AppError(Exception):
    def __init__(self, status_code: int, message: str) -> None:
        self.status_code = status_code
        self.message = message
        super().__init__(message)


def fill_status(enrolled: int, capacity: int) -> str:
    if capacity <= 0 or enrolled >= capacity:
        return "full"
    if enrolled / capacity >= ALMOST_FULL_AT:
        return "almost_full"
    return "open"


def _iso(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat(timespec="seconds")


def _payload(course: Class, enrolled: int, signups: list[Signup] | None = None) -> dict:
    remaining = max(course.capacity - enrolled, 0)
    ratio = 0.0 if course.capacity <= 0 else min(enrolled / course.capacity, 1.0)
    body = {
        "id": course.id,
        "name": course.name,
        "instructor": course.instructor,
        "schedule": course.schedule,
        "location": course.location,
        "description": course.description,
        "capacity": course.capacity,
        "enrolled": enrolled,
        "seats_remaining": remaining,
        "fill_ratio": round(ratio, 3),
        "status": fill_status(enrolled, course.capacity),
    }
    if signups is not None:
        body["signups"] = [
            {
                "id": signup.id,
                "student_name": signup.student_name,
                "email": signup.email,
                "created_at": _iso(signup.created_at),
            }
            for signup in signups
        ]
    return body


def _enrolled_map(session: Session) -> dict[int, int]:
    rows = session.execute(select(Signup.class_id, func.count()).group_by(Signup.class_id)).all()
    return {class_id: count for class_id, count in rows}


def list_classes(engine: Engine) -> list[dict]:
    with Session(engine) as session:
        courses = session.scalars(select(Class).order_by(Class.id)).all()
        counts = _enrolled_map(session)
        payload = [_payload(course, counts.get(course.id, 0)) for course in courses]
        session.commit()
        return payload


def get_class(engine: Engine, class_id: int) -> dict:
    with Session(engine) as session:
        course = session.get(Class, class_id)
        if course is None:
            raise AppError(404, "No class with that id.")
        signups = session.scalars(
            select(Signup).where(Signup.class_id == class_id).order_by(Signup.created_at, Signup.id)
        ).all()
        payload = _payload(course, len(signups), signups)
        session.commit()
        return payload


def create_class(engine: Engine, data: dict) -> dict:
    with Session(engine) as session:
        with session.begin():
            course = Class(
                name=data["name"],
                instructor=data["instructor"],
                schedule=data["schedule"],
                location=data["location"],
                description=data["description"],
                capacity=data["capacity"],
            )
            session.add(course)
            session.flush()
            return _payload(course, 0, [])


def update_capacity(engine: Engine, class_id: int, capacity: int) -> dict:
    with Session(engine) as session:
        with session.begin():
            course = session.get(Class, class_id)
            if course is None:
                raise AppError(404, "No class with that id.")
            enrolled = session.scalar(
                select(func.count()).select_from(Signup).where(Signup.class_id == class_id)
            ) or 0
            if capacity < enrolled:
                noun = "student" if enrolled == 1 else "students"
                raise AppError(
                    400,
                    f"Capacity can't be set to {capacity} because {enrolled} {noun} "
                    f"are already enrolled. Drop a signup first, or choose {enrolled} or more.",
                )
            course.capacity = capacity
            signups = session.scalars(
                select(Signup).where(Signup.class_id == class_id).order_by(Signup.created_at, Signup.id)
            ).all()
            return _payload(course, enrolled, signups)


def add_signup(engine: Engine, class_id: int, student_name: str, email: str) -> dict:
    with Session(engine) as session:
        try:
            with session.begin():
                course = session.get(Class, class_id)
                if course is None:
                    raise AppError(404, "No class with that id.")
                existing = session.scalar(
                    select(Signup).where(Signup.class_id == class_id, Signup.email == email)
                )
                if existing is not None:
                    raise AppError(409, f"{email} is already signed up for {course.name}.")
                enrolled = session.scalar(
                    select(func.count()).select_from(Signup).where(Signup.class_id == class_id)
                ) or 0
                if enrolled >= course.capacity:
                    raise AppError(
                        409,
                        f"{course.name} is full ({course.capacity} of {course.capacity} seats). "
                        "Drop a signup to free a seat.",
                    )
                signup = Signup(class_id=class_id, student_name=student_name, email=email)
                session.add(signup)
                session.flush()
                signups = session.scalars(
                    select(Signup).where(Signup.class_id == class_id).order_by(Signup.created_at, Signup.id)
                ).all()
                return _payload(course, len(signups), signups)
        except IntegrityError:
            raise AppError(409, f"{email} is already signed up for this class.") from None


def drop_signup(engine: Engine, signup_id: int) -> dict:
    with Session(engine) as session:
        with session.begin():
            signup = session.get(Signup, signup_id)
            if signup is None:
                raise AppError(404, "That signup is no longer on the roster.")
            class_id = signup.class_id
            session.delete(signup)
            session.flush()
            course = session.get(Class, class_id)
            if course is None:
                raise AppError(404, "No class with that id.")
            signups = session.scalars(
                select(Signup).where(Signup.class_id == class_id).order_by(Signup.created_at, Signup.id)
            ).all()
            return _payload(course, len(signups), signups)
