# after login -- the menu should appear
import sqlite3
import datetime
from patient_booking_appointment import user_confirmation

DATABASE_PATH = "therapy_link.db"

connection = sqlite3.connect(DATABASE_PATH)
cursor = connection.cursor()


def mhwp_menu(connection: sqlite3.Connection, user: sqlite3.Row) -> None:
    practitioner = mhwp(user["user_id"], connection)

    while True:
        print(
            "\n================================\n"
            "          MHWP MENU\n"
            "================================\n\n"
            "1. Show calendar\n"
            "2. Show patients' mood\n"
            "3. Add to a patient record\n"
            "4. Log out\n"
        )
        choice = input("Choose an option (1-4): ").strip()

        match choice:

            case "1":
                try:
                    practitioner.calendar_flow()
                except TypeError:
                    print("There is a type error, expecting tuple. Contact DB administraror")
                except Exception as e:
                    print(f"an error occured: {e}")

            case "2":
                practitioner.patient_dashboard()

            case "3":
                practitioner.patient_record_flow()

            case "4":
                print("You have been logged out.")
                return

            case _:
                print("please print a number between 1-4: \n")



class mhwp:

    connection = sqlite3.connect(DATABASE_PATH)
    cursor = connection.cursor()


    def __init__(self, practitioner_id, connection):
        self.practitioner_id = practitioner_id
        self.connection = connection

    def patient_dashboard(self):
        print("Here is your patient dashboard:\n")

        connection = sqlite3.connect(DATABASE_PATH)
        cursor = connection.cursor()

        dashboard_detail = cursor.execute('''
            SELECT pp.patient_id,
            u.name as patient_name,
            me.comment,
            me.score,
            me.created_at
            FROM patient_profiles AS pp
            JOIN users AS u
                ON u.user_id = pp.patient_id
            LEFT JOIN mood_entries AS me
                ON me.patient_id = pp.patient_id
            WHERE pp.assigned_practitioner_id = ?
            ORDER BY
                u.name,
                pp.patient_id,
                datetime(me.created_at),
                me.mood_entry_id;''',
            (self.practitioner_id,)
        )

        print("================================\n"
             "        PATIENT DASHBOARD\n"
             "================================\n"
             "Mood Scale: 1 = best, 6 = worst"

        )



        #SHOWING DA PATIENTS



        rows = cursor.fetchall()
        for row in rows:
            patient_id, patient_name, comment, score, created_at = row

            print(
                "\n==========================================="
                f"\nPatient: {patient_name}"
                f"\nMood: {score}/6"
                f"\nComment: {comment}"
                f"\nDate: {created_at}"
                "\n===========================================\n"

            )
        self.b_for_return()



        cursor.close()
        connection.close()
