"""Catalog, signup cap, drops, and the health check."""

from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.service import ALMOST_FULL_AT, AppError, add_signup, create_class, fill_status, get_class

EXPECTED = {
    "Algebra I": ("open", 7, 18),
    "Biology Lab": ("almost_full", 10, 12),
    "Studio Art": ("full", 10, 10),
    "American Literature": ("open", 4, 16),
    "Woodshop": ("almost_full", 7, 8),
    "Choir": ("open", 9, 24),
    "Intro to Python": ("full", 14, 14),
}


@pytest.fixture
def client(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'classcap.sqlite3'}")
    with TestClient(app) as test_client:
        yield test_client


def _by_name(client: TestClient) -> dict:
    classes = client.get("/api/classes").json()
    return {course["name"]: course for course in classes}


def test_fill_status_boundaries():
    assert fill_status(0, 10) == "open"
    assert fill_status(7, 10) == "open"
    assert fill_status(8, 10) == "almost_full"
    assert abs(ALMOST_FULL_AT - 0.8) < 1e-9
    assert fill_status(10, 10) == "full"
    assert fill_status(11, 10) == "full"


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_home_page(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "ClassCap" in response.text
    assert "/static/app.js" in response.text
    css = client.get("/static/styles.css")
    assert css.status_code == 200
    assert "--green" in css.text
    script = client.get("/static/app.js")
    assert script.status_code == 200
    assert "Sign up" in script.text


def test_seed_covers_open_almost_full_and_full(client):
    classes = client.get("/api/classes")
    assert classes.status_code == 200
    body = classes.json()
    assert len(body) == len(EXPECTED)
    statuses = set()
    for course in body:
        status, enrolled, capacity = EXPECTED[course["name"]]
        statuses.add(status)
        assert course["status"] == status
        assert course["enrolled"] == enrolled
        assert course["capacity"] == capacity
        assert course["seats_remaining"] == capacity - enrolled
        assert "signups" not in course
        assert course["instructor"]
        assert course["schedule"]
        assert course["location"]
        assert course["description"]
    assert statuses == {"open", "almost_full", "full"}

    art = client.get(f"/api/classes/{_by_name(client)['Studio Art']['id']}")
    assert art.status_code == 200
    roster = art.json()["signups"]
    assert len(roster) == 10
    assert any("@" not in signup["email"] for signup in client.get(
        f"/api/classes/{_by_name(client)['Woodshop']['id']}"
    ).json()["signups"])


def test_seed_does_not_run_twice(tmp_path):
    url = f"sqlite:///{tmp_path / 'once.sqlite3'}"
    first = create_app(url)
    second = create_app(url)
    with TestClient(first) as client_a, TestClient(second) as client_b:
        assert len(client_a.get("/api/classes").json()) == 7
        assert len(client_b.get("/api/classes").json()) == 7


def test_signup_duplicate_full_and_drop(client):
    catalog = _by_name(client)
    algebra_id = catalog["Algebra I"]["id"]
    choir_id = catalog["Choir"]["id"]
    art_id = catalog["Studio Art"]["id"]

    duplicate = client.post(
        f"/api/classes/{algebra_id}/signups",
        json={"student_name": "  Ava   Brooks ", "email": "AVA.BROOKS@students.example"},
    )
    assert duplicate.status_code == 409
    assert "already signed up" in duplicate.json()["detail"]
    assert client.get(f"/api/classes/{algebra_id}").json()["enrolled"] == 7

    joined = client.post(
        f"/api/classes/{choir_id}/signups",
        json={"student_name": "Ava Brooks", "email": "ava.brooks@students.example"},
    )
    assert joined.status_code == 201
    choir = joined.json()
    assert choir["enrolled"] == 10
    assert choir["seats_remaining"] == 14
    assert any(signup["email"] == "ava.brooks@students.example" for signup in choir["signups"])

    full = client.post(
        f"/api/classes/{art_id}/signups",
        json={"student_name": "New Student", "email": "new.student@students.example"},
    )
    assert full.status_code == 409
    assert "full" in full.json()["detail"].lower()
    art = client.get(f"/api/classes/{art_id}").json()
    assert art["enrolled"] == 10
    assert art["status"] == "full"
    assert art["seats_remaining"] == 0

    dropped = client.delete(f"/api/signups/{art['signups'][0]['id']}")
    assert dropped.status_code == 200
    opened = dropped.json()
    assert opened["enrolled"] == 9
    assert opened["seats_remaining"] == 1
    assert opened["status"] == "almost_full"

    refilled = client.post(
        f"/api/classes/{art_id}/signups",
        json={"student_name": "New Student", "email": "new.student@students.example"},
    )
    assert refilled.status_code == 201
    assert refilled.json()["status"] == "full"
    assert refilled.json()["enrolled"] == 10

    rejected = client.post(
        f"/api/classes/{art_id}/signups",
        json={"student_name": "One More", "email": "one.more@students.example"},
    )
    assert rejected.status_code == 409
    assert client.get(f"/api/classes/{art_id}").json()["enrolled"] == 10


def test_missing_signup_and_class(client):
    assert client.get("/api/classes/9999").status_code == 404
    assert client.delete("/api/signups/9999").status_code == 404
    invalid = client.post(
        "/api/classes/1/signups",
        json={"student_name": "   ", "email": "ok@example.com"},
    )
    assert invalid.status_code == 422


def test_add_class_and_capacity_floor(client):
    created = client.post(
        "/api/classes",
        json={
            "name": "  Keyboarding  ",
            "instructor": "Ruth Hale",
            "schedule": "Friday, 1:00–2:00",
            "location": "Computer Lab",
            "description": "Home-row practice and a short timed drill.",
            "capacity": 2,
        },
    )
    assert created.status_code == 201
    course = created.json()
    assert course["name"] == "Keyboarding"
    assert course["enrolled"] == 0
    assert course["status"] == "open"
    class_id = course["id"]

    client.post(
        f"/api/classes/{class_id}/signups",
        json={"student_name": "Ada", "email": "ada@example.com"},
    )
    client.post(
        f"/api/classes/{class_id}/signups",
        json={"student_name": "Ben", "email": "ben@example.com"},
    )
    too_low = client.patch(f"/api/classes/{class_id}", json={"capacity": 1})
    assert too_low.status_code == 400
    assert "already enrolled" in too_low.json()["detail"]
    assert client.get(f"/api/classes/{class_id}").json()["capacity"] == 2

    closed = client.patch(f"/api/classes/{class_id}", json={"capacity": 2})
    assert closed.status_code == 200
    assert closed.json()["status"] == "full"

    widened = client.patch(f"/api/classes/{class_id}", json={"capacity": 4})
    assert widened.status_code == 200
    assert widened.json()["seats_remaining"] == 2
    assert widened.json()["status"] == "open"

    zero = client.patch(f"/api/classes/{class_id}", json={"capacity": 0})
    assert zero.status_code == 422


def _sample_class(capacity: int) -> dict:
    return {
        "name": "Last seats",
        "instructor": "Ada Lovelace",
        "schedule": "Monday, 9:00–10:00",
        "location": "Room 1",
        "description": "A class used to race the last open seats.",
        "capacity": capacity,
    }


def test_concurrent_signups_stop_at_the_cap(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'race.sqlite3'}")
    created = create_class(app.state.engine, _sample_class(5))
    start = threading.Barrier(20)

    def attempt(i: int):
        start.wait(timeout=10)
        try:
            add_signup(app.state.engine, created["id"], f"Student {i}", f"student{i}@example.com")
            return "ok"
        except AppError as exc:
            return exc.status_code

    with ThreadPoolExecutor(max_workers=20) as pool:
        results = list(pool.map(attempt, range(20)))

    assert results.count("ok") == 5
    assert results.count(409) == 15
    got = get_class(app.state.engine, created["id"])
    assert got["enrolled"] == 5
    assert got["seats_remaining"] == 0
    assert got["status"] == "full"


def test_concurrent_duplicate_signup_lands_once(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'dup.sqlite3'}")
    created = create_class(app.state.engine, _sample_class(8))
    start = threading.Barrier(12)

    def attempt(_i: int):
        start.wait(timeout=10)
        try:
            add_signup(app.state.engine, created["id"], "Same Student", "same@example.com")
            return "ok"
        except AppError as exc:
            return exc.status_code

    with ThreadPoolExecutor(max_workers=12) as pool:
        results = list(pool.map(attempt, range(12)))

    assert results.count("ok") == 1
    assert results.count(409) == 11
    assert get_class(app.state.engine, created["id"])["enrolled"] == 1
