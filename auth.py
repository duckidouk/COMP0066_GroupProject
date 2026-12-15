import getpass
import sqlite3
from datetime import datetime

from utils import (
    is_valid_date_of_birth,
    is_valid_email,
    is_valid_name,
    normalize_name,
)

PRACTITIONER_REGISTRATION_PASSCODE = "BEST_DOCTOR"


class Back_to_main(Exception):
    pass


def ask(prompt):
    answer = input(prompt).strip()
    if answer.lower() == "b":
        raise Back_to_main
    return answer


def ask_hide_password(prompt):
    answer = getpass.getpass(prompt)
    if answer.lower() == "b":
        raise Back_to_main
    return answer


def username_exists(connection, username):
    return connection.execute(
        "SELECT 1 FROM users WHERE username = ? LIMIT 1;",
        (username,),
    ).fetchone() is not None


def email_exists(connection, email):
    return connection.execute(
        "SELECT 1 FROM users WHERE email = ? COLLATE NOCASE LIMIT 1;",
        (email,),
    ).fetchone() is not None


def login(connection):
    print("================================\n"
      "             LOGIN\n"
      "================================")
    print("Enter [B] to return to the main menu.\n")

    while True:
        username = input("Username: ").strip()

        if username.lower() == "b":
            return None
        if not username:
            print("Username cannot be empty.")
            continue

        user = connection.execute(
            """
            SELECT user_id, username, password, name, role, account_status
            FROM users
            WHERE username = ?
            LIMIT 1;
            """,
            (username,),
        ).fetchone()

        if user is None:
            print(f"\nNo account found for \"{username}\". Please try again.\n")
            continue

        password = getpass.getpass("Password: ")
        if password.lower() == "b":
            return None
        if password != user["password"]:
            print("Incorrect password.")
            continue

        return user


def register(connection):
    try:
        return run_register(connection)
    except Back_to_main:
        print("\nBack to the main menu.\n")
        return None


def run_register(connection):
    print("\n================================\n"
      "           REGISTER\n"
      "================================")
    print("Enter [B] at any prompt to go back to the main menu.")

    while True:
        username = ask("\nUsername: ")
        if sum(character.isalpha() for character in username) < 3:
            print("\nUsername must contain at least 3 letters.")
        elif username_exists(connection, username):
            print("\nThat username is already taken.")
        else:
            break

    password = ask_hide_password("\nPassword: ")

    while True:
        name = normalize_name(ask("\nName: "))
        if is_valid_name(name):
            break
        print(
            "\nEnter a name between 2 and 60 characters using letters, spaces, "
            "hyphens, apostrophes, or periods."
        )

    print("\nChoose a gender:\n"
          "1. Male\n"
          "2. Female\n"
          "3. Non-binary\n"
          "4. Prefer not to say")
    genders = {
        "1": "male",
        "2": "female",
        "3": "non_binary",
        "4": "prefer_not_to_say",
    }
    while True:
        gender_choice = ask("\nGender (1-4): ")
        if gender_choice in genders:
            gender = genders[gender_choice]
            break
        print("\nPlease choose 1, 2, 3, or 4.")

    while True:
        date_of_birth = ask("\nDate of birth (YYYY-MM-DD): ")
        if is_valid_date_of_birth(date_of_birth):
            break
        print(
            "\nEnter a valid date in YYYY-MM-DD format, no more than "
            "200 years ago and not in the future."
        )

    while True:
        email = ask("\nEmail: ")
        if not is_valid_email(email):
            print("\nPlease enter a valid email address.")
        elif email_exists(connection, email):
            print("\nThat email address is already registered.")
        else:
            break

    print("\nChoose a role:\n"
          "1. Patient\n"
          "2. Practitioner")
    roles = {"1": "patient", "2": "practitioner"}
    while True:
        role_choice = ask("\nRole (1-2): ")
        if role_choice in roles:
            role = roles[role_choice]
            if role == "practitioner":
                passcode = ask_hide_password("\nPractitioner registration passcode: ")
                if passcode != PRACTITIONER_REGISTRATION_PASSCODE:
                    print("\nIncorrect practitioner passcode. Please choose a role again.")
                    continue
            break
        print("\nPlease choose 1 or 2.")

    emergency_contact_email = None
    if role == "patient":
        while True:
            emergency_contact_email = ask(
                "\nEmergency contact email (leave blank to skip): "
            )
            if not emergency_contact_email or is_valid_email(emergency_contact_email):
                break
            print("\nPlease enter a valid email address or leave it blank.")
        emergency_contact_email = emergency_contact_email or None

    created_at = datetime.now().isoformat(timespec="seconds")
    try:
        with connection:
            cursor = connection.execute(
                """
                INSERT INTO users
                    (username, password, name, email, gender, date_of_birth, role, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (username, password, name, email, gender, date_of_birth, role, created_at),
            )
            if role == "patient":
                connection.execute(
                    """
                    INSERT INTO patient_profiles (patient_id, emergency_contact_email)
                    VALUES (?, ?);
                    """,
                    (cursor.lastrowid, emergency_contact_email),
                )
    except sqlite3.IntegrityError:
        if username_exists(connection, username):
            print("\nThat username is already taken.\n")
        elif email_exists(connection, email):
            print("\nThat email address is already registered.\n")
        else:
            raise
        return
    except sqlite3.Error:
        print(
            "\nRegistration could not be completed due to a database error. "
            "Please try again.\n"
        )
        return None

    print(f"\nRegistration successful. Welcome, {name}!\n")

    return connection.execute(
        """
        SELECT user_id, username, password, name, role, account_status
        FROM users
        WHERE user_id = ?;
        """,
        (cursor.lastrowid,),
    ).fetchone()
