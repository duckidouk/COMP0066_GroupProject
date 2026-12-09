import sqlite3
import datetime
import plotext as plt
import os
from utils import display_table, show_paged_list
from patient_booking_appointment import user_confirmation
from sending_emails import send_out_email
from patient_booking_appointment import show_month
from suicide_warning import (
    acknowledge_suicide_warning_alert,
    resolve_suicide_warning_alert,
)
from patient_view_emails import email_list
from resource_search import (
    add_practitioner_recommendation,
    get_resources_for_recommendation,
    select_resource,
)
DATABASE_PATH = "therapy_link.db"

connection = sqlite3.connect(DATABASE_PATH)
cursor = connection.cursor()


def mhwp_menu(connection: sqlite3.Connection, user: sqlite3.Row) -> None:
    os.system('clear')
    practitioner = mhwp(user["user_id"], connection)


    while True:
        os.system('clear')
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
        choice = input("Choose an option (1-4), or B to logout: \n").strip()

        match choice:

            case "1":
                os.system('clear')
                try:
                    practitioner.calendar_flow()
                except TypeError:
                    print("There is a type error, expecting tuple. Contact DB administraror. \n")
                except Exception as e:
                    print(f"an error occured: {e} \n")

            case "2":
                os.system('clear')
                try:
                    practitioner.patient_dashboard()
                except Exception as e:
                    print(f"an error occured: {e} \n")

            case "3":
                os.system('clear')
                practitioner.suicide_alert_menu()

            case "4":
                os.system('clear')
                practitioner.getemails()

            case "b":
                os.system('clear')
                try:
                    print("You have been logged out. \n")
                    return
                except Exception as e:
                    print(f"Error: {e}")

            case _:
                print("please print a number between 1-5: \n")



