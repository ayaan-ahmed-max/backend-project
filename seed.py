"""Rebuild every table and load the seed data.

Run from the project folder:  python seed.py
WARNING: this deletes the existing database and starts again from the seed.

The ids are fixed, because the Bruno tests and the endpoint inventory
examples rely on them. Ids 99999 never exist, for "not found" tests.

Test accounts (every password is correct-horse-42):
    1  mod_alex      alex@example.com    maintainer
    2  mira_plays    mira@example.com    player
    3  sam_speedruns sam@example.com     player
    4  jo_builds     jo@example.com      player
    5  kai_coop      kai@example.com     player
    6  rin_reads     rin@example.com     player   (no friends or follows: a stranger to everyone)
    7  pixelknight   pixel@example.com   player

Key examples:
    genre 2 = RPG, genre 5 = Roguelike, platform 1 = PC, platform 4 = Switch
    game 3 = Hades (RPG + Roguelike, on PC and Switch, released 2020-09-17)
    reviews on game 3: 12 by user 7 (8/10), 15 by user 2 (6/10), average 7.0; game 20 has none
    thread 12 = the only thread on Hades, started by user 7
    post 40 = its first post (user 7), post 41 = a reply (user 2)
    friends: 2+7 and 3+5 accepted; 4 -> 7 pending (user 7 can accept it)
"""

from datetime import date, datetime

from werkzeug.security import generate_password_hash

from app import create_app
from app.catalogue.models import Game, GameGenre, Genre, UserContent
from app.collection.models import CollectionEntry
from app.extensions import db
from app.forums.models import Post, Thread
from app.maintenance.models import GamePlatform, Platform
from app.social.models import Friendship
from app.users.models import User
from app.reviews.models import Review

PASSWORD = "correct-horse-42"  # the same for every seeded account, so testing is easy


def at(text):
    """"2026-11-17 11:00" -> a datetime, for fixed timestamps the examples can match."""
    return datetime.strptime(text, "%Y-%m-%d %H:%M")


# ---------------------------------------------------------------- users (Ayaan)

USERS = [
    # id, username, email, role, bio
    (1, "mod_alex", "alex@example.com", "maintainer", "Catalogue maintainer. Report wrong game data to me."),
    (2, "mira_plays", "mira@example.com", "player", "Roguelikes and cosy games"),
    (3, "sam_speedruns", "sam@example.com", "player", "Any% or nothing"),
    (4, "jo_builds", "jo@example.com", "player", None),
    (5, "kai_coop", "kai@example.com", "player", "Always looking for co-op partners"),
    (6, "rin_reads", "rin@example.com", "player", None),
    (7, "pixelknight", "pixel@example.com", "player", "RPG fan and trophy hunter"),
]


def seed_users():
    for user_id, username, email, role, bio in USERS:
        db.session.add(User(
            id=user_id,
            username=username,
            email=email,
            password_hash=generate_password_hash(PASSWORD),
            role=role,
            bio=bio,
            created_at=at("2026-11-17 10:30"),
        ))


# ---------------------------------------------------------- catalogue (Lakhan)

# Fixed list: maintainers link games to genres but can't add new ones
GENRES = {1: "Action", 2: "RPG", 3: "Adventure", 4: "Strategy", 5: "Roguelike", 6: "Platformer"}

GAMES = [
    # id, title, developer, publisher, genre ids, description
    (1, "The Witcher 3: Wild Hunt", "CD Projekt Red", "CD Projekt", [2, 3],
     "An open-world RPG following the monster hunter Geralt of Rivia."),
    (2, "Celeste", "Maddy Makes Games", "Maddy Makes Games", [6, 3],
     "A precise platformer about climbing a mountain."),
    (3, "Hades", "Supergiant Games", "Supergiant Games", [2, 5],
     "A rogue-like dungeon crawler set in the Greek underworld."),
    (4, "Stardew Valley", "ConcernedApe", "ConcernedApe", [2],
     "A farming life sim in a small rural town."),
    (5, "Elden Ring", "FromSoftware", "Bandai Namco", [1, 2],
     "An open-world action RPG in the Lands Between."),
    (6, "Hollow Knight", "Team Cherry", "Team Cherry", [1, 6, 3],
     "A hand-drawn action adventure in a ruined insect kingdom."),
    (7, "Slay the Spire", "Mega Crit", "Humble Games", [4, 5],
     "A deck-building roguelike where you climb a shifting spire."),
    (8, "Civilization VI", "Firaxis Games", "2K", [4],
     "A turn-based strategy game about building an empire to stand the test of time."),
    (9, "Dead Cells", "Motion Twin", "Motion Twin", [1, 5, 6],
     "A roguelike action platformer on an ever-changing island."),
    (10, "Portal 2", "Valve", "Valve", [3],
     "A first-person puzzle game built around a portal gun."),
    (11, "Baldur's Gate 3", "Larian Studios", "Larian Studios", [2, 4],
     "A party-based RPG with turn-based combat."),
    (12, "Super Mario Odyssey", "Nintendo", "Nintendo", [6, 3],
     "A 3D platformer where Mario travels between kingdoms."),
    (13, "Into the Breach", "Subset Games", "Subset Games", [4, 5],
     "Turn-based tactics with mechs defending cities from giant monsters."),
    (14, "Minecraft", "Mojang Studios", "Microsoft", [3],
     "A sandbox game about mining, crafting and building."),
    (15, "Doom Eternal", "id Software", "Bethesda Softworks", [1],
     "A fast first-person shooter."),
    (16, "Disco Elysium", "ZA/UM", "ZA/UM", [2],
     "A detective RPG driven by dialogue and skill checks."),
    (17, "Spelunky 2", "Mossmouth", "Mossmouth", [5, 6],
     "A roguelike platformer of deep, randomly built caves."),
    (18, "Age of Empires IV", "Relic Entertainment", "Xbox Game Studios", [4],
     "A real-time strategy game across medieval history."),
    (19, "Ori and the Will of the Wisps", "Moon Studios", "Xbox Game Studios", [1, 6, 3],
     "A platform adventure through a forest in need of saving."),
    (20, "Unpublished Demo Game", None, None, [],
     None),  # no genres, platforms or optional fields: for edge-case tests
]

