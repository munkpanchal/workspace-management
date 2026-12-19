# Importing any model loads every table, so foreign keys resolve in processes that touch only
# some of them (the Celery worker loads invoices but never imports the user model directly).
from app.models import agency, tenancy

__all__ = ["agency", "tenancy"]
