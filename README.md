# backend-project

Online Videogames Database with Social Features: a REST API built with Python, Flask, SQLAlchemy and SQLite, with a small browser client (CMP5387 group project).

## Setup

Needs Python 3.13 or newer. Node.js 20 or newer is optional: only the Bruno CLI and the browser client's tests use it.

### Install Python for your system

Check what you have first with `python3 --version`. On Linux and macOS the command is `python3`; once the virtual environment in step 1 is active, plain `python` works everywhere.

**Debian / Ubuntu**
```
sudo apt update
sudo apt install python3 python3-venv python3-pip
sudo apt install nodejs npm         # optional
```
Debian 13 (trixie) and Ubuntu 25.04 or later ship Python 3.13 or newer. Debian 12 and Ubuntu 24.04 ship an older version (3.11 and 3.12); there, install 3.13 with [uv](https://docs.astral.sh/uv/) and use it for step 1 instead:
```
curl -LsSf https://astral.sh/uv/install.sh | sh
uv python install 3.13
uv venv --seed --python 3.13 .venv  # replaces "python3 -m venv .venv" in step 1; --seed adds pip
```

**Arch Linux** (and Manjaro, EndeavourOS)
```
sudo pacman -Syu python python-pip
sudo pacman -S nodejs npm           # optional
```
Arch's `python` package is always a current Python 3, and `venv` is included.

**macOS**

Install [Homebrew](https://brew.sh) if you don't have it, then:
```
brew install python@3.13
brew install node                   # optional
```
Homebrew's Python is `python3.13`. If `python3 --version` still shows an older version, use `python3.13 -m venv .venv` in step 1. The installer from [python.org](https://www.python.org/downloads/) works too. Don't use the Python that comes with Xcode's command line tools: it's older than 3.13.

On all three, `pip install` outside a virtual environment is blocked ("externally-managed-environment"). That's expected: step 1 creates the environment that the packages go into.

### Run the project

Run these from the project folder.

1. Create and activate a virtual environment:
   ```
   python3 -m venv .venv            # Windows: python -m venv .venv
   source .venv/bin/activate        # Windows: .venv\Scripts\activate
   ```
2. Install the exact package versions:
   ```
   pip install -r requirements.txt
   ```
3. Copy `.env.example` to `.env`, then set `SECRET_KEY` to your own value:
   ```
   cp .env.example .env             # Windows: copy .env.example .env
   python -c "import secrets; print(secrets.token_hex(32))"
   ```
4. Build the database and load the seed data (this deletes any existing database):
   ```
   python seed.py
   ```
5. Start the API and the website on http://127.0.0.1:5000:
   ```
   python run.py
   ```

## Test accounts

`seed.py` creates these accounts. Every one uses the password `correct-horse-42`.

| id | Username | Email | Role |
|---|---|---|---|
| 1 | mod_alex | alex@example.com | maintainer |
| 2 | mira_plays | mira@example.com | player |
| 3 | sam_speedruns | sam@example.com | player |
| 4 | jo_builds | jo@example.com | player |
| 5 | kai_coop | kai@example.com | player |
| 6 | rin_reads | rin@example.com | player |
| 7 | pixelknight | pixel@example.com | player |

Game 3 is Hades (two reviews, several platforms). Game 20 has no reviews.

## Using the website

With `python run.py` running, open http://127.0.0.1:5000 in a browser. It redirects to the site at `/ui/`.

| Page | Address |
|---|---|
| Browse games, game details, ratings and reviews | http://127.0.0.1:5000/ui/ |
| Register | http://127.0.0.1:5000/ui/register.html |
| Sign in | http://127.0.0.1:5000/ui/login.html |
| My Collection (signed in) | http://127.0.0.1:5000/ui/collection.html |

Flask serves the `frontend/` folder from the same address as the API, so there is no build step and no CORS setup. Browsing works without signing in; saving games to a collection and writing reviews need an account. `frontend/SERVER_SETUP.md` has a step-by-step walkthrough of the pages.

## Testing with Bruno

Open the `bruno/` folder in Bruno as a collection and select the `local` environment. `baseUrl` is the API address. Each folder logs in with its own requests and saves the token for the requests after it, so run a folder from the top.

To run the whole collection in one go, start from a freshly seeded database. The maintenance folder runs last because it edits and deletes seed records (it renames game 3 and deletes game 20) that the other folders rely on.

```
python seed.py
python run.py
```

Then, in a second terminal, either right-click the collection in Bruno and choose **Run**, or use the Bruno CLI:

```
npm install -g @usebruno/cli
cd bruno
bru run --env local
```

## Running the automated tests

The pytest suite uses its own in-memory database, so it never touches `instance/games.db` and does not need the server running:

```
python -m pytest
```

The browser client's API handling has its own tests (needs Node.js 20 or later):

```
node --test frontend/tests/client.test.mjs
```

## Project structure

```
app/
  __init__.py     create_app(): config, database, error handlers, registers every slice, serves frontend/ at /ui/
  extensions.py   the shared db object; switches on SQLite foreign keys
  errors.py       ApiError, shared error format and handlers (Ayaan)
  auth.py         tokens, login_required, maintainer_required, check_owner (Ayaan)
  users/          Ayaan       catalogue/   Lakhan      maintenance/  Haarisah
  collection/     Lee         reviews/     Victor      social/       Hussain
  forums/         Victor
                  each slice folder has models.py, routes.py (blueprint bp) and tests/
frontend/         the browser client: HTML, CSS and JavaScript (Lee)
bruno/            one folder per slice, plus environments/local.bru
design_docs/      D2 design documents, the group plan and the design change log
conftest.py       shared pytest fixtures: the app with the seed data in memory
seed.py           rebuilds the tables and loads the seed data
run.py            starts the API and the website
```

All errors use the shared format `{"error": {"code": 422, "message": "...", "field": "..."}}`. Raise `ApiError(code, message, field)` from `app.errors` in a route.

## Design documents

- `design_docs/CMP5387_design_doc_formatted.pdf`: the D2 design (requirements, ERDs, endpoint inventory)
- `design_docs/endpoint_inventory.md`: every endpoint with its happy and sad paths
- `design_docs/CMP5387_Group_Plan.md`: the full plan; section 11 is the design change log, which records where the build differs from the D2 design and why
