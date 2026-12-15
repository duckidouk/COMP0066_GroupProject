import sqlite3
from typing import Callable
from utils import is_valid_email, is_valid_name, normalize_name, clear_screen
from resource_search import (
    get_unread_recommendation_count,
    patient_resources,
)
from patient_booking_appointment import appointment_menu
from patient_entries import (
    log_patient_entry,
    show_urgent_support_numbers,
)
from patient_view_emails import email_list

def prompt_for_personal_detail(prompt: str) -> str | None:
    value = input(f"{prompt}: ").strip()
    if value.casefold() == "b":
        print("Returning to personal details.")
        return None
    return value


def prompt_until_valid(
    prompt: str,
    validator: Callable[[str], bool],
    error_message: str,
) -> str | None:
    print(f"\nEnter 'b' to go back without saving.\n")

    while True:
        value = prompt_for_personal_detail(prompt)
        if value is None:
            return None
        if validator(value):
            return value
        print(error_message)


def _show_personal_details(connection: sqlite3.Connection, patient_id: int) -> None:
    details = connection.execute(
        """
        SELECT users.name, users.email, patient_profiles.emergency_contact_email
        FROM users
        LEFT JOIN patient_profiles ON patient_profiles.patient_id = users.user_id
        WHERE users.user_id = ?
        """,
        (patient_id,),
    ).fetchone()

    print("\nYour personal details:")
    print(f"Name: {details['name']}")
    print(f"Email: {details['email']}")
    print(f"Emergency contact email: {details['emergency_contact_email'] or 'Not set'}")


def edit_personal_details(connection: sqlite3.Connection, patient_id: int) -> None:
    while True:
        _show_personal_details(connection, patient_id)
        print(
            "\n1. Change name\n"
            "2. Change email\n"
            "3. Change emergency contact email\n"
            "4. Go back to patient menu\n"
        )
        choice = input("Choose an option (1-4): ").strip()

        try:
            match choice:
                case "1":
                    value = prompt_until_valid(
                        "New name",
                        is_valid_name,
                        "\nPlease enter a name between 2 and 60 characters using "
                        "letters, spaces, hyphens, apostrophes, or periods.\n",
                    )
                    if value is None:
                        continue
                    value = normalize_name(value)
                    with connection:
                        connection.execute(
                            "UPDATE users SET name = ? WHERE user_id = ?",
                            (value, patient_id),
                        )
                case "2":
                    value = prompt_until_valid(
                        "New email address",
                        is_valid_email,
                        "\nPlease enter a valid email address.\n",
                    )
                    if value is None:
                        continue
                    email_exists = connection.execute(
                        """
                        SELECT 1
                        FROM users
                        WHERE email = ? COLLATE NOCASE AND user_id != ?
                        LIMIT 1
                        """,
                        (value, patient_id),
                    ).fetchone()
                    if email_exists is not None:
                        print("That email address is already registered.")
                        continue
                    with connection:
                        connection.execute(
                            "UPDATE users SET email = ? WHERE user_id = ?",
                            (value, patient_id),
                        )
                case "3":
                    value = prompt_until_valid(
                        "New emergency contact email address",
                        is_valid_email,
                        "Please enter a valid email address.",
                    )
                    if value is None:
                        continue
                    with connection:
                        connection.execute(
                            """
                            INSERT INTO patient_profiles (patient_id, emergency_contact_email)
                            VALUES (?, ?)
                            ON CONFLICT(patient_id) DO UPDATE
                            SET emergency_contact_email = excluded.emergency_contact_email
                            """,
                            (patient_id, value),
                        )
                case "4":
                    return
                case _:
                    print("Please enter a number from 1 to 4.")
                    continue
        except sqlite3.IntegrityError:
            if choice == "2":
                print("That email address is already registered.")
            else:
                print("Your details could not be updated because the database rejected the change.")
            continue
        except sqlite3.Error:
            print(
                "Your details could not be updated due to a database error. Please try again."
            )
            continue

        print("Your details have been updated.")


def patient_menu(connection,patient_id) -> None:
    while True:
        unread_count = get_unread_recommendation_count(connection, patient_id)
        if unread_count:
            print(
                f"\nYou have {unread_count} new recommended resource(s)"
            )
        print(
            "\n================================\n"
            "          PATIENT MENU\n"
            "================================\n\n"
            "1. Log a journal entry\n"
            "2. Amend personal details\n"
            "3. Urgent support numbers\n"
            "4. Appointments\n"
            "5. Meditation and relaxation resources\n"
            "6. View Notifications\n"
            "7. Log out\n"
        )
        choice = input("Choose an option (1-7): ").strip()

        match choice:
            case "1":
                clear_screen()
                log_patient_entry(connection, patient_id, "journal")
                clear_screen()
            case "2":
                clear_screen()
                edit_personal_details(connection, patient_id)
                clear_screen()
            case "3":
                clear_screen()
                show_urgent_support_numbers()
                clear_screen()
            case "4":
                 clear_screen()
                 appointment_menu(connection,patient_id)
                 clear_screen()
            case "5":
                clear_screen()
                patient_resources(connection, patient_id)
                clear_screen()
            case "6":
                clear_screen()
                email_list(connection,patient_id)
                clear_screen()
            case "7":
                print("You have been logged out.")
                return
            case _:
                print("Please enter a number from 1 to 7.")

