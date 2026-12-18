from datetime import datetime

from sqlalchemy import DateTime
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    # Every timestamp is timestamptz (UTC).
    type_annotation_map = {datetime: DateTime(timezone=True)}
