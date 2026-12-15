import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta
from functools import wraps

from utils import is_valid_name, normalize_name
from suicide_warning import (
    route_open_alerts_to_admin_queue,
    route_open_alerts_to_practitioner,
)

MAX_PATIENTS_PER_MHWP = 10

OVERDUE_ALERT_HOURS = 24

_connections_in_transaction = []


@contextmanager
def transaction(connection):
    if any(connection is opened for opened in _connections_in_transaction):
        yield
        return

    if connection.in_transaction:
        connection.commit()

    _connections_in_transaction.append(connection)
    try:
        connection.execute("BEGIN IMMEDIATE")

        try:
            yield
        except BaseException:
            connection.execute("ROLLBACK")
            raise
        else:
            connection.execute("COMMIT")
    finally:
        _connections_in_transaction[:] = [
            opened for opened in _connections_in_transaction if opened is not connection
        ]


def atomic(function):

    @wraps(function)
    def run_in_transaction(connection, *args, **kwargs):
        with transaction(connection):
            return function(connection, *args, **kwargs)

    return run_in_transaction


def error_text(error):
    if isinstance(error, sqlite3.OperationalError) and "locked" in str(error):
        return "The database is busy. Please try again later."
    return str(error)


def count_mhwp_patients(connection, mhwp_id):
    return connection.execute(
        """
        SELECT COUNT(*) AS patient_count
        FROM patient_profiles AS p
        JOIN users AS u
            ON u.user_id = p.patient_id
        WHERE p.assigned_practitioner_id = ?
          AND u.account_status = 'active'
        """,
        (mhwp_id,)
    ).fetchone()["patient_count"]


# A2a - Allocate an unallocated patient to an MHWP

def get_patients_for_allocation_menu(connection):
    return connection.execute("""
        SELECT u.user_id, u.name, u.account_status, m.name AS mhwp_name,
               p.assigned_practitioner_id, u.username
        FROM users AS u
        JOIN patient_profiles AS p
            ON u.user_id = p.patient_id
        LEFT JOIN users AS m
            ON p.assigned_practitioner_id = m.user_id
        WHERE u.role = 'patient'
        ORDER BY u.name
    """).fetchall()

def get_unallocated_patients(connection):
    return connection.execute(
        """
        SELECT u.user_id, u.name
        FROM users AS u
        JOIN patient_profiles AS p
            ON u.user_id = p.patient_id
        WHERE u.role = 'patient'
          AND u.account_status = 'active'
          AND p.assigned_practitioner_id IS NULL
        ORDER BY u.name
        """
    ).fetchall()



# A2a - Find active mental health practitioners

def get_active_mhwps(connection):
    return connection.execute(
        """
        SELECT m.user_id, m.name, COUNT(pu.user_id) AS patient_count
        FROM users AS m
        LEFT JOIN patient_profiles AS p
            ON p.assigned_practitioner_id = m.user_id
        LEFT JOIN users AS pu
            ON pu.user_id = p.patient_id
           AND pu.account_status = 'active'
        WHERE m.role = 'practitioner'
          AND m.account_status = 'active'
        GROUP BY m.user_id, m.name
        ORDER BY m.name
        """
    ).fetchall()


# A2b - Find the future live bookings between a patient and an MHWP

def get_future_bookings_with_mhwp(connection, patient_id, mhwp_id):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    return connection.execute(
        """
        SELECT appointment_id, scheduled_time
        FROM appointments
        WHERE patient_id = ?
          AND practitioner_id = ?
          AND status IN ('requested', 'confirmed')
          AND datetime(scheduled_time) > datetime(?)
        ORDER BY datetime(scheduled_time)
        """,
        (patient_id, mhwp_id, now)
    ).fetchall()


