import sqlite3  # only used to recognise SQLite connections below

from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import event
from sqlalchemy.engine import Engine

# The one database object for the whole app. Every slice's models import it:
#     from app.db import db
db = SQLAlchemy()


@event.listens_for(Engine, "connect")  # runs every time a new database connection is opened
def enable_sqlite_foreign_keys(dbapi_connection, connection_record):
    """Switch on foreign keys for each SQLite connection.

    SQLite ignores FOREIGN KEY rules unless this runs on every connection,
    so without it none of our RESTRICT / CASCADE / SET NULL rules would work.
    """
    if isinstance(dbapi_connection, sqlite3.Connection):  # skip if we ever move to MariaDB/MySQL
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys = ON")
        cursor.close()