#
#     def calendar_show(self):
#         connection = sqlite3.connect(DATABASE_PATH)
#         cursor = connection.cursor()


    def get_upcoming_appointments(self):
        # connection = sqlite3.connect(DATABASE_PATH)
        # cursor = connection.cursor()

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
        #Cancel one of the patient's own appointments and write an email to the patient and the MHWP.
        #Returns True if it was cancelled, False if there was nothing to cancel
        #THIS SECTION WOULD NEED TO BE COORDINATED WITH THE MHWP GROUP --> We need to make sure that the cancelled ones are shown as free slots.
        # + Need to check that when a practioner makes a change to the status (i.e confirms it) it shows up correctly under Booking Summary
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
            appointment = connection.execute(
                "SELECT patient_id, scheduled_time FROM appointments WHERE appointment_id = ?",
                (appointment_id,),
            ).fetchone()
            when = datetime.datetime.fromisoformat(appointment["scheduled_time"])
            sent_at = datetime.datetime.now().isoformat(timespec="seconds")
            for user_id in (appointment["patient_id"], self.practitioner_id):
                user = connection.execute(
                    "SELECT email FROM users WHERE user_id = ?", (user_id,)
                ).fetchone()
                connection.execute(
                    """
                    INSERT INTO emails (to_user_id, to_address, subject, body, sent_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (user_id, user["email"], "Appointment cancelled",
                    f"The appointment on {when:%A %d %B} at {when:%H:%M} has been cancelled.",
                    sent_at),
                )
        return True

    def confirm_appointment(self, appointment_id):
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
            appointment = connection.execute(
                "SELECT patient_id, scheduled_time FROM appointments WHERE appointment_id = ?",
                (appointment_id,),
            ).fetchone()
            when = datetime.datetime.fromisoformat(appointment["scheduled_time"])
            sent_at = datetime.datetime.now().isoformat(timespec="seconds")
            for user_id in (appointment["patient_id"], self.practitioner_id):
                user = connection.execute(
                    "SELECT email FROM users WHERE user_id = ?", (user_id,)
                ).fetchone()
                connection.execute(
                    """
                    INSERT INTO emails (to_user_id, to_address, subject, body, sent_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (user_id, user["email"], "Appointment cancelled",
                    f"The appointment on {when:%A %d %B} at {when:%H:%M} has been cancelled.",
                    sent_at),
                )
        return True



    def calendar_flow(self):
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

            print("\nYour upcoming appointments:")
            numbered = {}
            for number, row in enumerate(appointments, start=1):
                when = datetime.datetime.fromisoformat(row["scheduled_time"])
                print(
                    f"  {number}. {when:%a %d %B at %H:%M} "
                    f"with {row['patient_name']} - {row['status']}"
                )
                numbered[str(number)] = row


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

    def add_condition(self, patient_id, condition_id):
        """Add a condition to an assigned patient's record.
        Returns True if it was added, False if it was a duplicate or not allowed."""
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
                print(f"Please enter a number between 1 and {len(numbered)}, or press B to go back.")
                continue

            condition = numbered[choice]
            if condition["condition_id"] in already_recorded:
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

    def add_note_flow(self, patient_id, patient_name):
        print(f"\nWrite a note for {patient_name}'s record (max {self.MAX_NOTE_LENGTH} characters).")
        print("Enter 'b' to go back without saving.\n")

        while True:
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
            print(f"Note saved at {when:%d %b %Y %H:%M:%S}.")
            return


    def patient_record_flow(self):
        while True:
            patients = self.get_assigned_patients()
            if not patients:
                print("\nYou have no assigned patients.")
                self.b_for_return()
                return

            print("\nYour patients:")
            numbered = {}
            for number, row in enumerate(patients, start=1):
                print(f"  {number}. {row['patient_name']}")
                numbered[str(number)] = row

            choice = input("Enter a patient number or B to go back: ").strip().lower()
            if choice in ("b", "back"):
                return
            if choice not in numbered:
                print(f"Please enter a number between 1 and {len(numbered)}, or press B to go back.")
                continue

            patient_id = numbered[choice]["patient_id"]
            patient_name = numbered[choice]["patient_name"]

            while True:
                self.show_patient_record(patient_id, patient_name)
                print(
                    "\n1. Add a condition\n"
                    "2. Remove a condition\n"
                    "3. Add a note\n"
                    "b. Back to patient list\n"
                )
                action = input("Choose an option (1, 2, 3, b): ").strip().lower()

                if action == "1":
                    self.add_condition_flow(patient_id, patient_name)
                elif action == "2":
                    self.remove_condition_flow(patient_id, patient_name)
                elif action == "3":
                    self.add_note_flow(patient_id, patient_name)
                elif action in ("b", "back"):
                    break
                else:
                    print("Please enter 1, 2, 3 or b.")






    #
    #         choice = input("Enter a number to cancel that appointment, or B to go back: ").strip()
    #         if choice.lower() in ('b', 'back'):
    #             return
    #         if not (choice.isdigit() and int(choice) in numbered):
    #             print(f"Please enter a number between 1 and {len(numbered)}, or B.")
    #             continue
    #
    #         if not user_confirmation("Cancel this appointment?"):
    #             print("Nothing was cancelled.")
    #             continue
    #         if cancel_appointment(connection, numbered[int(choice)], patient_id):
    #             print("Your appointment has been cancelled. A confirmation email has been sent.")
    #         else:
    #             print("That appointment could not be cancelled.")

    cursor.close()
    connection.close()
