import re
import sqlite3
from datetime import datetime

from sending_emails import update_email_table

SUICIDE_WARNING_KEYWORDS = (
    "suicide",
    "suicidal",
    "kill myself",
    "killing myself",
    "take my own life",
    "end my life",
    "end it all",
    "kms",
    "want to die",
    "wanna die",
    "wish i was dead",
    "wish i were dead",
    "don't want to live",
    "do not want to live",
    "dont want to live",
    "no reason to live",
    "nothing to live for",
    "better off dead",
    "can't go on",
    "cannot go on",
    "can't do this anymore",
    "cannot do this anymore",
    "can't keep living",
    "can't keep going",
    "life isn't worth living",
    "life is not worth living",
    "tired of living",
    "tired of being alive",
    "i give up on life",
    "i want everything to end",
    "i just want it to end",
    "there is no point in living",
    "goodbye forever",
    "final goodbye",
    "this is my last message",
    "you won't see me again",
    "everyone is better off without me",
    "you'd be better off without me",
    "people would be better off without me",
    "hurt myself",
    "harm myself",
    "self harm",
    "self-harm",
    "cut myself",
    "want to disappear",
    "wish i could disappear",
)



SUICIDE_WARNING_PATTERN = re.compile(
    "|".join(r"\b" + re.escape(keyword) for keyword in SUICIDE_WARNING_KEYWORDS)
)


def contains_suicide_warning_language(text: str) -> bool:
    normalized_text = text.casefold().replace("’", "'")
    return SUICIDE_WARNING_PATTERN.search(normalized_text) is not None


def create_practitioner_alert_email_notification(
    connection: sqlite3.Connection,
    alert_id: int,
    practitioner_id: int,
) -> None:
    alert = connection.execute(
        """
        SELECT u.name, swa.created_at,
               CASE WHEN swa.mood_entry_id IS NOT NULL
                    THEN 'mood' ELSE 'journal' END
        FROM suicide_warning_alerts AS swa
        JOIN users AS u ON u.user_id = swa.patient_id
        WHERE swa.alert_id = ?
        """,
        (alert_id,),
    ).fetchone()
    if alert is None:
        raise ValueError("The suicide warning alert does not exist.")

    practitioner = connection.execute(
        """
        SELECT email
        FROM users
        WHERE user_id = ? AND role = 'practitioner'
        """,
        (practitioner_id,),
    ).fetchone()
    if practitioner is None:
        raise ValueError("The assigned practitioner does not exist.")

    connection.execute(
        """
        INSERT INTO emails (
            to_user_id, to_address, subject, body, sent_at
        )
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            practitioner_id,
            practitioner[0],
            f"Suicide warning alert for {alert[0]}",
            (
                f"Alert #{alert_id} was recorded from a {alert[2]} entry "
                f"on {alert[1]}. Review it in the Suicide Warning Alerts "
                "section of TherapyLink."
            ),
            datetime.now().isoformat(timespec="seconds"),
        ),
    )



def create_moved_alerts_email_notification(
    connection: sqlite3.Connection,
    patient_id: int,
    practitioner_id: int,
    alert_count: int,
) -> None:
    patient = connection.execute(
        "SELECT name FROM users WHERE user_id = ?",
        (patient_id,),
    ).fetchone()

    practitioner = connection.execute(
        "SELECT email FROM users WHERE user_id = ?",
        (practitioner_id,),
    ).fetchone()

    if alert_count == 1:
        alert_text = "1 open risk alert"
    else:
        alert_text = f"{alert_count} risk alerts"

    connection.execute(
        """
        INSERT INTO emails (
            to_user_id, to_address, subject, body, sent_at
        )
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            practitioner_id,
            practitioner[0],
            f"Risk alerts for {patient[0]}",
            (
                f"{alert_text} for {patient[0]} were passed to you. "
                "Review them in the Suicide Alerts "
                "section of TherapyLink."
            ),
            datetime.now().isoformat(timespec="seconds"),
        ),
    )


def route_open_alerts_to_practitioner(
    connection: sqlite3.Connection,
    patient_id: int,
    practitioner_id: int,
) -> None:
    alerts = connection.execute(
        """
        SELECT alert_id
        FROM suicide_warning_alerts
        WHERE patient_id = ? AND status = 'open'
        """,
        (patient_id,),
    ).fetchall()

    connection.execute(
        """
        UPDATE suicide_warning_alerts
        SET recipient_type = 'practitioner',
            recipient_practitioner_id = ?,
            acknowledged_at = NULL,
            acknowledged_by = NULL,
            admin_notified_at = NULL
        WHERE patient_id = ? AND status = 'open'
        """,
        (practitioner_id, patient_id),
    )

    if alerts:
        create_moved_alerts_email_notification(
            connection,
            patient_id,
            practitioner_id,
            len(alerts),
        )


