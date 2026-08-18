import psycopg2
from psycopg2.extras import RealDictCursor
from contextlib import contextmanager
from config.settings import DATABASE_CONFIG


@contextmanager
def get_db_connection():
    conn = psycopg2.connect(
        host=DATABASE_CONFIG['host'],
        port=DATABASE_CONFIG['port'],
        dbname=DATABASE_CONFIG['name'],
        user=DATABASE_CONFIG['user'],
        password=DATABASE_CONFIG['password'],
        cursor_factory=RealDictCursor,
	sslmode='require'
    )
    try:
        yield conn
    finally:
        conn.close()