@atomic
def change_patient_allocation(connection, patient_id, mhwp_id):

    patient = connection.execute(
        """
        SELECT p.assigned_practitioner_id
        FROM users AS u
        JOIN patient_profiles AS p
            ON u.user_id = p.patient_id
        WHERE u.user_id = ?
          AND u.role = 'patient'
          AND u.account_status = 'active'
        """,
        (patient_id,)
    ).fetchone()

    if patient is None:
        return False, []

    old_mhwp_id = patient["assigned_practitioner_id"]

    if mhwp_id is not None:
        mhwp = connection.execute(
            """
            SELECT user_id
            FROM users
            WHERE user_id = ?
              AND role = 'practitioner'
              AND account_status = 'active'
            """,
            (mhwp_id,)
        ).fetchone()

        if mhwp is None:
            return False, []

    if old_mhwp_id == mhwp_id:
        return True, []

    if (
        mhwp_id is not None
        and count_mhwp_patients(connection, mhwp_id) >= MAX_PATIENTS_PER_MHWP
    ):
        raise ValueError(
            f"The selected MHWP already has {MAX_PATIENTS_PER_MHWP} patients."
        )

    cancelled = []

    if old_mhwp_id is not None:
        cancelled = get_future_bookings_with_mhwp(
            connection, patient_id, old_mhwp_id
        )

    for booking in cancelled:
        connection.execute(
            """
            UPDATE appointments
            SET status = 'cancelled'
            WHERE appointment_id = ?
            """,
            (booking["appointment_id"],)
        )

    result = connection.execute(
        """
        UPDATE patient_profiles
        SET assigned_practitioner_id = ?
        WHERE patient_id = ?
        """,
        (mhwp_id, patient_id)
    )

    if result.rowcount != 1:
        raise ValueError("Unable to change the allocation.")
    if mhwp_id is None:
        route_open_alerts_to_admin_queue(connection, patient_id)
        record_patient_alerts_handling(connection, patient_id, None)
    else:
        route_open_alerts_to_practitioner(connection, patient_id, mhwp_id)
        record_patient_alerts_handling(connection, patient_id, "allocated")

    return True, cancelled


# A3 - Get patients and MHWPs for the Admin to manage

def get_users_for_edit(connection):
    return connection.execute(
        """
        SELECT user_id, name, role, account_status, username
        FROM users
        WHERE role IN ('patient', 'practitioner')
        ORDER BY role, name
        """
    ).fetchall()


def get_mhwp_patients(connection, mhwp_id):
    return connection.execute(
        """
        SELECT u.user_id, u.name, u.username, u.account_status
        FROM patient_profiles AS p
        JOIN users AS u
            ON u.user_id = p.patient_id
        WHERE p.assigned_practitioner_id = ?
          AND u.account_status = 'active'
        ORDER BY u.name
        """,
        (mhwp_id,)
    ).fetchall()


def email_used_by_other_user(connection, email, user_id):
    return connection.execute(
        "SELECT 1 FROM users WHERE email = ? COLLATE NOCASE AND user_id != ? LIMIT 1;",
        (email, user_id)
    ).fetchone() is not None


@atomic
def update_user_detail(connection, user_id, field_number, new_value):

    user = connection.execute(
        """
        SELECT role, account_status
        FROM users
        WHERE user_id = ?
        """,
        (user_id,)
    ).fetchone()

    if user is None:
        return False

    if user["role"] == "admin" or user["account_status"] != "active":
        return False

    # Update the selected field
    if field_number == 1:
        if not is_valid_name(new_value):
            return False

        new_value = normalize_name(new_value)
        result = connection.execute(
            "UPDATE users SET name = ? WHERE user_id = ?",
            (new_value, user_id)
        )

    elif field_number == 2:
        result = connection.execute(
            "UPDATE users SET email = ? WHERE user_id = ?",
            (new_value, user_id)
        )

    elif field_number == 3 and user["role"] == "patient":
        result = connection.execute(
            """
            UPDATE patient_profiles
            SET emergency_contact_email = ?
            WHERE patient_id = ?
            """,
            (new_value or None, user_id)
        )

    # Gender and date of birth can be edited for patients only
    elif field_number == 4 and user["role"] == "patient":
        result = connection.execute(
            "UPDATE users SET gender = ? WHERE user_id = ?",
            (new_value, user_id)
        )

    elif field_number == 5 and user["role"] == "patient":
        result = connection.execute(
            "UPDATE users SET date_of_birth = ? WHERE user_id = ?",
            (new_value, user_id)
        )

    else:
        return False

    return result.rowcount == 1


