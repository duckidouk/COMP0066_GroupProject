

import datetime
import shutil
import sqlite3
import textwrap

import sending_emails
from patient_booking_appointment import show_month, user_confirmation
from resource_search import (
    add_practitioner_recommendation,
    get_resources_for_recommendation,
    select_resource,
)
from suicide_warning import acknowledge_suicide_warning_alert, resolve_suicide_warning_alert
from utils import clear_screen, display_table, show_paged_list


def mhwp_menu(connection: sqlite3.Connection, user: sqlite3.Row) -> None:
    """Run a practitioner's session using the connection opened by main."""
    practitioner = mhwp(user["user_id"], connection)

    while True:
        try:
            clear_screen()
            if not practitioner.is_active():
                print("Your account is no longer active. You have been logged out.")
                return

            open_alert_count = practitioner.get_open_suicide_alert_count()

            print(
                "\n================================\n"
                "          MHWP MENU\n"
                "================================\n\n"
            )

            if open_alert_count:
                print(
                    f"URGENT: {open_alert_count} suicide alert(s) are open. "
                    "Select menu item Suicide Alerts to view them.\n"
                )

            print(
                "1. Show calendar\n"
                "2. Patient Dashboard\n"
                "3. Suicide alerts\n"
                "4. View Email Logs\n"
                "b. Log out\n"
            )

            while True:
                choice = input("Choose an option (1-4), or B to log out: \n").strip().lower()
                if choice in ("1", "2", "3", "4", "b"):
                    break
                print("Please enter a number between 1 and 4, or press B to log out.\n")

            if not practitioner.is_active():
                continue

            clear_screen()
            match choice:
                case "1":
                    practitioner.calendar_flow()

                case "2":
                    practitioner.patient_dashboard()

                case "3":
                    practitioner.suicide_alert_menu()

                case "4":
                    practitioner.getemails()

                case "b":
                    print("You have been logged out. \n")
                    return

        except sqlite3.Error:
            print("The database could not complete that action. Please try again.")
            if input("Press Enter to retry or B to log out: ").strip().lower() == "b":
                return


