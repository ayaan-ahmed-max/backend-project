"""Victor: forums, threads and posts (models).

A game has many threads; a thread has many posts (one to many each).
A thread is always created together with its first post, in one transaction.
"""

from sqlalchemy.orm import column_property

from app.extensions import db  # the one shared database object


def to_iso(value):
    """Database timestamp -> "2026-11-17T11:00:00Z" (same format as users)."""
    return value.isoformat() + "Z"


class Thread(db.Model):
    __tablename__ = "threads"
    __table_args__ = (  # SQLite ignores VARCHAR lengths, so CHECKs enforce them
        db.CheckConstraint("length(trim(title)) >= 1", name="ck_threads_title_not_empty"),
        db.CheckConstraint("length(title) <= 200", name="ck_threads_title_length"),
    )

    id = db.Column(db.Integer, primary_key=True)
    # RESTRICT: a game with forum threads can't be deleted, so players' posts are never lost
    game_id = db.Column(db.Integer, db.ForeignKey("games.id", ondelete="RESTRICT"), nullable=False, index=True)
    # the author; users are never deleted through the API, so the default (RESTRICT) is kept
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, server_default=db.func.current_timestamp())

    # passive_deletes: leave deleting the posts to the database's ON DELETE CASCADE,
    # instead of SQLAlchemy loading and deleting every post itself
    posts = db.relationship(
        "Post",
        back_populates="thread",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="Post.id",
    )

    author = db.relationship("User")  # thread.author.username; load it with joinedload in lists

    def to_dict(self, list_item=False):
        """list_item=True adds username and post_count, for GET /games/{id}/threads."""
        data = {"id": self.id, "game_id": self.game_id, "user_id": self.user_id}
        if list_item:
            data["username"] = self.author.username
        data["title"] = self.title
        data["created_at"] = to_iso(self.created_at)
        if list_item:
            data["post_count"] = self.post_count  # defined below the Post class
        return data


class Post(db.Model):
    __tablename__ = "posts"
    __table_args__ = (
        db.CheckConstraint("length(trim(body)) >= 1", name="ck_posts_body_not_empty"),
        db.CheckConstraint("length(body) <= 5000", name="ck_posts_body_length"),
    )

    id = db.Column(db.Integer, primary_key=True)
    # CASCADE: posts mean nothing without their thread (decision F13);
    # the API decides who may delete a thread that has other players' replies
    thread_id = db.Column(db.Integer, db.ForeignKey("threads.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)  # the author
    body = db.Column(db.String(5000), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, server_default=db.func.current_timestamp())
    # set by the database on insert and again on every update (PATCH /posts/{id})
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        server_default=db.func.current_timestamp(),
        onupdate=db.func.current_timestamp(),
    )

    thread = db.relationship("Thread", back_populates="posts")
    author = db.relationship("User")

    def to_dict(self, list_item=False):
        """list_item=True adds username, for GET /threads/{id}/posts."""
        data = {"id": self.id, "thread_id": self.thread_id, "user_id": self.user_id}
        if list_item:
            data["username"] = self.author.username
        data["body"] = self.body
        data["created_at"] = to_iso(self.created_at)
        data["updated_at"] = to_iso(self.updated_at)
        return data


# post_count is worked out by the database as part of every thread query
# (SELECT ..., (SELECT count(posts.id) FROM posts WHERE posts.thread_id = threads.id)),
# so listing 20 threads is one query, and it works with paginate_query.
Thread.post_count = column_property(
    db.select(db.func.count(Post.id))
    .where(Post.thread_id == Thread.id)
    .correlate_except(Post)
    .scalar_subquery()
)