def get_open_alerts(connection):
    cutoff = (
        datetime.now() - timedelta(hours=OVERDUE_ALERT_HOURS)
    ).strftime("%Y-%m-%d %H:%M:%S")

    return connection.execute(
        """
        SELECT swa.alert_id,
               p.user_id AS patient_id,
               p.name AS patient_name,
               p.username AS patient_username,
               swa.created_at,
               CASE WHEN swa.recipient_type = 'admin_queue'
                         THEN 'unallocated'
                    WHEN datetime(swa.created_at) <= datetime(?)
                         THEN 'overdue'
                    ELSE 'open' END AS kind,
               swa.recipient_practitioner_id AS mhwp_id,
               m.name AS mhwp_name,
               m.username AS mhwp_username,
               m.email AS mhwp_email,
               swa.admin_action,
               swa.admin_action_at,
               swa.acknowledged_at
        FROM suicide_warning_alerts AS swa
        JOIN users AS p ON p.user_id = swa.patient_id
        LEFT JOIN users AS m ON m.user_id = swa.recipient_practitioner_id
        WHERE swa.status = 'open'
        ORDER BY swa.created_at, swa.alert_id
        """,
        (cutoff,)
    ).fetchall()


def get_open_alerts_for_patient(connection, patient_id):
    return connection.execute(
        """
        SELECT alert_id,
               created_at,
               CASE WHEN mood_entry_id IS NOT NULL
                    THEN 'mood' ELSE 'journal' END AS entry_type,
               recipient_practitioner_id AS mhwp_id
        FROM suicide_warning_alerts
        WHERE patient_id = ?
          AND status = 'open'
        ORDER BY created_at, alert_id
        """,
        (patient_id,)
    ).fetchall()


def record_admin_alert_handling(connection, alert_id, action):
    with connection:
        connection.execute(
            """
            UPDATE suicide_warning_alerts
            SET admin_action = ?,
                admin_action_at = ?
            WHERE alert_id = ?
            """,
            (action, datetime.now().isoformat(timespec="seconds"), alert_id)
        )


def record_patient_alerts_handling(connection, patient_id, action):
    connection.execute(
        """
        UPDATE suicide_warning_alerts
        SET admin_action = ?,
            admin_action_at = ?
        WHERE patient_id = ?
          AND status = 'open'
        """,
        (
            action,
            None if action is None
            else datetime.now().isoformat(timespec="seconds"),
            patient_id,
        )
    )


# Move a practitioner's suicide warning alerts to the Admin queue
def move_practitioner_alerts_to_admin_queue(connection, mhwp_id):
    connection.execute(
        """
        UPDATE suicide_warning_alerts
        SET recipient_type = 'admin_queue',
            recipient_practitioner_id = NULL,
            admin_action = NULL,
            admin_action_at = NULL,
            acknowledged_at = NULL,
            acknowledged_by = NULL
        WHERE recipient_practitioner_id = ?
          AND status = 'open'
        """,
        (mhwp_id,)
    )


def release_practitioner_resolved_alerts(connection, mhwp_id):
    connection.execute(
        """
        UPDATE suicide_warning_alerts
        SET recipient_type = 'admin_queue',
            recipient_practitioner_id = NULL
        WHERE recipient_practitioner_id = ?
          AND status = 'resolved'
        """,
        (mhwp_id,)
    )

    connection.execute(
        """
        UPDATE suicide_warning_alerts
        SET resolved_by = NULL
        WHERE resolved_by = ?
        """,
        (mhwp_id,)
    )

    connection.execute(
        """
        UPDATE suicide_warning_alerts
        SET acknowledged_by = NULL
        WHERE acknowledged_by = ?
        """,
        (mhwp_id,)
    )


# A4 - Delete a patient or MHWP

