from sqlalchemy import Column, ForeignKey, Table

from src.database import Model

playlists_users_liked = Table(
    "playlists_users_liked",
    Model.metadata,
    Column(
        "playlist_id", ForeignKey("playlists.id", ondelete="CASCADE"), primary_key=True
    ),
    Column("user_id", ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
)

albums_users_liked = Table(
    "albums_users_liked",
    Model.metadata,
    Column("albums_id", ForeignKey("albums.id", ondelete="CASCADE"), primary_key=True),
    Column("user_id", ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
)
