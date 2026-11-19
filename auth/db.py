import os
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
	sslmode=os.environ.get('DB_SSLMODE', 'require')
    )
    try:
        yield conn
    finally:
        conn.close()


@contextmanager
def migration_lock(nombre='psicologia_migrations'):
    """Serializa un bloque de migraciones de esquema (ensure_table_exists)
    entre los distintos workers de gunicorn que arrancan casi al mismo
    tiempo, cada uno importando el mismo módulo de rutas y por lo tanto
    intentando las mismas sentencias CREATE TABLE / ALTER TABLE en
    paralelo. Sin este lock, 2+ workers pueden chocar sobre la misma tabla
    y PostgreSQL puede resolverlo con un deadlock real — ver el incidente
    de producción del 2026-09-23 (psicologia/routes.py, bloque de
    ensure_table_exists() al cargar el módulo): un worker murió con
    "Worker failed to boot" y systemd tuvo que reiniciar todo el servicio.

    Usa un advisory lock de PostgreSQL a nivel de sesión (pg_advisory_lock/
    pg_advisory_unlock) — no de transacción — porque cada
    ensure_table_exists() abre y cierra su propia conexión (ver
    get_db_connection() arriba) y hace su propio commit(); un lock de
    sesión, sostenido en una conexión aparte y dedicada solo a esto, es lo
    único que puede envolver ese bloque de principio a fin sin importar
    cuántas conexiones/transacciones abran las funciones que están adentro.

    El primer worker que llega adquiere el lock y corre las migraciones;
    los demás quedan bloqueados esperando (no fallan, no reintentan, solo
    esperan) y cuando les toca el turno, las sentencias son no-ops porque
    ya son idempotentes (CREATE TABLE IF NOT EXISTS / ADD COLUMN IF NOT
    EXISTS) — el costo es una pequeña espera única al arranque, no un
    riesgo en tiempo de ejecución normal.

    `nombre` se convierte en la clave numérica del lock vía hashtext() de
    PostgreSQL, para no tener que inventar y mantener un número mágico a
    mano. Alcance actual: solo el bloque de migraciones del blueprint de
    Psicología (psicologia/routes.py) — el resto de PIRE (UserManager.
    _ensure_table_exists(), fuera de este blueprint) usa un patrón similar
    pero no quedó cubierto por este cambio; si en algún momento se ve el
    mismo tipo de deadlock ahí, aplica la misma solución.
    """
    conn = psycopg2.connect(
        host=DATABASE_CONFIG['host'],
        port=DATABASE_CONFIG['port'],
        dbname=DATABASE_CONFIG['name'],
        user=DATABASE_CONFIG['user'],
        password=DATABASE_CONFIG['password'],
        sslmode='require',
    )
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT pg_advisory_lock(hashtext(%s), 0)", (nombre,))
        yield
    finally:
        with conn.cursor() as cur:
            cur.execute("SELECT pg_advisory_unlock(hashtext(%s), 0)", (nombre,))
        conn.close()