@atomic
def delete_user(connection, user_id):

    # Ensure automatic foreign-key actions are enabled
    foreign_keys = connection.execute(
        "PRAGMA foreign_keys"
    ).fetchone()["foreign_keys"]

    if foreign_keys != 1:
        raise RuntimeError("Foreign keys must be enabled before deletion.")

    # Check that the user exists and is not an Admin
    user = connection.execute(
        """
        SELECT role
        FROM users
        WHERE user_id = ?
          AND role IN ('patient', 'practitioner')
        """,
        (user_id,)
    ).fetchone()

    if user is None:
        return False

    # Find future bookings that require notifications
    bookings, patients = get_disable_impact(connection, user_id)
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Perform all changes in one transaction

    # Step 1 - Record cancellation emails
    for booking in bookings:
        booking_id = booking["appointment_id"]
        patient_id = booking["patient_id"]
        mhwp_id = booking["mhwp_id"]
        when = booking["scheduled_time"]
        patient_name = booking["patient_name"]
        patient_email = booking["patient_email"]
        mhwp_name = booking["mhwp_name"]
        mhwp_email = booking["mhwp_email"]

        subject = "Appointment cancelled"
        body = (
            f"The appointment on {when} between "
            f"{patient_name} and {mhwp_name} "
            "has been cancelled because an account was deleted."
        )

        for recipient_id, address in [
            (patient_id, patient_email),
            (mhwp_id, mhwp_email)
        ]:
            connection.execute(
                """
                INSERT INTO emails
                    (to_user_id, to_address, subject, body, sent_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (recipient_id, address, subject, body, now)
            )

    # Move warning alerts before deleting an MHWP
    if user["role"] == "practitioner":
        move_practitioner_alerts_to_admin_queue(connection, user_id)
        release_practitioner_resolved_alerts(connection, user_id)


    # Step 2 - Delete the user
    result = connection.execute(
        """
        DELETE FROM users
        WHERE user_id = ?
          AND role IN ('patient', 'practitioner')
        """,
        (user_id,)
    )

    if result.rowcount != 1:
        raise RuntimeError("Unable to delete the selected user.")

    return True


# A5 - Find bookings and allocations affected by disabling a user

def get_disable_impact(connection, user_id):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    bookings = connection.execute(
        """
        SELECT a.appointment_id, a.patient_id,
               a.practitioner_id AS mhwp_id, a.scheduled_time,
               p.name AS patient_name, p.email AS patient_email,
               m.name AS mhwp_name, m.email AS mhwp_email
        FROM appointments AS a
        JOIN users AS p ON a.patient_id = p.user_id
        JOIN users AS m ON a.practitioner_id = m.user_id
        WHERE (a.patient_id = ? OR a.practitioner_id = ?)
          AND a.status IN ('requested', 'confirmed')
          AND datetime(a.scheduled_time) > datetime(?)
        """,
        (user_id, user_id, now)
    ).fetchall()

    patients = connection.execute(
        """
        SELECT u.name
        FROM patient_profiles AS pp
        JOIN users AS u ON pp.patient_id = u.user_id
        WHERE (pp.patient_id = ?
               AND pp.assigned_practitioner_id IS NOT NULL)
           OR pp.assigned_practitioner_id = ?
        ORDER BY u.name
        """,
        (user_id, user_id)
    ).fetchall()

    return bookings, patients


# A5 - Disable a user and handle related records

@atomic
def disable_user(connection, user_id):

    user = connection.execute(
        """
        SELECT role
        FROM users
        WHERE user_id = ?
          AND role IN ('patient', 'practitioner')
          AND account_status = 'active'
        """,
        (user_id,)
    ).fetchone()

    if user is None:
        return False

    bookings, patients = get_disable_impact(connection, user_id)
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Save all changes together

    # Step 1 - Cancel future live bookings
    for booking in bookings:
        booking_id = booking["appointment_id"]
        patient_id = booking["patient_id"]
        mhwp_id = booking["mhwp_id"]
        when = booking["scheduled_time"]
        patient_name = booking["patient_name"]
        patient_email = booking["patient_email"]
        mhwp_name = booking["mhwp_name"]
        mhwp_email = booking["mhwp_email"]

        connection.execute(
            """
            UPDATE appointments
            SET status = 'cancelled'
            WHERE appointment_id = ?
            """,
            (booking_id,)
        )

        # Step 2 - Record an email for both people
        subject = "Appointment cancelled"
        body = (
            f"The appointment on {when} between "
            f"{patient_name} and {mhwp_name} "
            "has been cancelled because an account was disabled."
        )

        for recipient_id, address in [
            (patient_id, patient_email),
            (mhwp_id, mhwp_email)
        ]:
            connection.execute(
                """
                INSERT INTO emails
                    (to_user_id, to_address, subject, body, sent_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (recipient_id, address, subject, body, now)
            )
    
    # Move warning alerts when disabling an MHWP
    if user["role"] == "practitioner":
        move_practitioner_alerts_to_admin_queue(connection, user_id)


    # Step 3 - Remove affected patient allocations
    if user["role"] == "patient":
        route_open_alerts_to_admin_queue(connection, user_id)
        connection.execute(
            """
            UPDATE patient_profiles
            SET assigned_practitioner_id = NULL
            WHERE patient_id = ?
            """,
            (user_id,)
        )

    else:
        connection.execute(
            """
            UPDATE patient_profiles
            SET assigned_practitioner_id = NULL
            WHERE assigned_practitioner_id = ?
            """,
            (user_id,)
        )

    # Step 4 - Disable the account
    result = connection.execute(
        """
        UPDATE users
        SET account_status = 'disabled',
            disabled_at = ?
        WHERE user_id = ?
          AND account_status = 'active'
        """,
        (now, user_id)
    )

    if result.rowcount != 1:
        raise ValueError("Unable to disable the account.")

    return True




# A5 - Re-enable a disabled user
# Past allocations and cancelled bookings are not restored.

@atomic
def enable_user(connection, user_id):
    result = connection.execute(
        """
        UPDATE users
        SET account_status = 'active',
            disabled_at = NULL
        WHERE user_id = ?
          AND role IN ('patient', 'practitioner')
          AND account_status = 'disabled'
        """,
        (user_id,)
    )

    return result.rowcount == 1


def timestamp(value):
    return value.strftime("%Y-%m-%dT%H:%M:%S")


def count_users(connection, role, status):
    return connection.execute(
        """
        SELECT COUNT(*) AS total
        FROM users
        WHERE role = ?
          AND account_status = ?
        """,
        (role, status)
    ).fetchone()["total"]


def count_week_appointments(connection, status, week_start, next_week):
    return connection.execute(
        """
        SELECT COUNT(*) AS total
        FROM appointments AS a
        JOIN users AS m ON m.user_id = a.practitioner_id
        WHERE m.account_status = 'active'
          AND a.status = ?
          AND a.scheduled_time >= ?
          AND a.scheduled_time < ?
        """,
        (status, timestamp(week_start), timestamp(next_week))
    ).fetchone()["total"]


def get_weekly_bookings_by_mhwp(connection, week_start, next_week):
    return connection.execute(
        """
        SELECT practitioner_id AS mhwp_id,
               SUM(status = 'confirmed') AS confirmed,
               SUM(status = 'requested') AS requested
        FROM appointments
        WHERE scheduled_time >= ?
          AND scheduled_time < ?
        GROUP BY practitioner_id
        """,
        (timestamp(week_start), timestamp(next_week))
    ).fetchall()


def count_patients_with_mood_score(connection, score, start, end):
    return connection.execute(
        """
        SELECT COUNT(DISTINCT m.patient_id) AS total
        FROM mood_entries AS m
        JOIN users AS u ON u.user_id = m.patient_id
        WHERE u.role = 'patient'
          AND u.account_status = 'active'
          AND m.score = ?
          AND m.created_at > ?
          AND m.created_at <= ?
        """,
        (score, timestamp(start), timestamp(end))
    ).fetchone()["total"]


def count_alerts_created(connection, start, end):
    return connection.execute(
        """
        SELECT COUNT(*) AS total
        FROM suicide_warning_alerts
        WHERE created_at > ?
          AND created_at <= ?
        """,
        (timestamp(start), timestamp(end))
    ).fetchone()["total"]


def get_resolved_alert_stats(connection, start, end):
    rows = connection.execute(
        """
        SELECT created_at, resolved_at
        FROM suicide_warning_alerts
        WHERE status = 'resolved'
          AND resolved_at > ?
          AND resolved_at <= ?
        """,
        (timestamp(start), timestamp(end))
    ).fetchall()

    total_hours = 0
    for row in rows:
        created = datetime.fromisoformat(row["created_at"])
        resolved = datetime.fromisoformat(row["resolved_at"])
        total_hours += (resolved - created).total_seconds() / 3600

    average_hours = None
    if rows:
        average_hours = total_hours / len(rows)

    return {"total": len(rows), "average_hours": average_hours}


def get_active_patient_mood_entries(connection, start, end):
    return connection.execute(
        """
        SELECT m.patient_id, m.score, m.created_at,
               u.gender, u.date_of_birth
        FROM mood_entries AS m
        JOIN users AS u ON u.user_id = m.patient_id
        WHERE u.role = 'patient'
          AND u.account_status = 'active'
          AND m.created_at > ?
          AND m.created_at <= ?
        ORDER BY m.patient_id, m.created_at
        """,
        (timestamp(start), timestamp(end))
    ).fetchall()


# A3 - Get the details that the Admin can edit, to show the old value

def get_user_details(connection, user_id):
    return connection.execute(
        """
        SELECT u.name, u.email, p.emergency_contact_email,
               u.gender, u.date_of_birth
        FROM users AS u
        LEFT JOIN patient_profiles AS p
            ON u.user_id = p.patient_id
        WHERE u.user_id = ?
        """,
        (user_id,)
    ).fetchone()
 