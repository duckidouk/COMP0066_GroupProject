from datetime import date
import sqlite3

from patient_entries import log_patient_entry


def ensure_daily_mood_entry(connection: sqlite3.Connection, patient_id: int) -> None:
    today = date.today().isoformat()

    existing_entry = connection.execute(
        """
        SELECT 1
        FROM mood_entries
        WHERE patient_id = ? AND date(created_at) = ?
        LIMIT 1
        """,
        (patient_id, today),
    ).fetchone()

    if existing_entry is not None:
        print("You have already logged your mood today.\n")
        return

    log_patient_entry(connection, patient_id, "mood")
