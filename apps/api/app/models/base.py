from datetime import datetime

from sqlalchemy import DateTime
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    # Every timestamp is timestamptz (UTC).
    # Server-generated values (ids, updated_at) come back with the INSERT/UPDATE via RETURNING,
    # so nothing lazy-loads in async code.
    __mapper_args__ = {"eager_defaults": True}
    type_annotation_map = {datetime: DateTime(timezone=True)}