class mhwp:

    connection = sqlite3.connect(DATABASE_PATH)
    cursor = connection.cursor()


    def __init__(self, practitioner_id, connection):
        self.practitioner_id = practitioner_id
        self.connection = connection

    def suicide_alert_menu(self, patient_id=None):
        if patient_id is not None and not self.is_my_patient(patient_id):
            print("This patient is not assigned to you.")
            self.b_for_return()
            return

        while True:
            alerts = self.connection.execute(
                """
                SELECT swa.alert_id, u.name AS patient_name, swa.created_at,
                       swa.acknowledged_at,
                       CASE WHEN swa.mood_entry_id IS NOT NULL
                            THEN 'mood' ELSE 'journal' END AS entry_type,
                       COALESCE(me.comment, je.content) AS entry_content
                FROM suicide_warning_alerts AS swa
                JOIN users AS u ON u.user_id = swa.patient_id
                LEFT JOIN mood_entries AS me
                    ON me.mood_entry_id = swa.mood_entry_id
                LEFT JOIN journal_entries AS je
                    ON je.journal_entry_id = swa.journal_entry_id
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

            for number, alert in enumerate(alerts, start=1):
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

            if not choice.isdigit() or not 1 <= int(choice) <= len(alerts):
                print("Please choose a listed alert or press B to return.")
                continue

            alert = alerts[int(choice) - 1]
            with self.connection:
                acknowledge_suicide_warning_alert(
                    self.connection,
                    alert["alert_id"],
                    self.practitioner_id,
                )
            print(
                f"\nPatient: {alert['patient_name']}\n"
                f"Entry type: {alert['entry_type']}\n"
                f"Recorded: {alert['created_at']}\n"
                f"Entry: {alert['entry_content']}\n"
            )
            action = input(
                "Enter R to resolve this alert, or B to return: "
            ).strip().lower()
            if action == "b":
                continue
            if action != "r":
                print("Please enter R or B.")
                continue

            while True:
                resolution_note = input(
                    "Resolution note (required; enter B to cancel): "
                ).strip().lower()
                if resolution_note == "b":
                    break
                if resolution_note:
                    break
                print("A resolution note is required.")

            if resolution_note == "b":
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

    def patient_dashboard(self):
        while True:
            os.system('clear')
            patients = self.get_patient_dashboard_rows()

            print(
                "\n================================\n"
                "      PATIENT DASHBOARD\n"
                "================================\n")

            if not patients:
                print("You have no assigned patients.")
                self.b_for_return()
                return

            numbered = {}
            table_rows = []

            for number, patient in enumerate(patients, start=1):
                numbered[str(number)] = patient

                next_appointment = patient["next_appointment"]
                if next_appointment:
                    next_appointment = datetime.datetime.fromisoformat(
                        next_appointment
                    ).strftime("%Y-%m-%d %H:%M")

                condition_names = (
                    patient["conditions"].split(", ")
                    if patient["conditions"]
                    else []
                )
                condition_text = ", ".join(condition_names[:2])
                if len(condition_names) > 2:
                    condition_text += ", ..."
                condition_text = condition_text or "-"

                table_rows.append(
                    (
                        number,
                        patient["patient_name"],
                        patient["date_of_birth"],
                        patient["gender"].replace("_", " ").title(),
                        patient["most_recent_mood_score"]
                        if patient["most_recent_mood_score"] is not None
                        else "-",
                        patient["avg_mood_score_14d"]
                        if patient["avg_mood_score_14d"] is not None
                        else "-",
                        condition_text,
                        next_appointment or "-",
                        "Y" if patient["has_open_suicide_alert"] else "",
                    )
                )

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

            choice = input(
                "\nEnter a patient number or B to go back: "
            ).strip().lower()

            if choice == "b":
                os.system('clear')
                return

            if choice not in numbered:
                print("Please enter a valid patient number.")
                input("Press Enter to continue: ")
                continue

            patient = numbered[choice]

            #CALLING patient options dashboard
            self.patient_options(patient)




    def patient_options(self, patient):

        while True:
            os.system('clear')
            open_alert_count = self.get_open_suicide_alert_count(
                patient["patient_id"]
            )

            print("\n=================================")
            print(f"     Patient Name: {patient["patient_name"]}")
            print("=================================\n")

            if open_alert_count:
                print(
                    f"URGENT: {open_alert_count} open suicide alert(s). "
                    "Select 7 to review and resolve them.\n"
                )

            print(
                "1. Open patient's journal.\n"
                "2. Look at patient's Mood entries. \n"
                "3. Add a condition. \n"
                "4. View and Remove a condition. \n"
                "5. Add a note. \n"
                "6. Recommend a resource. \n"
                "7. Suicide alerts. \n"
            )

            choice = input("Choose an option (1-7), or B to return: \n").strip().lower()

            match choice:

                case "1":
                    os.system('clear')
                    try:
                        self.show_patient_journal(
                            patient["patient_id"],
                            patient["patient_name"]
                        )
                    except Exception as e:
                        print(f"an error occured: {e} \n")
                        self.b_for_return()

                case "2":
                    os.system('clear')
                    try:
                        self.show_patient_moods(
                            patient["patient_id"],
                            patient["patient_name"]
                        )
                    except Exception as e:
                        print(f"an error occured: {e} \n")

                case "3":
                    os.system('clear')
                    try:
                        self.add_condition_flow(
                            patient["patient_id"],
                            patient["patient_name"]
                        )
                    except Exception as e:
                        print(f"an error occured: {e} \n")

                case "4":
                    os.system('clear')
                    try:
                        self.remove_condition_flow(
                            patient["patient_id"],
                            patient["patient_name"]
                        )
                    except Exception as e:
                        print(f"an error occured: {e} \n")


                case "5":
                    os.system('clear')
                    try:
                        self.add_note_flow(
                            patient["patient_id"],
                            patient["patient_name"]
                        )
                    except Exception as e:
                        print(f"Error: {e}")
                case "6":
                    self.recommend_resource_flow(
                        patient["patient_id"],
                        patient["patient_name"],
                    )
                case "7":
                    os.system('clear')
                    self.suicide_alert_menu(patient["patient_id"])
                case "b":
                    break
                case _:
                    print("please print a number between 1-7: \n")
            # self.show_patient_moods(
            #     patient["patient_id"],
            #     patient["patient_name"]
            # )

    def show_patient_moods(self, patient_id, patient_name):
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

        while True:
            os.system('clear')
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
        os.system('clear')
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
            (self.practitioner_id,patient_id,start_date.isoformat(),today.isoformat(),
            )
        ).fetchall()

        if not rows:
            print("\nNo mood entries in the past 30 days.")
            self.b_for_return()
            return

        # plotext positioning
        days = [(datetime.date.fromisoformat(row["day"]) - start_date).days
            for row in rows]

        scores = []

        for row in rows:
            scores.append(row["score"])

        print(f"\nLatest mood: {scores[-1]}/6 ({rows[-1]['day']})")
        print(f"Average recorded mood: {sum(scores) / len(scores):.1f}/6")
        print(f"Entries recorded: {len(scores)}\n")

        fig = plt.figure
        fig.clear()
        fig.plot_size(80, 20)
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
        markers = []


        markers = [
            plt.marker("●", pixel=mood_colours[score])
            for score in scores
        ]



        fig.draw(fig.signal(days, scores, marker=markers))
        # markers.append(plt.marker("●", pixel=color))

        # Dots
        fig.draw(fig.signal(days, scores, marker=markers))

        # seperator for weeks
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

        print("\n1 = Excellent | 6 = Very low")
        print("Red = worse | Green = better | Grey = unchanged or first entry")
        print("Colours compare with the previous recorded entry.")
        print("Days without an entry are left blank.")
        print("Press B to return to the mood table.")
        self.b_for_return()



    def get_upcoming_appointments(self):


        """The practitioner future appointments, earliest first as a list of Rows."""
        return self.connection.execute(
            """
            SELECT a.appointment_id, a.scheduled_time, a.status,
            u.name AS patient_name
            FROM appointments as a
            JOIN users as u on u.user_id = a.patient_id
            WHERE a.practitioner_id = ? AND a.scheduled_time >= ?
            ORDER BY a.scheduled_time
            """,
            (self.practitioner_id, datetime.datetime.now().isoformat(timespec="seconds")),
        ).fetchall()

        # cursor.close()
        # connection.close()
    def b_for_return(self):

        while True:
           choice = input("Press b to return: ").strip().lower()

           if choice == 'b':
               return
           else:
               print('Please press b to return: ')
               continue
    def cancel_appointment(self, appointment_id):
        connection = self.connection
        with connection:
            cursor = connection.execute(
                """
                UPDATE appointments SET status = 'cancelled'
                WHERE appointment_id = ? AND practitioner_id = ? AND status != 'cancelled'
                """,
                (appointment_id, self.practitioner_id),
            )
            if cursor.rowcount == 0:
                return False
        return True

    def confirm_appointment(self, appointment_id):
        os.system('clear')
        connection = self.connection

        with connection:
            cursor = connection.execute(
                """
                UPDATE appointments SET status = 'confirmed'
                WHERE appointment_id = ? AND practitioner_id = ? AND status != 'confirmed'
                """,
                (appointment_id, self.practitioner_id),
            )
            if cursor.rowcount == 0:
                return False
        return True



    def calendar_flow(self):
        os.system('clear')
        actions_for_status = {
            "requested": {"1":"confirm", "2":"cancel", "b":"back"},
            "confirmed": {"2":"cancel", "b":"back"},
            "cancelled": {"b": "back"},
        }

        while True:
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
                send_out_email(self.connection, appointment_id, 'confirmation')
            else:
                updated = self.cancel_appointment(appointment_id)
                new_status = "cancelled"
                send_out_email(self.connection, appointment_id, 'cancellation')

            if updated:
                print(f"Appointment {new_status}.")
            else:
                print("This booking could not be updated.")





    # Adding to a patient record

    MAX_NOTE_LENGTH = 69420

    def get_assigned_patients(self):
        """Patients allocated to this MHWP, A-Z, as a list of Rows."""
        return self.connection.execute(
            """
            SELECT u.user_id AS patient_id, u.name AS patient_name
            FROM patient_profiles AS pp
            JOIN users AS u ON u.user_id = pp.patient_id
            WHERE pp.assigned_practitioner_id = ?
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
                      AND datetime(me.created_at) >= datetime('now', '-14 days')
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
                      AND datetime(a.scheduled_time) > datetime('now')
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
            SELECT 1 FROM patient_profiles
            WHERE patient_id = ? AND assigned_practitioner_id = ?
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
        """Add a condition to an assigned patient's record.
        Returns True if it was added, False if it was a duplicate or not allowed."""
        os.system('clear')

        if not self.is_my_patient(patient_id):
            return False
        try:
            with self.connection:
                self.connection.execute(
                    """
                    INSERT INTO patient_conditions (patient_id, condition_id, practitioner_id)
                    VALUES (?, ?, ?)
                    """,
                    (patient_id, condition_id, self.practitioner_id),
                )
        # The primary key (patient_id, condition_id) rejects duplicates,
        # so this is the second guard behind the check in the menu.
        except sqlite3.IntegrityError:
            return False
        return True

    def remove_condition(self, patient_id, condition_id):
        os.system('clear')
        if not self.is_my_patient(patient_id):
            return False

        with self.connection:
            cursor = self.connection.execute(
                """
                DELETE FROM patient_conditions
                WHERE patient_id = ? and condition_id = ?
                """,
                (patient_id, condition_id),
            )
        return cursor.rowcount > 0

    def add_note(self, patient_id, content):
        """Add a note to an assigned patient's record. The timestamp and the
        author are set here, never typed by the user.
        Returns the timestamp if it was saved, None if not allowed."""
        os.system('clear')

        if not self.is_my_patient(patient_id):
            return None
        created_at = datetime.datetime.now().isoformat(timespec="seconds")
        with self.connection:
            self.connection.execute(
                """
                INSERT INTO patient_notes (patient_id, practitioner_id, content, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (patient_id, self.practitioner_id, content, created_at),
            )
        return created_at

    def show_patient_record(self, patient_id, patient_name):
        os.system('clear')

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
        conditions = self.get_all_conditions()
        if not conditions:
            print("\nThe conditions list is empty. Contact the administrator.")
            return

        while True:
            # Re-read every time so a condition added a moment ago is marked.
            already_recorded = {row["condition_id"] for row in self.get_patient_conditions(patient_id)}
            if len(already_recorded) == len(conditions):
                os.system('clear')
                print(f"\n{patient_name} already has every condition on the list.")
                return

            print(f"\nChoose a condition to add to {patient_name}'s record:")
            numbered = {}
            for number, row in enumerate(conditions, start=1):
                marker = "  (already recorded)" if row["condition_id"] in already_recorded else ""
                print(f"  {number}. {row['name']}{marker}")
                numbered[str(number)] = row

            choice = input("Enter a condition number or B to go back: ").strip().lower()
            if choice in ("b", "back"):
                return
            if choice not in numbered:
                os.system('clear')
                print(f"Please enter a number between 1 and {len(numbered)}, or press B to go back.")
                continue

            condition = numbered[choice]
            if condition["condition_id"] in already_recorded:
                os.system('clear')
                print(f"{condition['name']} is already on {patient_name}'s record. Please choose another.")
                continue

            if not user_confirmation(f"Add {condition['name']} to {patient_name}'s record"):
                print("No change made.")
                continue

            if self.add_condition(patient_id, condition["condition_id"]):
                print(f"{condition['name']} added to {patient_name}'s record.")
            else:
                print(f"{condition['name']} could not be added (it may already be recorded).")
            return

    def remove_condition_flow(self, patient_id, patient_name):
        conditions = self.get_patient_conditions(patient_id)

        if not conditions:
            print(f"\n {patient_name} has no conditions to remove. \n")
            return

        while True:

            print(f"Choose a condition to remove from {patient_name}'s record: ")

            numbered = {}
            for number, row in enumerate(conditions, start=1):

                print(f"  {number}. {row['name']}")
                numbered[str(number)] = row

            choice = input(f"Enter a the condition you wish to remove between 1 and {len(numbered)} or B to go back: ").strip().lower()
            if choice in ("b", "back"):
                return
            if choice not in numbered:
                print(f"Please enter a number between 1 and {len(numbered)}, or press B to go back.")
                continue

            condition = numbered[choice]

            if not user_confirmation(f"Remove {condition['name']} from {patient_name}'s record"):
                print("No change made.")
                continue

            if self.remove_condition(patient_id, condition["condition_id"]):
                print(f"{condition['name']} removed from {patient_name}'s record.")
            else:
                print(f"{condition['name']} could not be removed.")
            return

    def show_patient_notes(self, patient_id, patient_name):
        os.system('clear')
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


        self.show_patient_notes(patient_id, patient_name)

        print(f"\nWrite a note for {patient_name}'s record (max {self.MAX_NOTE_LENGTH} characters).")
        print("Enter 'b' to go back without saving.\n")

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
                return
            when = datetime.datetime.fromisoformat(created_at)
            self.show_patient_notes(patient_id, patient_name)
            print(f"Note saved at {when:%d %b %Y %H:%M:%S}.")

        # self.b_for_return()

    def recommend_resource_flow(self, patient_id, patient_name):
        try:
            is_assigned = self.is_my_patient(patient_id)
            resources = get_resources_for_recommendation(self.connection)
        except sqlite3.Error as error:
            print(f"\nCould not load resources because of a database error: {error}")
            self.b_for_return()
            return

        if not is_assigned:
            print("This patient is not assigned to you.")
            self.b_for_return()
            return

        if not resources:
            print("\nThere are no resources available to recommend.")
            self.b_for_return()
            return

        selected_resource = select_resource(resources)
        if selected_resource is None:
            return
        resource_id, resource_name, resource_url = selected_resource

        print(f"\nSelected resource: {resource_name}\n{resource_url}")
        if not user_confirmation(f"Recommend {resource_name} to {patient_name}"):
            print("No recommendation made.")
            self.b_for_return()
            return

        try:
            saved = add_practitioner_recommendation(
                self.connection,
                patient_id,
                self.practitioner_id,
                resource_id,
            )
            still_assigned = self.is_my_patient(patient_id) if not saved else True
        except sqlite3.Error as error:
            print(f"\nCould not save the recommendation because of a database error: {error}")
            self.b_for_return()
            return

        if saved:
            print(f"\n{resource_name} was recommended to {patient_name}.")
        elif not still_assigned:
            print("\nThe recommendation was not saved because this patient is no longer assigned to you.")
        else:
            print(f"\n{resource_name} has already been recommended to {patient_name}.")
        self.b_for_return()



    # def patient_record_flow(self):
    #     os.system('clear')
    #     while True:
    #         patients = self.get_assigned_patients()
    #         if not patients:
    #             print("\nYou have no assigned patients.")
    #             self.b_for_return()
    #             return

    #         print("\nYour patients:")
    #         numbered = {}
    #         for number, row in enumerate(patients, start=1):
    #             print(f"  {number}. {row['patient_name']}")
    #             numbered[str(number)] = row

    #         choice = input("Enter a patient number or B to go back: ").strip().lower()
    #         if choice in ("b", "back"):
    #             return
    #         if choice not in numbered:
    #             print(f"Please enter a number between 1 and {len(numbered)}, or press B to go back.")
    #             continue

    #         patient_id = numbered[choice]["patient_id"]
    #         patient_name = numbered[choice]["patient_name"]

    #         while True:
    #             os.system('clear')

    #             self.show_patient_record(patient_id, patient_name)
    #             print(
    #                 "\n1. Add a condition\n"
    #                 "2. Remove a condition\n"
    #                 "3. Add a note\n"
    #                 "b. Back to patient list\n"
    #             )
    #             action = input("Choose an option (1, 2, 3, b): ").strip().lower()

    #             if action == "1":
    #                 self.add_condition_flow(patient_id, patient_name)
    #             elif action == "2":
    #                 self.remove_condition_flow(patient_id, patient_name)
    #             elif action == "3":
    #                 self.add_note_flow(patient_id, patient_name)
    #             elif action in ("b", "back"):
    #                 os.system('clear')
    #                 break
    #             else:
    #                 print("Please enter 1, 2, 3 or b.")



    def show_patient_journal(self, patient_id, patient_name):
        os.system('clear')
        if not self.is_my_patient(patient_id):
            print("This patient is not assigned to you.")
            self.b_for_return()
            return

        def load_rows():
            return self.connection.execute(
                """
                SELECT content, created_at
                FROM journal_entries
                WHERE patient_id = ?
                ORDER BY datetime(created_at) DESC, journal_entry_id DESC
                """,
                (patient_id,)
            ).fetchall()

        if not load_rows():
            print(f"\n{patient_name} has no journal entries.")
            self.b_for_return()


        def show_row(number, row):
            date = datetime.datetime.fromisoformat(row[1])
            date_text = date.strftime("%d %b %Y, %H:%M")
            preview = row[0].replace("\n", " ")[:45]
            return f"{number:<5}{date_text:<22}{preview}"

        def open_row(row):
            os.system('clear')
            print(row[0])  # Display the complete journal entry.
            input("\nPress Enter to return to the journal list...")
            return False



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
            search_hint="journal content"
       )

    def getemails(self):
        email = self.connection.execute(
            "SELECT 1 FROM emails WHERE to_user_id = ? LIMIT 1",
            (self.practitioner_id,)
        ).fetchone()

        if email is None:
            print("You have no emails.\n")
            input("Press Enter to return to the menu.")
            return

        return email_list(self.connection, self.practitioner_id)