class mhwp:
    """Access patient records and bookings for one signed-in practitioner."""

    MAX_NOTE_LENGTH = 69420
    MAX_RESOLUTION_LENGTH = 5000

    def __init__(self, practitioner_id, connection):
        self.practitioner_id = practitioner_id
        self.connection = connection

    def is_active(self):
        return self.connection.execute(
            """SELECT 1 FROM users
               WHERE user_id = ? AND role = 'practitioner' AND account_status = 'active'""",
            (self.practitioner_id,),
        ).fetchone() is not None

    @staticmethod
    def b_for_return():
        while True:
            choice = input("Press b to return: ").strip().lower()
            if choice == "b":
                return
            print("Please press b to return.")

    # Alerts
    def suicide_alert_menu(self, patient_id=None):
        if patient_id is not None and not self.is_my_patient(patient_id):
            print("This patient is not assigned to you.")
            self.b_for_return()
            return

        while self.is_active():
            alerts = self.connection.execute(
                """
                SELECT swa.alert_id, swa.patient_id, u.name AS patient_name, swa.created_at,
                       swa.acknowledged_at
                FROM suicide_warning_alerts AS swa
                JOIN users AS u ON u.user_id = swa.patient_id
                WHERE swa.recipient_practitioner_id = ?
                  AND swa.status = 'open'
                  AND (? IS NULL OR swa.patient_id = ?)
                ORDER BY datetime(swa.created_at), swa.alert_id
                """,
                (self.practitioner_id, patient_id, patient_id),
            ).fetchall()

            if patient_id is None:
                print("\nOpen suicide alerts")
            else:
                print("\nOpen suicide alerts for this patient")
            if not alerts:
                if patient_id is None:
                    print("There are no open suicide alerts assigned to you.")
                else:
                    print("There are no open suicide alerts for this patient.")
                self.b_for_return()
                return

            numbered = {}
            for number, alert in enumerate(alerts, start=1):
                numbered[str(number)] = alert
                seen_marker = " (seen)" if alert["acknowledged_at"] else ""
                print(
                    f"{number}. {alert['patient_name']} - "
                    f"{alert['created_at']}{seen_marker}"
                )

            choice = input(
                "\nChoose an alert number or B to return: "
            ).strip().lower()

            if choice == "b":
                return

            if choice not in numbered:
                print("Please choose a listed alert or press B to return.")
                continue

            alert = numbered[choice]
            # An admin may have reassigned this alert while the list was open.
            if not self.is_my_patient(alert["patient_id"]):
                print("This patient is no longer assigned to you.")
                continue
            with self.connection:
                acknowledge_suicide_warning_alert(
                    self.connection, alert["alert_id"], self.practitioner_id
                )
                current = self.connection.execute(
                    """
                    SELECT CASE WHEN a.mood_entry_id IS NULL THEN 'journal' ELSE 'mood' END
                               AS entry_type,
                           COALESCE(m.comment, j.content) AS entry_content
                    FROM suicide_warning_alerts AS a
                    LEFT JOIN mood_entries AS m ON m.mood_entry_id = a.mood_entry_id
                    LEFT JOIN journal_entries AS j ON j.journal_entry_id = a.journal_entry_id
                    WHERE a.alert_id = ? AND a.recipient_practitioner_id = ?
                      AND a.patient_id = ? AND a.status = 'open'
                    """,
                    (alert["alert_id"], self.practitioner_id, alert["patient_id"]),
                ).fetchone()
            if current is None:
                print("This alert is no longer open or assigned to you.")
                continue

            print(
                f"\nPatient: {alert['patient_name']}\n"
                f"Entry type: {current['entry_type']}\n"
                f"Recorded: {alert['created_at']}\n"
                f"Entry: {current['entry_content']}\n"
            )
            while True:
                action = input("Enter R to resolve this alert, or B to return: ").strip().lower()
                if action in ("r", "b"):
                    break
                print("Please enter R or B.")
            if action == "b":
                continue

            while True:
                resolution_note = input(
                    "Resolution note (required, enter B to cancel): "
                ).strip()
                if resolution_note.lower() == "b":
                    break
                if not resolution_note:
                    print("A resolution note is required.")
                elif len(resolution_note) > self.MAX_RESOLUTION_LENGTH:
                    print(f"Please use at most {self.MAX_RESOLUTION_LENGTH} characters.")
                else:
                    break
            if resolution_note.lower() == "b":
                continue

            with self.connection:
                resolved = resolve_suicide_warning_alert(
                    self.connection,
                    alert["alert_id"],
                    self.practitioner_id,
                    resolution_note,
                )

            if resolved:
                print(f"\nAlert for {alert['patient_name']} resolved.")
            else:
                print("\nThis alert is no longer open or assigned to you.")

    # Dashboard and patient navigation

    def patient_dashboard(self):
        while self.is_active():
            clear_screen()
            patients = self.get_patient_dashboard_rows()

            print(
                "\n================================\n"
                "      PATIENT DASHBOARD\n"
                "================================\n")

            if not patients:
                print("You have no assigned patients.")
                self.b_for_return()
                return

            width = shutil.get_terminal_size((80, 24)).columns
            numbered = {}
            table_rows = []

            for number, patient in enumerate(patients, start=1):
                numbered[str(number)] = patient

                appointment = patient["next_appointment"]
                when = appointment[:16].replace("T", " ") if appointment else "-"
                name = patient["patient_name"]
                dob = patient["date_of_birth"]
                gender = patient["gender"].replace("_", " ").title()
                recent = patient["most_recent_mood_score"] or "-"
                average = patient["avg_mood_score_14d"] or "-"
                conditions = patient["conditions"] or "-"
                alert = "Yes" if patient["has_open_suicide_alert"] else "-"
                if width >= 140:
                    table_rows.append((number, name, dob, gender, recent, average, conditions, when, alert))
                else:
                    # Keep all fields visible without splitting names or dates across columns.
                    for line in (
                        f"{number}. {name} | DOB {dob} | {gender}",
                        f"   Mood: {recent} | 14-day average: {average} | Open suicide alert: {alert}",
                        f"   Next confirmed appointment: {when}",
                        f"   Conditions: {conditions}",
                    ):
                        print(textwrap.fill(line, width=max(10, width), subsequent_indent="   "))
                    print()

            if table_rows:
                display_table(
                    (
                        "No.",
                        "Name",
                        "DOB",
                        "Gender",
                        "Recent Mood",
                        "Avg Mood (14d)",
                        "Conditions",
                        "Next Confirmed Appt",
                        "Outstanding Suicide Alert",
                    ),
                    table_rows,
                )

            while True:
                choice = input("Enter a patient number or B to go back: ").strip().lower()
                if choice == "b":
                    return
                if choice in numbered:
                    break
                print("Please enter a valid patient number.")

            patient = numbered[choice]

            # CALLING patient options dashboard
            self.patient_options(patient)

    def patient_options(self, patient):
        patient_id = patient["patient_id"]
        patient_name = patient["patient_name"]

        while True:
            clear_screen()
            if not self.is_my_patient(patient_id):
                print("This patient is no longer assigned to you.")
                self.b_for_return()
                return

            open_alert_count = self.get_open_suicide_alert_count(patient_id)

            print("\n=================================")
            print(f"     Patient Name: {patient_name}")
            print("=================================\n")

            if open_alert_count:
                print(
                    f"URGENT: {open_alert_count} open suicide alert(s). "
                    "Select 7 to review and resolve them.\n"
                )

            print(
                "1. Open patient's journal.\n"
                "2. Look at patient's Mood entries.\n"
                "3. Add a condition.\n"
                "4. View and Remove a condition.\n"
                "5. Add a note.\n"
                "6. Recommend a resource.\n"
                "7. Suicide alerts.\n"
            )

            while True:
                choice = input("Choose an option (1-7), or B to return: \n").strip().lower()
                if choice in ("1", "2", "3", "4", "5", "6", "7", "b"):
                    break
                print("Please enter a number between 1 and 7, or press B to return.\n")

            if not self.is_my_patient(patient_id):
                continue

            clear_screen()
            match choice:
                case "1":
                    self.show_patient_journal(patient_id, patient_name)

                case "2":
                    self.show_patient_moods(patient_id, patient_name)

                case "3":
                    self.add_condition_flow(patient_id, patient_name)

                case "4":
                    self.remove_condition_flow(patient_id, patient_name)

                case "5":
                    self.add_note_flow(patient_id, patient_name)

                case "6":
                    self.recommend_resource_flow(patient_id, patient_name)

                case "7":
                    self.suicide_alert_menu(patient_id)

                case "b":
                    break

    # Mood history
    def show_patient_moods(self, patient_id, patient_name):
        while self.is_my_patient(patient_id):
            rows = self.connection.execute(
                """
                SELECT me.comment, me.score, me.created_at
                FROM mood_entries AS me
                JOIN patient_profiles AS pp
                    ON pp.patient_id = me.patient_id
                WHERE pp.assigned_practitioner_id = ?
                    AND pp.patient_id = ?
                ORDER BY datetime(me.created_at) DESC, me.mood_entry_id DESC
                """,
                (self.practitioner_id, patient_id)
            ).fetchall()
            clear_screen()
            print(
                "\n================================\n"
                f"MOOD DASHBOARD: {patient_name}\n"
                "================================\n"
            )
            print("Mood Scale: 1 = best, 6 = worst\n")

            if not rows:
                print("\nThis patient has no mood entries yet.")
            else:
                table_rows = [
                    (
                        datetime.datetime.fromisoformat(row["created_at"]).strftime(
                            "%d %b, %I:%M %p"
                        ),
                        f"{row['score']}/6",
                        row["comment"] or "",
                    )
                    for row in rows
                ]
                display_table(("Date", "Mood", "Entry"), table_rows)

            while True:
                choice = input(
                    "\nPress N for the past 30 days chart, or B to return: "
                ).strip().lower()
                if choice in ("n", "b"):
                    break
                print("Please enter N or B.")

            if choice == "b":
                return
            self.show_patient_mood_chart(patient_id, patient_name)

    def show_patient_mood_chart(self, patient_id, patient_name):
        clear_screen()
        today = datetime.date.today()
        start_date = today - datetime.timedelta(days=29)

        rows = self.connection.execute(
            """
            SELECT date(me.created_at) AS day, me.score
            FROM mood_entries AS me
            JOIN patient_profiles AS pp
                ON pp.patient_id = me.patient_id
            WHERE pp.assigned_practitioner_id = ?
                AND me.patient_id = ?
                AND date(me.created_at) BETWEEN ? AND ?
            ORDER BY datetime(me.created_at), me.mood_entry_id
            """,
            (self.practitioner_id, patient_id, start_date.isoformat(), today.isoformat())
        ).fetchall()

        if not rows:
            print("\nNo mood entries in the past 30 days.")
            self.b_for_return()
            return

        # plotext positioning
        days = [
            (datetime.date.fromisoformat(row["day"]) - start_date).days
            for row in rows
        ]

        scores = []
        for row in rows:
            scores.append(row["score"])

        print(f"\nLatest mood: {scores[-1]}/6 ({rows[-1]['day']})")
        print(f"Average recorded mood: {sum(scores) / len(scores):.1f}/6")
        print(f"Entries recorded: {len(scores)}\n")

        # plotext 6.1.0 (https://pypi.org/project/plotext/) is optional here.
        try:
            import plotext as plt
        except ModuleNotFoundError:
            plt = None

        width = shutil.get_terminal_size((80, 24)).columns
        if plt is None or width < 70:
            print(f"{patient_name}: {start_date} to {today} (one column per day)")
            points = set(zip(days, scores))
            for score in range(6, 0, -1):
                line = "".join("*" if (day, score) in points else " " for day in range(30))
                print(f"{score} |{line}|")
            print("   " + "".join("^" if day % 7 == 0 else " " for day in range(30)))
            print("   ^ marks the start of each 7-day period.")
        else:
            self._plot_moods(plt, patient_name, start_date, days, scores, min(width, 80))
            print("Green = 1 or 2 | Grey = 3 | Red = 4, 5 or 6")

        print("1 = Excellent | 6 = Very low")
        print("Days without an entry are left blank.")
        while input("Press B to return to the mood table: ").strip().lower() != "b":
            print("Please press B to return.")

    @staticmethod
    def _plot_moods(plt, patient_name, start_date, days, scores, width):
        fig = plt.figure
        fig.clear()
        fig.plot_size(width, 20)
        fig.title(f"{patient_name}: mood over the past 30 days")

        # dot = recorded mood
        mood_colours = {
            1: (0, 200, 0),      # Green
            2: (90, 170, 90),    # Muted green
            3: (150, 150, 150),  # Grey
            4: (190, 130, 130),  # Muted red
            5: (220, 70, 70),    # Red
            6: (255, 0, 0),      # Bright red
        }

        markers = [
            plt.marker("●", pixel=mood_colours[score])
            for score in scores
        ]

        # Dots
        fig.draw(fig.signal(days, scores, marker=markers))

        # separator for weeks
        ticks = [0, 7, 14, 21, 28]
        labels = [
            (start_date + datetime.timedelta(days=day)).strftime("%d %b")
            for day in ticks
        ]

        fig.ruler("x").lim(0, 29).ticks(ticks, labels)
        fig.ruler("x").grid(
            style="dotted",
            pixel=plt.pixel(foreground=(110, 110, 110)),
        )
        fig.ruler("y").lim(1, 6).ticks([1, 2, 3, 4, 5, 6])
        fig.show()

    # Bookings

    def get_upcoming_appointments(self):
        """Return upcoming bookings in chronological order."""
        return self.connection.execute(
            """
            SELECT a.appointment_id, a.scheduled_time, a.status,
            u.name AS patient_name
            FROM appointments as a
            JOIN users as u on u.user_id = a.patient_id
            WHERE a.practitioner_id = ? AND a.scheduled_time > ?
            ORDER BY a.scheduled_time
            """,
            (self.practitioner_id, datetime.datetime.now().isoformat(timespec="seconds")),
        ).fetchall()

    def cancel_appointment(self, appointment_id):
        return self._change_booking(appointment_id, "cancelled")

    def confirm_appointment(self, appointment_id):
        return self._change_booking(appointment_id, "confirmed")

    def _change_booking(self, appointment_id, status):
        """Commit the booking and both inbox records together before attempting SMTP."""
        kind = {"confirmed": "confirmation", "cancelled": "cancellation"}[status]
        subject, ending = sending_emails.email_body[kind]
        now = datetime.datetime.now().isoformat(timespec="seconds")
        with self.connection:
            changed = self.connection.execute(
                """
                UPDATE appointments SET status = ?
                WHERE appointment_id = ? AND practitioner_id = ? AND scheduled_time > ?
                  AND (status = 'requested' OR (status = 'confirmed' AND ? = 'cancelled'))
                  AND EXISTS (
                      SELECT 1 FROM patient_profiles AS pp
                      JOIN users AS p ON p.user_id = pp.patient_id
                      JOIN users AS m ON m.user_id = pp.assigned_practitioner_id
                      WHERE pp.patient_id = appointments.patient_id
                        AND pp.assigned_practitioner_id = appointments.practitioner_id
                        AND p.account_status = 'active' AND m.account_status = 'active'
                  )
                """,
                (status, appointment_id, self.practitioner_id, now, status),
            )
            if changed.rowcount != 1:
                return False

            recipients = self.connection.execute(
                """SELECT u.user_id, u.name, u.email, a.scheduled_time
                   FROM appointments AS a
                   JOIN users AS u ON u.user_id IN (a.patient_id, a.practitioner_id)
                   WHERE a.appointment_id = ?""",
                (appointment_id,),
            ).fetchall()
            when = datetime.datetime.fromisoformat(recipients[0]["scheduled_time"])
            body = f"The appointment on {when:%A %d %B %Y} at {when:%H:%M} {ending}"
            self.connection.executemany(
                """INSERT INTO emails (to_user_id, to_address, subject, body, sent_at)
                   VALUES (?, ?, ?, ?, ?)""",
                [(r["user_id"], r["email"], subject, body, now) for r in recipients],
            )

        # The shared sender overrides every recipient when a test address is set.
        if sending_emails.TEST_TO_ADDRESS:
            print("Saved to both inboxes. External delivery skipped in test mode.")
        else:
            for recipient in recipients:
                message = f"Dear {recipient['name']},\n\n{body}\n\nSincerely,\nTherapyLink"
                if not sending_emails.send_real_email(recipient["email"], subject, message):
                    print(f"Saved to {recipient['name']}'s inbox. External email was not sent.")
        return True

    def calendar_flow(self):
        clear_screen()
        actions_for_status = {
            "requested": {"1": "confirm", "2": "cancel", "b": "back"},
            "confirmed": {"2": "cancel", "b": "back"},
            "cancelled": {"b": "back"},
        }

        while self.is_active():
            appointments = self.get_upcoming_appointments()
            if not appointments:
                print("\nYou have no upcoming appointments.")
                self.b_for_return()
                return

            today = datetime.date.today()
            last_day = today + datetime.timedelta(days=14)
            print("\n")
            show_month(self.connection, self.practitioner_id, None, today, last_day)

            groups = (
                ("Confirmed Bookings", [r for r in appointments if r["status"] == "confirmed"], True),
                ("Requested Bookings", [r for r in appointments if r["status"] == "requested"], True),
                ("Cancelled Bookings", [r for r in appointments if r["status"] == "cancelled"], False),
            )
            numbered = {}
            number = 1
            for title, group, can_act in groups:
                print(f"\n{title}:")
                if not group:
                    print("  None")
                for row in group:
                    when = datetime.datetime.fromisoformat(row["scheduled_time"])
                    if can_act:
                        print(f"  {number}. {when:%a %d %B at %H:%M} with {row['patient_name']}")
                        numbered[str(number)] = row
                        number += 1
                    else:
                        print(f"     {when:%a %d %B at %H:%M} with {row['patient_name']}")
            print()

            if not numbered:
                self.b_for_return()
                return

            while True:
                choice = input("Enter an appointment number or B to go back: ").strip().lower()
                if choice in ("b", "back"):
                    return
                if choice in numbered:
                    break
                print(f"Please enter a number between 1 and {len(numbered)}, or press B to go back.")

            appointment = numbered[choice]
            actions = actions_for_status[appointment["status"]]

            for key, label in actions.items():
                print(f"{key.upper()}. {label.capitalize()}")

            while True:
                choice = input(f"Choose an action ({', '.join(actions).upper()}): ").strip().lower()
                if choice in actions:
                    action = actions[choice]
                    break

                print("That action is unavailable for this booking.")

            if action == "back":
                continue

            if not user_confirmation(f"{action.capitalize()} this booking"):
                print("No change made.")
                continue

            appointment_id = appointment["appointment_id"]

            if action == "confirm":
                updated = self.confirm_appointment(appointment_id)
                new_status = "confirmed"
            else:
                updated = self.cancel_appointment(appointment_id)
                new_status = "cancelled"

            if updated:
                print(f"Appointment {new_status}.")
            else:
                print("This booking could not be updated.")

    # patient records

    def get_assigned_patients(self):
        """Patients allocated to this MHWP, A-Z, as a list of Rows."""
        return self.connection.execute(
            """
            SELECT u.user_id AS patient_id, u.name AS patient_name
            FROM patient_profiles AS pp
            JOIN users AS u ON u.user_id = pp.patient_id
            WHERE pp.assigned_practitioner_id = ?
              AND u.account_status = 'active'
            ORDER BY u.name, u.user_id
            """,
            (self.practitioner_id,),
        ).fetchall()

    def get_patient_dashboard_rows(self):
        """Return assigned patients and the summary fields shown on the dashboard."""
        return self.connection.execute(
            """
            SELECT
                u.user_id AS patient_id,
                u.name AS patient_name,
                u.date_of_birth,
                u.gender,
                (
                    SELECT me.score
                    FROM mood_entries AS me
                    WHERE me.patient_id = u.user_id
                    ORDER BY datetime(me.created_at) DESC, me.mood_entry_id DESC
                    LIMIT 1
                ) AS most_recent_mood_score,
                (
                    SELECT ROUND(AVG(me.score), 1)
                    FROM mood_entries AS me
                    WHERE me.patient_id = u.user_id
                      AND datetime(me.created_at) >= datetime('now', 'localtime', '-14 days')
                      AND datetime(me.created_at) <= datetime('now', 'localtime')
                ) AS avg_mood_score_14d,
                (
                    SELECT GROUP_CONCAT(condition_names.name, ', ')
                    FROM (
                        SELECT c.name
                        FROM patient_conditions AS pc
                        JOIN conditions AS c ON c.condition_id = pc.condition_id
                        WHERE pc.patient_id = u.user_id
                        ORDER BY c.name
                    ) AS condition_names
                ) AS conditions,
                (
                    SELECT MIN(a.scheduled_time)
                    FROM appointments AS a
                    WHERE a.patient_id = u.user_id
                      AND a.practitioner_id = ?
                      AND a.status = 'confirmed'
                      AND datetime(a.scheduled_time) > datetime('now', 'localtime')
                ) AS next_appointment,
                EXISTS (
                    SELECT 1
                    FROM suicide_warning_alerts AS swa
                    WHERE swa.patient_id = u.user_id
                      AND swa.recipient_practitioner_id = ?
                      AND swa.status = 'open'
                ) AS has_open_suicide_alert
            FROM patient_profiles AS pp
            JOIN users AS u ON u.user_id = pp.patient_id
            WHERE pp.assigned_practitioner_id = ?
              AND u.account_status = 'active'
            ORDER BY u.name, u.user_id
            """,
            (
                self.practitioner_id,
                self.practitioner_id,
                self.practitioner_id,
            ),
        ).fetchall()

    def is_my_patient(self, patient_id):
        """True only if the patient is allocated to this MHWP."""
        row = self.connection.execute(
            """
            SELECT 1 FROM patient_profiles AS pp
            JOIN users AS p ON p.user_id = pp.patient_id
            JOIN users AS m ON m.user_id = pp.assigned_practitioner_id
            WHERE pp.patient_id = ? AND pp.assigned_practitioner_id = ?
              AND p.account_status = 'active' AND m.account_status = 'active'
            """,
            (patient_id, self.practitioner_id),
        ).fetchone()
        return row is not None

    def get_open_suicide_alert_count(self, patient_id=None):
        """Count open alerts assigned to this MHWP, optionally for one patient."""
        return self.connection.execute(
            """
            SELECT COUNT(*)
            FROM suicide_warning_alerts
            WHERE recipient_practitioner_id = ?
              AND status = 'open'
              AND (? IS NULL OR patient_id = ?)
            """,
            (self.practitioner_id, patient_id, patient_id),
        ).fetchone()[0]

    def get_all_conditions(self):
        """The predefined list of conditions, A-Z."""
        return self.connection.execute(
            "SELECT condition_id, name, description FROM conditions ORDER BY name"
        ).fetchall()

    def get_patient_conditions(self, patient_id):
        """Conditions already on this patient's record, with who added them."""
        if not self.is_my_patient(patient_id):
            return []
        return self.connection.execute(
            """
            SELECT c.condition_id, c.name, u.name AS added_by
            FROM patient_conditions AS pc
            JOIN conditions AS c ON c.condition_id = pc.condition_id
            LEFT JOIN users AS u ON u.user_id = pc.practitioner_id
            WHERE pc.patient_id = ?
            ORDER BY c.name
            """,
            (patient_id,),
        ).fetchall()

    def get_patient_notes(self, patient_id):
        """Notes on this patient's record, newest first, with who wrote them."""
        if not self.is_my_patient(patient_id):
            return []
        return self.connection.execute(
            """
            SELECT pn.content, pn.created_at, u.name AS added_by
            FROM patient_notes AS pn
            LEFT JOIN users AS u ON u.user_id = pn.practitioner_id
            WHERE pn.patient_id = ?
            ORDER BY pn.created_at DESC, pn.note_id DESC
            """,
            (patient_id,),
        ).fetchall()

    def get_resolved_suicide_alerts(self, patient_id):
        """Resolved alerts for a patient, including their source and resolution."""
        if not self.is_my_patient(patient_id):
            return []
        return self.connection.execute(
            """
            SELECT swa.alert_id, swa.created_at, swa.resolved_at,
                   swa.resolution_note,
                   CASE WHEN swa.mood_entry_id IS NOT NULL
                        THEN 'mood' ELSE 'journal' END AS entry_type,
                   COALESCE(me.comment, je.content) AS entry_content
            FROM suicide_warning_alerts AS swa
            LEFT JOIN mood_entries AS me
                ON me.mood_entry_id = swa.mood_entry_id
            LEFT JOIN journal_entries AS je
                ON je.journal_entry_id = swa.journal_entry_id
            WHERE swa.patient_id = ?
              AND swa.status = 'resolved'
            ORDER BY datetime(swa.created_at) DESC, swa.alert_id DESC
            """,
            (patient_id,),
        ).fetchall()

    def add_condition(self, patient_id, condition_id):
        """Check current allocation as part of the write, even after a long prompt."""
        with self.connection:
            result = self.connection.execute(
                """
                INSERT INTO patient_conditions (patient_id, condition_id, practitioner_id)
                SELECT patient_id, ?, assigned_practitioner_id FROM patient_profiles
                WHERE patient_id = ? AND assigned_practitioner_id = ?
                  AND EXISTS (SELECT 1 FROM conditions WHERE condition_id = ?)
                ON CONFLICT (patient_id, condition_id) DO NOTHING
                """,
                (condition_id, patient_id, self.practitioner_id, condition_id),
            )
        return result.rowcount == 1

    def remove_condition(self, patient_id, condition_id):
        with self.connection:
            result = self.connection.execute(
                """DELETE FROM patient_conditions
                   WHERE patient_id = ? AND condition_id = ?
                     AND EXISTS (SELECT 1 FROM patient_profiles
                                 WHERE patient_id = ? AND assigned_practitioner_id = ?)""",
                (patient_id, condition_id, patient_id, self.practitioner_id),
            )
        return result.rowcount == 1

    def add_note(self, patient_id, content):
        """Return the timestamp if the assigned practitioner's note was saved."""
        content = content.strip()
        if len(content) > self.MAX_NOTE_LENGTH or not any(c.isalpha() for c in content):
            return None
        created_at = datetime.datetime.now().isoformat(timespec="seconds")
        with self.connection:
            result = self.connection.execute(
                """INSERT INTO patient_notes (patient_id, practitioner_id, content, created_at)
                   SELECT patient_id, assigned_practitioner_id, ?, ? FROM patient_profiles
                   WHERE patient_id = ? AND assigned_practitioner_id = ?""",
                (content, created_at, patient_id, self.practitioner_id),
            )
        return created_at if result.rowcount == 1 else None

    def show_patient_record(self, patient_id, patient_name):
        clear_screen()

        print(
            "\n================================\n"
            f"  PATIENT RECORD: {patient_name}\n"
            "================================"
        )

        print("\nConditions:")
        conditions = self.get_patient_conditions(patient_id)
        if not conditions:
            print("  None recorded.")
        for row in conditions:
            print(f"  - {row['name']} (added by {row['added_by'] or 'a former MHWP'})")

        print("\nNotes (newest first):")
        notes = self.get_patient_notes(patient_id)
        if not notes:
            print("  None recorded.")
        for row in notes:
            when = datetime.datetime.fromisoformat(row["created_at"])
            print(f"  [{when:%d %b %Y %H:%M}] {row['added_by'] or 'A former MHWP'}: {row['content']}")

    def add_condition_flow(self, patient_id, patient_name):
        self._condition_flow(patient_id, patient_name, adding=True)

    def remove_condition_flow(self, patient_id, patient_name):
        self._condition_flow(patient_id, patient_name, adding=False)

    def _condition_flow(self, patient_id, patient_name, adding):
        action = "Add" if adding else "Remove"
        while self.is_my_patient(patient_id):
            # Re-read every time so a condition added a moment ago is marked.
            existing = self.get_patient_conditions(patient_id)
            recorded = {row["condition_id"] for row in existing}
            conditions = self.get_all_conditions() if adding else existing
            if not conditions:
                print("No conditions are available.")
                self.b_for_return()
                return
            if adding and len(recorded) == len(conditions):
                print(f"{patient_name} already has every condition on the list.")
                self.b_for_return()
                return

            if adding:
                print(f"\nChoose a condition to add to {patient_name}'s record:")
            else:
                print(f"\nChoose a condition to remove from {patient_name}'s record:")

            numbered = {}
            for number, row in enumerate(conditions, start=1):
                numbered[str(number)] = row
                duplicate = adding and row["condition_id"] in recorded
                marker = " (already recorded)" if duplicate else ""
                print(f"  {number}. {row['name']}{marker}")

            choice = input("Enter a condition number or B to go back: ").strip().lower()
            if choice in ("b", "back"):
                return
            if choice not in numbered:
                print("Please choose a listed number or B.")
                continue
            condition = numbered[choice]
            condition_id = condition["condition_id"]
            if adding and condition_id in recorded:
                print(f"{condition['name']} is already on {patient_name}'s record. Please choose another.")
                continue
            direction = "to" if adding else "from"
            if not user_confirmation(f"{action} {condition['name']} {direction} {patient_name}'s record?"):
                print("No change made.")
                continue
            change = self.add_condition if adding else self.remove_condition
            if change(patient_id, condition_id):
                result = "added" if adding else "removed"
                print(f"{condition['name']} {result} {direction} {patient_name}'s record.")
            else:
                print("The record or assignment has changed. Please check the dashboard.")
            self.b_for_return()
            return

    def show_patient_notes(self, patient_id, patient_name):
        clear_screen()
        if not self.is_my_patient(patient_id):
            print("This patient is not assigned to you.")
            return

        print(f"\nNOTES: {patient_name} (newest at the bottom)\n")
        notes = self.get_patient_notes(patient_id)
        alerts = self.get_resolved_suicide_alerts(patient_id)
        entries = []
        for note in notes:
            when = datetime.datetime.fromisoformat(note["created_at"])
            author = note["added_by"] or "A former MHWP"
            entries.append((when, "note", note, author))

        for alert in alerts:
            sort_date = alert["resolved_at"] or alert["created_at"]
            when = datetime.datetime.fromisoformat(sort_date)
            entries.append((when, "alert", alert, None))

        entries.sort(key=lambda entry: entry[0])

        if not entries:
            print("No notes recorded yet.\n")
        for when, entry_type, item, author in entries:
            displayed_date = (
                "Resolution date unavailable"
                if entry_type == "alert" and not item["resolved_at"]
                else when.strftime("%d %b %Y, %H:%M")
            )
            print(f"\n[{displayed_date}]")
            if entry_type == "note":
                print(author)
                print(item["content"])
            else:
                print(f"Resolved suicide alert ({item['entry_type']} entry)")
                print(f"Entry: {item['entry_content'] or '(No entry text recorded)'}")
                print(f"Resolution note: {item['resolution_note'] or '(None)'}")
            print("--------------------------------")

    def add_note_flow(self, patient_id, patient_name):
        if not self.is_my_patient(patient_id):
            print("This patient is not assigned to you.")
            self.b_for_return()
            return

        self.show_patient_notes(patient_id, patient_name)

        print(f"\nWrite a note for {patient_name}'s record (max {self.MAX_NOTE_LENGTH} characters).")

        while True:
            print("Enter patient's note. Press B to return. \n")
            content = input("Note: ").strip()
            if content.lower() in ("b", "back"):
                return
            if not content:
                print("The note cannot be empty.")
                continue
            if not any(character.isalpha() for character in content):
                print("The note must contain some words.")
                continue
            if len(content) > self.MAX_NOTE_LENGTH:
                print(f"The note is {len(content)} characters long; the limit is {self.MAX_NOTE_LENGTH}.")
                continue

            created_at = self.add_note(patient_id, content)
            if created_at is None:
                print("The note could not be saved.")
                self.b_for_return()
                return
            when = datetime.datetime.fromisoformat(created_at)
            self.show_patient_notes(patient_id, patient_name)
            print(f"Note saved at {when:%d %b %Y %H:%M:%S}.")

    def recommend_resource_flow(self, patient_id, patient_name):
        if not self.is_my_patient(patient_id):
            print("This patient is not assigned to you.")
            self.b_for_return()
            return
        resources = get_resources_for_recommendation(self.connection)
        if not resources:
            print("There are no resources available.")
            self.b_for_return()
            return

        while True:
            try:
                selected_resource = select_resource(resources)
                break
            except ValueError:
                # The shared selector converts digit-like input such as ² with int().
                print("Please enter a valid resource number or B.")

        if selected_resource is None:
            return
        resource_id, resource_name, resource_url = selected_resource

        print(f"\nSelected resource: {resource_name}\n{resource_url}")
        if not user_confirmation(f"Recommend {resource_name} to {patient_name}"):
            print("No recommendation made.")
            self.b_for_return()
            return

        saved = add_practitioner_recommendation(
            self.connection, patient_id, self.practitioner_id, resource_id
        )
        if saved:
            print(f"{resource_name} was recommended to {patient_name}.")
        elif not self.is_my_patient(patient_id):
            print("The patient is no longer assigned to you.")
        else:
            print(f"{resource_name} has already been recommended to {patient_name}.")
        self.b_for_return()

    def show_patient_journal(self, patient_id, patient_name):
        clear_screen()
        if not self.is_my_patient(patient_id):
            print("This patient is not assigned to you.")
            self.b_for_return()
            return

        def load_rows():
            return self.connection.execute(
                """
                SELECT j.content, j.created_at
                FROM journal_entries AS j
                JOIN patient_profiles AS pp ON pp.patient_id = j.patient_id
                WHERE j.patient_id = ? AND pp.assigned_practitioner_id = ?
                ORDER BY datetime(j.created_at) DESC, j.journal_entry_id DESC
                """,
                (patient_id, self.practitioner_id),
            ).fetchall()

        if not load_rows():
            print(f"\n{patient_name} has no journal entries.")
            self.b_for_return()
            return

        def show_row(number, row):
            date = datetime.datetime.fromisoformat(row[1])
            date_text = date.strftime("%d %b %Y, %H:%M")
            preview = row[0].replace("\n", " ")[:45]
            return f"{number:<5}{date_text:<22}{preview}"

        def open_row(row):
            if not self.is_my_patient(patient_id):
                print("This patient is no longer assigned to you.")
                self.b_for_return()
                return True
            clear_screen()
            print(row[0])  # Display the complete journal entry.
            input("\nPress Enter to return to the journal list...")
            return False

        while self.is_my_patient(patient_id):
            try:
                show_paged_list(
                    load_items=load_rows,
                    screen_title=f"JOURNAL: {patient_name}",
                    column_titles=f"{'No':<5}{'Date':<22}{'Entry'}",
                    make_row_text=show_row,
                    open_item=open_row,
                    item_name="journal entry",
                    action_text="view",
                    back_to="patient options",
                    search_columns=(0,),
                    search_hint="journal content",
                )
                return
            except ValueError:
                input("Invalid journal or page number. Press Enter to try again.")

    def getemails(self):
        """Show recorded notifications without making claims about SMTP delivery."""
        messages = self.connection.execute(
            """SELECT subject, body, sent_at, to_address FROM emails
               WHERE to_user_id = ? ORDER BY sent_at DESC, email_id DESC""",
            (self.practitioner_id,),
        ).fetchall()
        if not messages:
            print("You have no emails.\n")
        for number, message in enumerate(messages, 1):
            when = datetime.datetime.fromisoformat(message["sent_at"])
            print(f"\n{number}. {message['subject']}")
            print(f"Recorded {when:%d %b %Y at %H:%M} for {message['to_address']}")
            print(message["body"])
        input("\nPress Enter to return to the practitioner menu.")
