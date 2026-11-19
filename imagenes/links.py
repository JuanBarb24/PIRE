"""Vínculos auditables entre estudios DICOM y pacientes FHIR."""

import sqlite3
from datetime import datetime, timezone

from imagenes.dicom_backend.core.config import get_settings


class StudyLinks:
    def __init__(self, database_path=None):
        self.path = database_path or get_settings().database_path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS study_links (
                    study_uid TEXT PRIMARY KEY,
                    fhir_patient_id TEXT NOT NULL,
                    linked_by TEXT NOT NULL,
                    linked_at TEXT NOT NULL,
                    imagingstudy_id TEXT,
                    synced_fingerprint TEXT,
                    last_error TEXT,
                    last_synced_at TEXT,
                    deleting INTEGER NOT NULL DEFAULT 0
                )
            """)
            columns = {row["name"] for row in db.execute("PRAGMA table_info(study_links)")}
            if "deleting" not in columns:
                db.execute("ALTER TABLE study_links ADD COLUMN deleting INTEGER NOT NULL DEFAULT 0")
            db.execute("CREATE INDEX IF NOT EXISTS idx_study_links_patient ON study_links(fhir_patient_id)")
            db.execute("""
                CREATE TABLE IF NOT EXISTS dicom_patient_links (
                    source_ae TEXT NOT NULL,
                    dicom_patient_id TEXT NOT NULL,
                    fhir_patient_id TEXT NOT NULL,
                    linked_at TEXT NOT NULL,
                    PRIMARY KEY (source_ae, dicom_patient_id)
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS study_reconciliation_errors (
                    study_uid TEXT PRIMARY KEY,
                    error TEXT NOT NULL,
                    attempted_at TEXT NOT NULL
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS study_reconciliation_warnings (
                    study_uid TEXT PRIMARY KEY,
                    warning TEXT NOT NULL,
                    checked_at TEXT NOT NULL
                )
            """)

    def _connect(self):
        db = sqlite3.connect(self.path, timeout=30)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA busy_timeout=30000")
        return db

    def get(self, study_uid):
        with self._connect() as db:
            row = db.execute("SELECT * FROM study_links WHERE study_uid = ?", (study_uid,)).fetchone()
        return dict(row) if row else None

    def for_patient(self, patient_id):
        with self._connect() as db:
            rows = db.execute(
                "SELECT * FROM study_links WHERE fhir_patient_id = ? ORDER BY linked_at DESC",
                (patient_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def pending(self):
        with self._connect() as db:
            rows = db.execute("SELECT * FROM study_links WHERE deleting = 0 ORDER BY linked_at DESC").fetchall()
        return [dict(row) for row in rows]

    def link(self, study_uid, patient_id, actor):
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            existing = db.execute("SELECT fhir_patient_id, deleting FROM study_links WHERE study_uid = ?", (study_uid,)).fetchone()
            if existing and existing["deleting"]:
                raise ValueError("El estudio está en proceso de eliminación")
            if existing and existing["fhir_patient_id"] != patient_id:
                raise ValueError("El estudio ya está vinculado a otro paciente; requiere corrección administrativa")
            if not existing:
                db.execute(
                    "INSERT INTO study_links(study_uid, fhir_patient_id, linked_by, linked_at) VALUES (?, ?, ?, ?)",
                    (study_uid, patient_id, actor, datetime.now(timezone.utc).isoformat()),
                )
        return self.get(study_uid)

    def mark_deleting(self, study_uid):
        with self._connect() as db:
            result = db.execute(
                "UPDATE study_links SET deleting = 1 WHERE study_uid = ? AND deleting = 0",
                (study_uid,),
            )
            return result.rowcount == 1

    def unmark_deleting(self, study_uid):
        with self._connect() as db:
            db.execute("UPDATE study_links SET deleting = 0 WHERE study_uid = ?", (study_uid,))

    def remove(self, study_uid):
        with self._connect() as db:
            db.execute("DELETE FROM study_links WHERE study_uid = ?", (study_uid,))
            db.execute("DELETE FROM study_reconciliation_errors WHERE study_uid = ?", (study_uid,))
            db.execute("DELETE FROM study_reconciliation_warnings WHERE study_uid = ?", (study_uid,))

    def patient_for_dicom(self, source_ae, dicom_patient_id):
        with self._connect() as db:
            row = db.execute(
                "SELECT fhir_patient_id FROM dicom_patient_links WHERE source_ae = ? AND dicom_patient_id = ?",
                (source_ae, dicom_patient_id),
            ).fetchone()
        return row["fhir_patient_id"] if row else None

    def bind_dicom_patient(self, source_ae, dicom_patient_id, fhir_patient_id):
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            existing = db.execute(
                "SELECT fhir_patient_id FROM dicom_patient_links WHERE source_ae = ? AND dicom_patient_id = ?",
                (source_ae, dicom_patient_id),
            ).fetchone()
            if existing and existing["fhir_patient_id"] != fhir_patient_id:
                raise ValueError("El PatientID DICOM ya está asociado a otro paciente FHIR")
            if not existing:
                db.execute(
                    "INSERT INTO dicom_patient_links VALUES (?, ?, ?, ?)",
                    (source_ae, dicom_patient_id, fhir_patient_id, datetime.now(timezone.utc).isoformat()),
                )

    def rebind_dicom_patient(self, source_ae, dicom_patient_id, old_patient_id, new_patient_id):
        """Corrige un vínculo antiguo solo si el paciente importado ya no tiene estudios."""
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT 1 FROM study_links WHERE fhir_patient_id = ? LIMIT 1",
                          (old_patient_id,)).fetchone():
                raise ValueError("Hay estudios vinculados al paciente importado; requieren traslado antes de corregirlo")
            result = db.execute(
                """UPDATE dicom_patient_links SET fhir_patient_id = ?, linked_at = ?
                   WHERE source_ae = ? AND dicom_patient_id = ? AND fhir_patient_id = ?""",
                (new_patient_id, datetime.now(timezone.utc).isoformat(),
                 source_ae, dicom_patient_id, old_patient_id),
            )
            if result.rowcount != 1:
                raise ValueError("El vínculo DICOM cambió durante la corrección")

    def remove_patient_crosswalks(self, patient_id):
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT 1 FROM study_links WHERE fhir_patient_id = ? LIMIT 1",
                          (patient_id,)).fetchone():
                raise ValueError("El paciente todavía tiene estudios DICOM vinculados")
            db.execute("DELETE FROM dicom_patient_links WHERE fhir_patient_id = ?", (patient_id,))

    def reconciliation_error(self, study_uid):
        with self._connect() as db:
            row = db.execute(
                "SELECT error FROM study_reconciliation_errors WHERE study_uid = ?", (study_uid,),
            ).fetchone()
        return row["error"] if row else None

    def set_reconciliation_error(self, study_uid, error):
        with self._connect() as db:
            db.execute(
                "INSERT OR REPLACE INTO study_reconciliation_errors VALUES (?, ?, ?)",
                (study_uid, str(error)[:500], datetime.now(timezone.utc).isoformat()),
            )

    def clear_reconciliation_error(self, study_uid):
        with self._connect() as db:
            db.execute("DELETE FROM study_reconciliation_errors WHERE study_uid = ?", (study_uid,))

    def reconciliation_warning(self, study_uid):
        with self._connect() as db:
            row = db.execute(
                "SELECT warning FROM study_reconciliation_warnings WHERE study_uid = ?", (study_uid,),
            ).fetchone()
        return row["warning"] if row else None

    def set_reconciliation_warning(self, study_uid, warning):
        with self._connect() as db:
            if warning:
                db.execute(
                    "INSERT OR REPLACE INTO study_reconciliation_warnings VALUES (?, ?, ?)",
                    (study_uid, str(warning)[:500], datetime.now(timezone.utc).isoformat()),
                )
            else:
                db.execute("DELETE FROM study_reconciliation_warnings WHERE study_uid = ?", (study_uid,))

    def synced(self, study_uid, resource_id, fingerprint):
        with self._connect() as db:
            db.execute(
                """UPDATE study_links SET imagingstudy_id = ?, synced_fingerprint = ?,
                   last_error = NULL, last_synced_at = ? WHERE study_uid = ?""",
                (resource_id, fingerprint, datetime.now(timezone.utc).isoformat(), study_uid),
            )

    def failed(self, study_uid, error):
        with self._connect() as db:
            db.execute("UPDATE study_links SET last_error = ? WHERE study_uid = ?", (str(error)[:500], study_uid))
