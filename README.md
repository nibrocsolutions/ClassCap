# ClassCap

ClassCap is a small class-signup board. It lists each class with the instructor, schedule, room, and how full it is, and it will not enroll a student past the seat cap. Dropping a student opens that seat immediately.

The page is plain HTML, CSS, and JavaScript served by FastAPI. A Raspberry Pi only needs Docker. There is no Node.js install and no frontend build step on the Pi.

## Run with Docker on a Raspberry Pi

Raspberry Pi OS 64-bit (arm64) or 32-bit (armv7), with [Docker](https://docs.docker.com/engine/install/debian/) and the Docker Compose plugin. The image uses the official multi-arch `python:3.12-slim-bookworm` base.

```bash
git clone https://github.com/nibrocsolutions/ClassCap.git
cd ClassCap
docker compose up -d --build
```

On the Pi, open [http://127.0.0.1:8096/](http://127.0.0.1:8096/).

From a phone or another computer on the same network, open `http://<pi-lan-ip>:8096/`. The Pi's address is the first address from `hostname -I`.

`./run-on-pi.sh` runs the same `docker compose up -d --build` and prints both URLs:

```bash
chmod +x run-on-pi.sh
./run-on-pi.sh
```

The container is set to `restart: unless-stopped`, so ClassCap comes back after a Pi reboot. Signups live in the `classcap-data` Docker volume and survive restarts and image rebuilds.

### Use a different port

8096 is the default so ClassCap does not take 8080 or 8095. To publish a different host port:

```bash
PORT=8100 docker compose up -d --build
```

Inside the container the app always listens on port 8000. `PORT` only changes the port on the Pi.

### Logs, stop, and update

```bash
docker compose logs -f
docker compose down
git pull && docker compose up -d --build
```

`docker compose down` keeps the database volume. `docker compose down -v` deletes it, and the next start loads the sample classes again.

## What you can do

- Browse classes. Each card shows the instructor, schedule, location, enrolled count, cap, seats remaining, and a fill bar: **Open**, **Almost full** (80% or more), or **Full**.
- Sign a student up with a name and an email or student ID. The server refuses a signup when the class is full, and the button is disabled on a full class.
- Open a roster and drop a student. That seat is free on the next signup.
- Add a class, or change a class cap. The cap cannot be set below the number of students already enrolled.

The first time the database is empty, ClassCap loads sample classes in all three fill states and sample signups, including one student ID (`s-10482`) with no email address. Seeding does not run again while any class is stored, so real signups are left alone.

Anyone who can open the page can add classes and change rosters. ClassCap is meant for a trusted home or classroom network, not the public internet.

## How the cap is enforced

Each signup runs in one SQLite transaction that takes a reserved lock immediately (`BEGIN IMMEDIATE`). The seat count is checked and the row is inserted before that lock is released, so two people taking the last seat cannot both succeed. The same student cannot join a class twice (`class_id` + email, compared case-insensitively). A separate class can still have that student.

## Develop locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
pytest
uvicorn app.main:app --host 0.0.0.0 --port 8096
```

The local database file is `data/classcap.sqlite3`. Set `DATA_DIR` to put it somewhere else. `GET /health` returns `{"status":"ok"}` and is the Docker health check.