CONTENT = [
    # id, game id, author id, type, title, body, url, created at
    (12, 3, 7, "guide", "Beating Meg on your first run", "Dash through her cast, then attack from behind.", None, "2026-11-17 11:00"),
    (13, 3, 2, "video", "Full Tartarus clear", None, "https://www.youtube.com/watch?v=example", "2026-11-17 11:30"),
]


def seed_catalogue():
    for genre_id, name in GENRES.items():
        db.session.add(Genre(id=genre_id, name=name))
    for game_id, title, developer, publisher, genre_ids, description in GAMES:
        db.session.add(Game(
            id=game_id, title=title, developer=developer,
            publisher=publisher, description=description,
        ))
    # the link tables have no relationships, so SQLAlchemy can't tell they must
    # come after games and genres: flush() writes the parents first
    db.session.flush()
    for game_id, _, _, _, genre_ids, _ in GAMES:
        for genre_id in genre_ids:
            db.session.add(GameGenre(game_id=game_id, genre_id=genre_id))

def seed_content():
    for content_id, game_id, user_id, type_, title, body, url, created in CONTENT:
        db.session.add(UserContent(
            id=content_id, game_id=game_id, user_id=user_id,
            type=type_, title=title, body=body, url=url,
            created_at=at(created),
        ))

# ------------------------------------------------------ maintenance (Haarisah)

# Fixed list: maintainers link games to platforms but can't add new ones
PLATFORMS = {1: "PC", 2: "PlayStation 5", 3: "Xbox Series X|S", 4: "Switch", 5: "Mobile"}

GAME_PLATFORMS = [
    # game id, platform id, release date (a game can come out on different dates per platform)
    (1, 1, "2015-05-19"), (1, 2, "2022-12-14"), (1, 4, "2019-10-15"),
    (2, 1, "2018-01-25"), (2, 4, "2018-01-25"),
    (3, 1, "2020-09-17"), (3, 4, "2020-09-17"),
    (4, 1, "2016-02-26"), (4, 4, "2017-10-05"), (4, 5, "2018-10-24"),
    (5, 1, "2022-02-25"), (5, 2, "2022-02-25"), (5, 3, "2022-02-25"),
    (6, 1, "2017-02-24"), (6, 4, "2018-06-12"),
    (7, 1, "2019-01-23"), (7, 4, "2019-06-06"), (7, 5, "2020-06-13"),
    (8, 1, "2016-10-21"), (8, 4, "2018-11-16"),
    (9, 1, "2018-08-07"), (9, 4, "2018-08-07"), (9, 5, "2019-08-28"),
    (10, 1, "2011-04-19"),
    (11, 1, "2023-08-03"), (11, 2, "2023-09-06"),
    (12, 4, "2017-10-27"),
    (13, 1, "2018-02-27"), (13, 4, "2018-08-28"),
    (14, 1, "2011-11-18"), (14, 2, "2022-03-01"), (14, 3, "2020-11-10"), (14, 4, "2018-06-21"), (14, 5, "2011-11-17"),
    (15, 1, "2020-03-20"), (15, 2, "2021-06-29"), (15, 3, "2021-06-29"),
    (16, 1, "2019-10-15"),
    (17, 1, "2020-09-29"), (17, 4, "2021-08-26"),
    (18, 1, "2021-10-28"),
    (19, 1, "2020-03-11"), (19, 3, "2020-11-10"), (19, 4, "2020-09-17"),
]


