"""Local demo storage; the same tables support PostgreSQL via DATABASE_URL."""
import os
from pathlib import Path

from sqlalchemy import JSON, Column, Integer, MetaData, String, Table, create_engine

metadata = MetaData()
events = Table("events", metadata, Column("id", String, primary_key=True), Column("app", String, nullable=False), Column("data", JSON, nullable=False))
recipes = Table("recipes", metadata, Column("id", String, primary_key=True), Column("version", Integer, nullable=False), Column("status", String, nullable=False), Column("spec", JSON, nullable=False))
settings = Table("settings", metadata, Column("id", String, primary_key=True), Column("data", JSON, nullable=False))
credentials = Table("credentials", metadata, Column("id", String, primary_key=True), Column("data", String, nullable=False))  # Fernet ciphertext
drafts = Table("drafts", metadata, Column("id", String, primary_key=True), Column("data", JSON, nullable=False))
assistant_proposals = Table("assistant_proposals", metadata, Column("id", String, primary_key=True), Column("data", JSON, nullable=False))
runs = Table("runs", metadata, Column("id", String, primary_key=True), Column("recipe_id", String, nullable=False), Column("data", JSON, nullable=False))


def make_engine(url=None):
    url = url or os.environ.get("DATABASE_URL", "sqlite:///.local/repeatless.db")
    if url == "sqlite:///.local/repeatless.db":
        Path(".local").mkdir(exist_ok=True)
    engine = create_engine(url, connect_args={"check_same_thread": False} if url.startswith("sqlite") else {})
    metadata.create_all(engine)
    return engine
