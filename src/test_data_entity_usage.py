# ****************************************************************************************
# File: test_data_entity_usage.py
# Location: src/
# Description: Test script for verifying data entity extraction patterns (SQL and ORM).
# Author: Paul G.
# Viber: Claude Code
# Git Reviewer: Paul & Grok
# Tuner: Local LLM
#
# Dependencies:
#   - Python standard library: os
#
# Usage:
#   python3 src/test_data_entity_usage.py
#
# Notes:
#   - This file is intentionally simple and fixture-like.
#   - It includes SQL string patterns and ORM-like access patterns for static extraction tests.
#   - Mock objects are used so the file can execute without requiring a real database.
# ****************************************************************************************

import os
from typing import Any, Tuple


# Pattern 1: SQL Table Names
def sql_query() -> Tuple[str, str, str, str]:
    """Return sample SQL statements containing table names for extraction tests."""
    query = "SELECT * FROM users WHERE id = 1"
    query2 = "INSERT INTO orders (user_id, total) VALUES (1, 100.0)"
    query3 = "UPDATE profiles SET bio = 'hello' WHERE user_id = 1"
    query4 = "DELETE FROM sessions WHERE expired = TRUE"
    return query, query2, query3, query4


# Pattern 2: ORM Model Patterns (db.session.add / db.session.query / session.query)
class User:
    """Mock ORM model used for static extraction patterns."""

    class Query:
        """Small mock query interface so this fixture can execute safely."""

        def get(self, value: Any) -> "User.Query":
            return self

        def filter_by(self, **kwargs: Any) -> "User.Query":
            return self

        def order_by(self, *args: Any) -> "User.Query":
            return self

        def all(self) -> list:
            return []

        def first(self) -> None:
            return None

    query = Query()

    @classmethod
    def filter_by(cls, **kwargs: Any) -> Query:
        return cls.query.filter_by(**kwargs)

    @classmethod
    def order_by(cls, *args: Any) -> Query:
        return cls.query.order_by(*args)


class MockSession:
    """Mock database session used to avoid real database dependencies."""

    def add(self, item: Any) -> None:
        return None

    def query(self, model: Any) -> User.Query:
        return model.query


class MockDB:
    """Mock database object with a session attribute."""

    def __init__(self) -> None:
        self.session = MockSession()


def orm_usage(db: MockDB) -> None:
    """Exercise common SQLAlchemy-style ORM patterns for static extraction."""
    db.session.add(User())
    db.session.query(User).all()

    session = db.session
    session.query(User).filter_by(id=1).first()
    return None


# Pattern 3: ORM Attribute Patterns (Model.query / Model.filter_by / Model.order_by)
def orm_attr_usage() -> Tuple[User.Query, User.Query, User.Query]:
    """Exercise model-level ORM attribute patterns for static extraction."""
    u = User.query.get(1)
    u2 = User.filter_by(name="test").all()
    u3 = User.order_by("id").first()
    return u, u2, u3


if __name__ == "__main__":
    sql_query()
    orm_usage(MockDB())
    orm_attr_usage()