def seed_maintenance():
    for platform_id, name in PLATFORMS.items():
        db.session.add(Platform(id=platform_id, name=name))
    db.session.flush()  # platforms before the links that point at them
    for game_id, platform_id, released in GAME_PLATFORMS:
        db.session.add(GamePlatform(
            game_id=game_id, platform_id=platform_id,
            release_date=date.fromisoformat(released),
        ))
    # catalogue_changes starts empty: it records maintainers' edits made through the API


# --------------------------------------------------------- collection (Lee)

def seed_collection():
    """Add demo entries outside the pairs used by the ordered Bruno run."""
    for game_id, status, timestamp in (
        (4, "owned", at("2026-11-17 10:30")),
        (6, "played", at("2026-11-17 10:45")),
    ):
        db.session.add(CollectionEntry(
            user_id=3, game_id=game_id, status=status,
            added_at=timestamp, updated_at=timestamp,
        ))


# ----------------------------------------------------------- reviews (Zeeshan)

REVIEWS = [
    # id, game id, author id, rating, body, created at (ids match Zeeshan's inventory examples)
    (12, 3, 7, 8, "Great story, slow start.", "2026-11-17 13:00"),
    (15, 3, 2, 6, None, "2026-11-17 13:05"),  # a rating with no text
]  # game 20 has no reviews: its rating is null


def seed_reviews():
    for review_id, game_id, user_id, rating, body, created in REVIEWS:
        db.session.add(Review(
            id=review_id, game_id=game_id, user_id=user_id, rating=rating, body=body,
            created_at=at(created), updated_at=at(created),
        ))


# ------------------------------------------------------------ social (Husray)

FRIENDSHIPS = [
    # lower user id, higher user id, sent by, status (the model stores each pair once, lower id first)
    (2, 7, 7, "accepted"),
    (3, 5, 5, "accepted"),
    (4, 7, 4, "pending"),  # user 7 has a request waiting to accept
]  # user 6 stays unconnected: a stranger to everyone


def seed_social():
    for low_id, high_id, sent_by, status in FRIENDSHIPS:
        db.session.add(Friendship(
            user_low_id=low_id, user_high_id=high_id, requested_by=sent_by,
            status=status, created_at=at("2026-11-17 10:40"),
        ))


# ------------------------------------------------------------- forums (Victor)

THREADS = [
    # id, game id, author id, title, created at
    (10, 5, 3, "Is the Malenia fight worth learning?", "2026-11-16 09:00"),
    (11, 7, 2, "Best Ironclad starter relic?", "2026-11-16 18:30"),
    (12, 3, 7, "Best weapon for a first run?", "2026-11-17 11:00"),
]

POSTS = [
    # id, thread id, author id, body, created at (the first post of each thread is its author's)
    (36, 10, 3, "She keeps beating me in phase two. Do I keep trying or summon help?", "2026-11-16 09:00"),
    (37, 10, 5, "Summon. Co-op is half the fun of it.", "2026-11-16 09:45"),
    (38, 11, 2, "Burning Blood or swap it at the first boss?", "2026-11-16 18:30"),
    (39, 11, 4, "Keep Burning Blood unless the swap is Black Blood.", "2026-11-16 19:10"),
    (40, 12, 7, "I keep dying in Elysium. Which weapon would you start with?", "2026-11-17 11:00"),
    (41, 12, 2, "Shield of Chaos. The block saves you.", "2026-11-17 11:20"),
]


def seed_forums():
    for thread_id, game_id, user_id, title, created in THREADS:
        db.session.add(Thread(
            id=thread_id, game_id=game_id, user_id=user_id,
            title=title, created_at=at(created),
        ))
    db.session.flush()  # threads are written before their posts (foreign keys)
    for post_id, thread_id, user_id, body, created in POSTS:
        db.session.add(Post(
            id=post_id, thread_id=thread_id, user_id=user_id, body=body,
            created_at=at(created), updated_at=at(created),
        ))


# -----------------------------------------------------------------------------

def seed():
    """Insert parents before children: users and games come before anything
    that points at them. flush() writes each step so the next can use it."""
    for step in (seed_users, seed_catalogue, seed_maintenance,
                 seed_collection, seed_reviews, seed_social, seed_forums, seed_content):
        step()
        db.session.flush()


def main():
    app = create_app()  # create_app() imports every slice's models.py
    with app.app_context():
        db.drop_all()
        db.create_all()
        seed()
        db.session.commit()  # one transaction: either all the seed is saved or none of it
        tables = sorted(db.metadata.tables)
        print(f"Database ready at {db.engine.url}: {len(tables)} tables {tables}")
        for model in (User, Genre, Game, Platform, GamePlatform, CollectionEntry, Review, Friendship, Thread, Post, UserContent):
            print(f"  {model.__tablename__:<18} {db.session.query(model).count()} rows")


if __name__ == "__main__":
    main()
