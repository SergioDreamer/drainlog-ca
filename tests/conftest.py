# Pytest fixtures for setting up and tearing down a temporary test database.

import os
import uuid

import psycopg
import pytest
from psycopg import sql


@pytest.fixture
def test_db_connection():
    base_url = os.environ["DRAINLOG_TEST_DB_URL"]
    database_name = f"drainlog_test_{uuid.uuid4().hex}"

    admin = psycopg.connect(base_url, autocommit=True)
    admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(database_name)))
    admin.close()

    conninfo = psycopg.conninfo.conninfo_to_dict(base_url)
    conninfo["dbname"] = database_name
    connection = psycopg.connect(**conninfo, autocommit=True)
    try:
        yield connection
    finally:
        connection.close()
        admin = psycopg.connect(base_url, autocommit=True)
        try:
            admin.execute(
                sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(database_name))
            )
        finally:
            admin.close()