def route_open_alerts_to_admin_queue(
    connection: sqlite3.Connection,
    patient_id: int,
) -> None:
    connection.execute(
        """
        UPDATE suicide_warning_alerts
        SET recipient_type = 'admin_queue',
            recipient_practitioner_id = NULL,
            acknowledged_at = NULL,
            acknowledged_by = NULL
        WHERE patient_id = ? AND status = 'open'
        """,
        (patient_id,),
    )


def resolve_suicide_warning_alert(
    connection: sqlite3.Connection,
    alert_id: int,
    practitioner_id: int,
    resolution_note: str | None,
) -> bool:
    if resolution_note is None or not resolution_note.strip():
        raise ValueError("A resolution note is required.")
    note = resolution_note.strip()

    cursor = connection.execute(
        """
        UPDATE suicide_warning_alerts
        SET status = 'resolved',
            resolution_note = ?,
            resolved_at = ?,
            resolved_by = ?
        WHERE alert_id = ?
          AND recipient_practitioner_id = ?
          AND status = 'open'
        """,
        (
            note,
            datetime.now().isoformat(timespec="seconds"),
            practitioner_id,
            alert_id,
            practitioner_id,
        ),
    )
    return cursor.rowcount == 1


def acknowledge_suicide_warning_alert(
    connection: sqlite3.Connection,
    alert_id: int,
    practitioner_id: int,
) -> bool:
    cursor = connection.execute(
        """
        UPDATE suicide_warning_alerts
        SET acknowledged_at = ?,
            acknowledged_by = ?
        WHERE alert_id = ?
          AND recipient_practitioner_id = ?
          AND status = 'open'
          AND acknowledged_at IS NULL
        """,
        (
            datetime.now().isoformat(timespec="seconds"),
            practitioner_id,
            alert_id,
            practitioner_id,
        ),
    )
    return cursor.rowcount == 1


def create_suicide_warning_alert(
    connection: sqlite3.Connection,
    patient_id: int,
    *,
    mood_entry_id: int | None = None,
    journal_entry_id: int | None = None,
) -> None:
    if (mood_entry_id is None) == (journal_entry_id is None):
        raise ValueError("An alert must reference exactly one mood or journal entry.")

    practitioner = connection.execute(
        """
        SELECT assigned_practitioner_id
        FROM patient_profiles
        WHERE patient_id = ?
        """,
        (patient_id,),
    ).fetchone()

    practitioner_id = practitioner[0] if practitioner is not None else None
    recipient_type = "practitioner" if practitioner_id is not None else "admin_queue"
    created_at = datetime.now().isoformat(timespec="seconds")

    cursor = connection.execute(
        """
        INSERT INTO suicide_warning_alerts (
            patient_id, mood_entry_id, journal_entry_id,
            recipient_type, recipient_practitioner_id, created_at
        )
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            patient_id,
            mood_entry_id,
            journal_entry_id,
            recipient_type,
            practitioner_id,
            created_at,
        ),
    )
    if practitioner_id is not None:
        alert_id = cursor.lastrowid
        if alert_id is None:
            raise RuntimeError("Unable to retrieve the created suicide alert.")
        create_practitioner_alert_email_notification(
            connection, alert_id, practitioner_id
        )


def send_admin_alert_emails(connection: sqlite3.Connection) -> None:
    admins = connection.execute(
        """
        SELECT user_id
        FROM users
        WHERE role = 'admin' AND account_status = 'active'
        """
    ).fetchall()
    if not admins:
        return

    alerts = connection.execute(
        """
        SELECT swa.alert_id, u.name AS patient_name, swa.created_at,
               CASE WHEN swa.mood_entry_id IS NOT NULL
                    THEN 'mood' ELSE 'journal' END AS entry_type
        FROM suicide_warning_alerts AS swa
        JOIN users AS u ON u.user_id = swa.patient_id
        WHERE swa.recipient_type = 'admin_queue'
          AND swa.status = 'open'
          AND swa.admin_notified_at IS NULL
        ORDER BY swa.created_at, swa.alert_id
        """
    ).fetchall()

    for alert in alerts:
        with connection:
            connection.execute(
                """
                UPDATE suicide_warning_alerts
                SET admin_notified_at = ?
                WHERE alert_id = ?
                """,
                (datetime.now().isoformat(timespec="seconds"), alert["alert_id"]),
            )

        created = alert["created_at"][:16].replace("T", " ")
        body = (
            f"Risk alert #{alert['alert_id']} for {alert['patient_name']} has "
            f"no MHWP. It was recorded from a {alert['entry_type']} entry on "
            f"{created}. Allocate the patient to an MHWP in the Risk Alerts "
            "section of TherapyLink."
        )
        for admin in admins:
            update_email_table(
                connection,
                admin["user_id"],
                "Unallocated risk alert needs an MHWP",
                body,
                show_warning=False,
            )
