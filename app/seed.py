"""Sample classes spanning open, almost-full, and full rosters.

Loaded once, the first time the classes table is empty, so a rebuilt
container with a persisted volume keeps real signups.
"""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.models import Class, Signup

# (name, email). A few students sit in more than one class.
STUDENTS: list[tuple[str, str]] = [
    ("Ava Brooks", "ava.brooks@students.example"),
    ("Liam Carter", "liam.carter@students.example"),
    ("Noah Kim", "noah.kim@students.example"),
    ("Mia Alvarez", "mia.alvarez@students.example"),
    ("Ethan Patel", "ethan.patel@students.example"),
    ("Sofia Nguyen", "sofia.nguyen@students.example"),
    ("Lucas Bennett", "lucas.bennett@students.example"),
    ("Emma Rossi", "emma.rossi@students.example"),
    ("Oliver Grant", "oliver.grant@students.example"),
    ("Isla Rahman", "isla.rahman@students.example"),
    ("Henry Walsh", "henry.walsh@students.example"),
    ("Amelia Ortiz", "amelia.ortiz@students.example"),
    ("Jack Murphy", "jack.murphy@students.example"),
    ("Chloe Adams", "chloe.adams@students.example"),
    ("Benjamin Cruz", "benjamin.cruz@students.example"),
    ("Grace Hughes", "grace.hughes@students.example"),
    ("Leo Foster", "leo.foster@students.example"),
    ("Hannah Price", "hannah.price@students.example"),
    ("Owen Bailey", "owen.bailey@students.example"),
    ("Lily Chen", "lily.chen@students.example"),
    ("Samuel Reed", "samuel.reed@students.example"),
    ("Zoe Martin", "zoe.martin@students.example"),
    ("Daniel Cooper", "daniel.cooper@students.example"),
    ("Nora Singh", "nora.singh@students.example"),
    ("Caleb Wright", "caleb.wright@students.example"),
    ("Aria Flores", "aria.flores@students.example"),
    ("Julian Park", "julian.park@students.example"),
    ("Stella Gomez", "stella.gomez@students.example"),
    ("Isaac Morgan", "isaac.morgan@students.example"),
    ("Violet Hayes", "violet.hayes@students.example"),
    ("Wyatt Coleman", "S-10482"),
    ("Scarlett Diaz", "scarlett.diaz@students.example"),
    ("Gabriel Torres", "gabriel.torres@students.example"),
    ("Penelope Ward", "penelope.ward@students.example"),
    ("Matthew Bell", "matthew.bell@students.example"),
    ("Layla Cook", "layla.cook@students.example"),
    ("Anthony Rivera", "anthony.rivera@students.example"),
    ("Eleanor Brooks", "eleanor.brooks@students.example"),
    ("Dylan Scott", "dylan.scott@students.example"),
    ("Hazel Perry", "hazel.perry@students.example"),
    ("Joseph Sanders", "joseph.sanders@students.example"),
    ("Aurora Long", "aurora.long@students.example"),
    ("Andrew Kelly", "andrew.kelly@students.example"),
    ("Claire Murphy", "claire.murphy@students.example"),
    ("Joshua Bennett", "joshua.bennett@students.example"),
]

# enrollment counts are chosen so the catalog shows every fill state:
# open under 80%, almost full at 80% or more, and full at the cap.
CLASSES: list[dict] = [
    {
        "name": "Algebra I",
        "instructor": "Elena Vasquez",
        "schedule": "Mon & Wed, 9:00–10:15",
        "location": "Room 12",
        "description": (
            "Linear equations, graphing, and the first proofs of the year. "
            "Bring a notebook and a pencil. Calculators stay in the drawer until the second unit."
        ),
        "capacity": 18,
        "students": STUDENTS[0:7],
    },
    {
        "name": "Biology Lab",
        "instructor": "James Okonkwo",
        "schedule": "Tue & Thu, 1:00–2:30",
        "location": "Science Lab",
        "description": (
            "Microscopes, a pond-water survey, and careful lab notes. "
            "Coats are in the closet. This section is nearly full."
        ),
        "capacity": 12,
        "students": STUDENTS[5:15],
    },
    {
        "name": "Studio Art",
        "instructor": "Priya Shah",
        "schedule": "Friday, 10:00–12:00",
        "location": "Art Room",
        "description": (
            "Drawing, watercolor, and a short printmaking project. "
            "The roster is closed until someone drops."
        ),
        "capacity": 10,
        "students": STUDENTS[14:24],
    },
    {
        "name": "American Literature",
        "instructor": "Helen Brooks",
        "schedule": "Mon & Wed, 11:00–12:15",
        "location": "Library",
        "description": (
            "Essays and short novels from the nineteenth and twentieth centuries, "
            "read aloud in a weekly discussion circle."
        ),
        "capacity": 16,
        "students": STUDENTS[20:24],
    },
    {
        "name": "Woodshop",
        "instructor": "Carlos Rivera",
        "schedule": "Thursday, 3:00–5:00",
        "location": "Workshop",
        "description": (
            "Measuring, joinery, and one take-home project. "
            "Safety glasses go on before the tools come out."
        ),
        "capacity": 8,
        "students": STUDENTS[24:31],
    },
    {
        "name": "Choir",
        "instructor": "Naomi Adler",
        "schedule": "Tuesday, 4:00–5:15",
        "location": "Music Hall",
        "description": "Two- and three-part singing for new and returning voices. No audition.",
        "capacity": 24,
        "students": STUDENTS[8:17],
    },
    {
        "name": "Intro to Python",
        "instructor": "Samir Patel",
        "schedule": "Wednesday, 2:00–3:30",
        "location": "Computer Lab",
        "description": (
            "A first programming class: variables, loops, and a tiny project of your own. "
            "Laptops are already on the benches."
        ),
        "capacity": 14,
        "students": STUDENTS[31:45],
    },
]


def seed_if_empty(engine: Engine) -> bool:
    """Insert the sample catalog when no classes exist. Returns True if it seeded."""
    with Session(engine) as session:
        with session.begin():
            existing = session.scalar(select(func.count()).select_from(Class)) or 0
            if existing:
                return False
            for spec in CLASSES:
                course = Class(
                    name=spec["name"],
                    instructor=spec["instructor"],
                    schedule=spec["schedule"],
                    location=spec["location"],
                    description=spec["description"],
                    capacity=spec["capacity"],
                )
                session.add(course)
                session.flush()
                for student_name, email in spec["students"]:
                    session.add(
                        Signup(
                            class_id=course.id,
                            student_name=student_name,
                            email=email.strip().lower(),
                        )
                    )
            return True
