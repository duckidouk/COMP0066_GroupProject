import sqlite3
import sys
from contextlib import closing


try:
    import plotext
except ModuleNotFoundError:
    print("Missing dependency: plotext.")
    print("Run: python -m pip install -r requirements.txt")
    sys.exit(1)

from auth import login, register
from mhwp_menu_fix import mhwp_menu
from admin_menu import admin_menu
from mood import ensure_daily_mood_entry
from patient_menu import patient_menu
from sample_data import seed_sample_data
from resources import seed_resources
from schema import initialize_schema
from utils import clear_screen
DATABASE_PATH = "therapy_link.db"
#REMEMBER TO ENTER THE SMTP TOKEN TO ENSURE THAT YOU CAN SEND THE EMAIL TO THE PATIENT AND RECEIPIENT


def initialize_database_if_needed():
    with sqlite3.connect(DATABASE_PATH) as connection:
        users_table = connection.execute(
            """
            SELECT 1 FROM sqlite_master
            WHERE type = 'table' AND name = 'users'
            """
        ).fetchone()
        if users_table is None:
            initialize_schema(connection)
        user_count = connection.execute("SELECT COUNT(*) FROM users").fetchone()[0]

    if user_count == 0:
        seed_sample_data()

    with sqlite3.connect(DATABASE_PATH) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        seed_resources(connection)


def run_user_menu(connection, user):
    print(f"\nWelcome, {user['name']}! You are logged in as {user['role']}.\n")

    if user["account_status"] == "disabled":
        print("This account is disabled; application features are unavailable.")
    elif user["role"] == "patient":
        ensure_daily_mood_entry(connection, user["user_id"])
        patient_menu(connection, user["user_id"])
    elif user["role"] == "practitioner":
        mhwp_menu(connection, user)
    elif user["role"] == "admin":
        admin_menu(connection, user["user_id"])



def main():
    initialize_database_if_needed()

    with closing(sqlite3.connect(DATABASE_PATH)) as connection:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")

        while True:
            print("================================\n"
                  "     WELCOME TO NHS PORTAL     \n"
                  "================================\n\n"
                  "1. Login\n"
                  "2. Register\n"
                  "3. Quit\n")
            while True:
                choice = input("Choose an option (1-3): ").strip()
                if choice in {"1", "2", "3"}:
                    break
                print("\nPlease choose 1, 2, or 3.\n")

            if choice == "1":
                clear_screen()
                user = login(connection)
                if user is not None:
                    clear_screen()
                    run_user_menu(connection, user)
            elif choice == "2":
                clear_screen()
                user = register(connection)
                if user is not None:
                    run_user_menu(connection, user)
            elif choice == "3":
                print("Goodbye.")
                return


if __name__ == "__main__":

    while True:

        try:
            main()
            break
        except ValueError:
            print('Value Error, try again.')

        except sqlite3.Error:
            print('A db error occurer. Please start again')
            initialize_database_if_needed()
            break
        except Exception as e:
            print(e)
            print('Exception happened.')

    print('Goodbye')
