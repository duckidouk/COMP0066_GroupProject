import getpass
import sqlite3
from datetime import datetime

from utils import is_valid_email, is_valid_name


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
    print("Enter 'q' to return to the main menu.\n")

    while True:
        username = input("Username: ").strip()

        if username.lower() == "q":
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
        if password != user["password"]:
            print("Incorrect password.")
            continue

        return user


def register(connection):
    print("\n================================\n"
      "           REGISTER\n"
      "================================")

    while True:
        username = input("\nUsername: ").strip()
        if sum(character.isalpha() for character in username) < 3:
            print("\nUsername must contain at least 3 letters.")
        elif username_exists(connection, username):
            print("\nThat username is already taken.")
        else:
            break

    while True:
        password = getpass.getpass("\nPassword: ")
        if len(password) < 3:
            print("\nPassword must be at least 3 characters.")
        else:
            break

    while True:
        name = input("\nName: ").strip()
        if is_valid_name(name):
            break
        print("\nPlease enter a valid name.")

    while True:
        email = input("\nEmail: ").strip()
        if not is_valid_email(email):
            print("\nPlease enter a valid email address.")
        elif email_exists(connection, email):
            print("\nThat email address is already registered.")
        else:
            break

    print("\nChoose a role:\n"
          "1. Patient\n"
          "2. Practitioner\n"
          "3. Admin")
    roles = {"1": "patient", "2": "practitioner", "3": "admin"}
    while True:
        role_choice = input("\nRole (1-3): ").strip()
        if role_choice in roles:
            role = roles[role_choice]
            break
        print("\nPlease choose 1, 2, or 3.")

    created_at = datetime.now().isoformat(timespec="seconds")
    try:
        cursor = connection.execute(
            """
            INSERT INTO users (username, password, name, email, role, created_at)
            VALUES (?, ?, ?, ?, ?, ?);
            """,
            (username, password, name, email, role, created_at),
        )
        if role == "patient":
            connection.execute(
                "INSERT INTO patient_profiles (patient_id) VALUES (?);",
                (cursor.lastrowid,),
            )
        connection.commit()
    except sqlite3.IntegrityError:
        connection.rollback()
        if username_exists(connection, username):
            print("\nThat username is already taken.")
        elif email_exists(connection, email):
            print("\nThat email address is already registered.")
        else:
            raise
        return

    print(f"\nRegistration successful. Welcome, {name}!\n")

    return connection.execute(
        """
        SELECT user_id, username, password, name, role, account_status
        FROM users
        WHERE user_id = ?;
        """,
        (cursor.lastrowid,),
    ).fetchone()
