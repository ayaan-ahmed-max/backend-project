"""Rebuild every table and load the seed data.

Run from the project folder:  python seed.py
WARNING: this deletes the existing database and starts again from the seed.
"""

from app import create_app
from app.extensions import db


def seed():
    """Insert the seed data with fixed ids, which the Bruno tests and the
    endpoint inventory examples rely on (e.g. game 3 = Hades, user 7 = pixelknight).

    Plan minimum: 1 maintainer, at least 3 players, the fixed genres and
    platforms, and at least 10 games with genres and platforms. Insert parents
    before children (users and games before reviews, threads before posts).
    """
    pass  # filled in on Wed once everyone's models are merged


def main():
    app = create_app()  # create_app() imports every slice's models.py
    with app.app_context():
        db.drop_all()
        db.create_all()
        seed()
        db.session.commit()
        tables = sorted(db.metadata.tables)
        print(f"Database ready at {db.engine.url}: {len(tables)} tables {tables}")


if __name__ == "__main__":
    main()
