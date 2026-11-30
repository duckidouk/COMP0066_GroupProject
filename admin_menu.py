import sqlite3
from datetime import datetime
from utils import is_valid_name, is_valid_email
from admin_reports import screen_reports

from admin_db import (
    get_patients_for_allocation_menu,
    get_unallocated_patients,
    get_active_mhwps,
    allocate_patient,
    get_user_details,
    get_users_for_edit,
    update_user_detail,
    get_user_statuses,
    get_patient_allocations,
    get_mhwp_patient_counts,
    get_mhwp_weekly_bookings,
    get_weekly_booking_totals,
    get_users_for_disable,
    disable_user,
    get_disable_impact,
    delete_user
)

# Check that the Admin selects a valid menu number

def choose_number(prompt, maximum):
    print("\nPress B to return to Admin menu")

    while True:
        choice = input(prompt).strip()

        if choice.lower() == "b":
            return 0

        if choice.isdigit() and 1 <= int(choice) <= maximum:
            return int(choice)

        print(f"Please enter a number from 1 to {maximum}, or B.")

# Ask the Admin to confirm an action

def confirm_action(prompt):
    print("\nPress B to return to Admin menu")

    while True:
        answer = input(prompt).strip().lower()

        if answer == "y":
            return True

        elif answer == "n" or answer == "b":
            return False

        else:
            print("Please enter y, n, or B.")

# A3 - Ask for a new value and validate it

GENDERS = [
    ("female", "Female"),
    ("male", "Male"),
    ("non_binary", "Non-binary"),
    ("prefer_not_to_say", "Prefer not to say")
]

def is_valid_date_of_birth(value):
    try:
        born = datetime.strptime(value, "%Y-%m-%d")
    except ValueError:
        return False

    return datetime(1900, 1, 1) <= born <= datetime.now()


def readable_value(field_number, value):
    if field_number == 4:
        return dict(GENDERS).get(value, value)

    return value or "not given"


def ask_new_value(field_number):
    print("\nPress B to return to Admin menu")

    if field_number == 4:
        print("\nChoose a gender:\n")

        for number, gender in enumerate(GENDERS, start=1):
            print(f"{number}. {gender[1]}")

        number = choose_number("\nChoose a gender: ", len(GENDERS))

        if number == 0:
            return None

        return GENDERS[number - 1][0]

    while True:
        if field_number == 5:
            value = input("Enter new date of birth (YYYY-MM-DD): ").strip()
        else:
            value = input("Enter new value: ").strip()

        if value.lower() == "b":
            return None


        if field_number == 1:
            valid = 2 <= len(value) <= 60 and is_valid_name(value)

        elif field_number == 2:
            valid = is_valid_email(value)

        elif field_number == 5:
            valid = is_valid_date_of_birth(value)

        else:
            valid = value == "" or is_valid_email(value)

        if valid:
            return value

        if field_number == 5:
            print("Use the format YYYY-MM-DD, for example 1998-12-31. "
                  "The year must be 1900 or later, and not in the future.")
        else:
            print("Invalid value. Please try again.")


# A2a - Display patients and available MHWPs

def show_unallocated_patients(connection):
    patients = get_unallocated_patients(connection)
    mhwps = get_active_mhwps(connection)

    print("\n================================")
    print("       ALLOCATE PATIENT")
    print("================================")

    if not patients:
        print("All active patients have an assigned MHWP.")
        return

    print("\nUnallocated patients:\n")

    for number, patient in enumerate(patients, start=1):
        print(f"{number}. {patient[1]}")

    if not mhwps:
        print("\nNo active MHWPs are available.")
        return

    print("\nAvailable MHWPs:\n")

    for number, mhwp in enumerate(mhwps, start=1):
        print(f"{number}. {mhwp[1]}")

    # Step 1 - Select a patient
    patient_number = choose_number(
        "\nChoose a patient: ", len(patients)
    )

    if patient_number == 0:
        print("Allocation cancelled.")
        return

    # Step 2 - Select an MHWP
    mhwp_number = choose_number(
        "Choose an MHWP: ", len(mhwps)
    )

    if mhwp_number == 0:
        print("Allocation cancelled.")
        return

    # Step 3 - Retrieve the selected records
    patient = patients[patient_number - 1]
    mhwp = mhwps[mhwp_number - 1]

    print(f"\nSelected: {patient[1]} -> {mhwp[1]}")

    confirmed = confirm_action("Confirm allocation? (y/n): ")

    if not confirmed:
        print("Allocation cancelled. No changes saved.")
        return


    success = allocate_patient(connection, patient[0], mhwp[0])

    if success:
        print(f"Successfully allocated {patient[1]} to {mhwp[1]}.")
    else:
        print("Allocation failed. Please check that both users are eligible.")


# A3 - Display patients and MHWPs whose details can be managed
def show_users_for_edit(connection, selected_user):
    print("\n================================")
    print("        EDIT USER DETAILS")
    print("================================")

    print(f"\nSelected: {selected_user[1]} ({selected_user[2]})")


    # Step 4 - Check whether the account is disabled
    if selected_user[3] == "disabled":
        print("This account is disabled and cannot be edited.")
        return

    print(f"\nSelected: {selected_user[1]} ({selected_user[2]})")
    
    # Step 5 - Display fields that can be edited
    print("\nWhich detail would you like to edit?")
    print("1. Name")
    print("2. Email")

    if selected_user[2] == "patient":
        print("3. Emergency contact email")
        print("4. Gender")
        print("5. Date of birth")
        maximum = 5
    else:
        maximum = 2

    # Step 6 - Let the Admin select a field
    field_number = choose_number(
        "\nChoose a field: ", maximum
    )

    if field_number == 0:
        print("Editing cancelled.")
        return

    fields = [
        "Name", "Email", "Emergency contact email",
        "Gender", "Date of birth"
    ]
    selected_field = fields[field_number - 1]

    details = get_user_details(connection, selected_user[0])
    old_value = details[field_number - 1]

    print(f"\nSelected field: {selected_field}")
    print(f"Current value: {readable_value(field_number, old_value)}")


    # Step 7 - Ask for a new, valid value
    new_value = ask_new_value(field_number)

    if new_value is None:
        print("Editing cancelled. No changes saved.")
        return

    # Step 8 - Save the new value
    try:
        success = update_user_detail(
            connection,
            selected_user[0],
            field_number,
            new_value
        )

    except sqlite3.IntegrityError:
        print("Update failed. Email already in use or invalid database value.")
        return

    if success:
        print(
            f"\nSuccessfully updated {selected_field} for {selected_user[1]}: "
            f"{readable_value(field_number, old_value)} -> "
            f"{readable_value(field_number, new_value)}."
        )
    else:
        print("Update failed. Please check that the account is active.")



# A4 - Display the Delete User workflow


def show_delete_user(connection, selected_user):
    print("\n================================")
    print("           DELETE USER")
    print("================================")

    print(f"\nSelected: {selected_user[1]} ({selected_user[2]})")

    # Step 3 - Show the consequences
    bookings, patients = get_disable_impact(
        connection, selected_user[0]
    )

    print(f"\nDeleting {selected_user[1]} will:")
    print("- Permanently remove their account and related records")
    print(f"- Remove {len(bookings)} future live booking(s)")

    if bookings:
        print("- Record cancellation emails for both sides")

    if selected_user[2] == "practitioner":
        print(f"- Unallocate {len(patients)} patient(s)")

    # Step 4 - Confirm deletion
    confirmed = confirm_action("\nDelete? (y/n): ")

    if not confirmed:
        print("Deletion cancelled. No changes saved.")
        return

    # Step 5 - Delete from the database
    try:
        success = delete_user(connection, selected_user[0])
    except (sqlite3.Error, RuntimeError) as error:
        print(f"Deletion failed. No changes saved: {error}")
        return

    if success:
        print(f"Successfully deleted {selected_user[1]}.")
        return True
    else:
        print("Unable to delete this user.")


# A5 - Disable the selected user
def show_disable_user(connection, selected_user):
    print("\n================================")
    print("          DISABLE USER")
    print("================================")

    print(f"\nSelected: {selected_user[1]} ({selected_user[2]})")


    # Show consequences before confirmation
    bookings, patients = get_disable_impact(
        connection, selected_user[0]
    )

    names = ", ".join(patient[0] for patient in patients)

    print(f"\nDisabling {selected_user[1]} will:")
    print(f"- Cancel {len(bookings)} future booking(s)")
    print("- Record cancellation emails for both sides")
    print(f"- Unallocate {len(patients)} patient(s): {names or 'None'}")

    confirmed = confirm_action("\nContinue? (y/n): ")


    if not confirmed:
        print("Action cancelled. No changes saved.")
        return

    try:
        success = disable_user(connection, selected_user[0])
    except (sqlite3.Error, ValueError) as error:
        print(f"Unable to disable this user: {error}")
        return False

    if success:
        print(f"Successfully disabled {selected_user[1]}.")
        return True
    else:
        print("Unable to disable this user.")
        return False



def print_table(headers, rows):
    if not rows:
        print("None")
        return

    widths = [len(header) for header in headers]

    for row in rows:
        for index, value in enumerate(row):
            widths[index] = max(widths[index], len(str(value)))

    is_number = [isinstance(value, int) for value in rows[0]]

    def format_row(row):
        cells = []

        for index, value in enumerate(row):
            text = str(value)

            if is_number[index]:
                cells.append(text.rjust(widths[index]))
            else:
                cells.append(text.ljust(widths[index]))

        return ("  " + "   ".join(cells)).rstrip()

    print(format_row(headers))
    print("  " + "---".join("-" * width for width in widths))

    for row in rows:
        print(format_row(row))


def show_allocation_list(patients):

    # Step 4 - Display patient allocations
    print("\nALLOCATIONS\n")

    allocated = [
        (patient[0], patient[1])
        for patient in patients
        if patient[1] is not None
    ]

    print_table(["Patient", "MHWP"], allocated)

    # Step 5 - Display unallocated patients
    print("\nUNALLOCATED PATIENTS\n")

    unallocated = [
        (patient[0], "disabled" if patient[2] == "disabled" else "active")
        for patient in patients
        if patient[1] is None
    ]

    print_table(["Patient", "Status"], unallocated)


# A7 - Display the basic Admin summary

def show_admin_summary(connection):
    users = get_user_statuses(connection)

    print("\n================================")
    print("          ADMIN SUMMARY")
    print("================================")

    print("\nUSERS\n")

    user_rows = []

    for role in ["admin", "practitioner", "patient"]:
        total = 0
        disabled = 0

        for user in users:
            if user[0] == role:
                total += 1

                if user[1] == "disabled":
                    disabled += 1

        user_rows.append((role, total, disabled))

    print_table(["Role", "Total", "Disabled"], user_rows)


    patients = get_patient_allocations(connection)

    unallocated = 0
    unallocated_disabled = 0

    for patient in patients:
        if patient[1] is None:
            unallocated += 1

            if patient[2] == "disabled":
                unallocated_disabled += 1

    allocation_rows = [
        ("Allocated", len(patients) - unallocated),
        ("Unallocated", unallocated)
    ]

    if unallocated_disabled:
        allocation_rows.append(("  of which disabled", unallocated_disabled))

    print("\nPATIENT ALLOCATIONS\n")
    print_table(["Patients", "Count"], allocation_rows)


    # Step 6 - Show total weekly bookings by status
    bookings = get_weekly_booking_totals(connection)

    totals = {
        "requested": 0,
        "confirmed": 0,
        "cancelled": 0
    }

    for booking in bookings:
        status = booking[0]
        count = booking[1]

        if status in totals:
            totals[status] = count

    print("\nBOOKINGS THIS WEEK BY STATUS\n")
    print_table(
        ["Status", "Bookings"],
        [
            ("Requested", totals["requested"]),
            ("Confirmed", totals["confirmed"]),
            ("Cancelled", totals["cancelled"])
        ]
    )


    # Step 2 - Show number of patients per MHWP
    mhwps = get_mhwp_patient_counts(connection)

    print("\nPATIENTS PER MHWP\n")
    print_table(
        ["MHWP", "Patients"],
        [(mhwp[0], mhwp[1]) for mhwp in mhwps]
    )


    # Step 3 - Display weekly appointments per MHWP
    bookings = get_mhwp_weekly_bookings(connection)

    print("\nBOOKINGS THIS WEEK BY MHWP\n")
    print_table(
        ["MHWP", "Confirmed", "Requested", "Cancelled"],
        [(booking[0], booking[1], booking[2], booking[3]) for booking in bookings]
    )


    if confirm_action("\nShow the full allocation list? (y/n): "):
        show_allocation_list(patients)


# Display patients or practitioners, 10 per page
def show_users_by_role(connection, role):
    users = get_users_for_edit(connection)

    filtered_users = [
        user for user in users
        if user[2] == role
    ]

    if not filtered_users:
        print("No users found.")
        return

    page_size = 10
    page = 0

    total_pages = (len(filtered_users) + page_size - 1) // page_size

    while True:
        start = page * page_size
        end = start + page_size
        current_users = filtered_users[start:end]

        print("\n================================")
        print(f"       {role.upper()}S")
        print("================================")
        print(f"Page {page + 1} of {total_pages}\n")

        print(f"{'No':<5}{'Name':<25}{'Status'}")

        for number, user in enumerate(current_users, start=start + 1):
            print(f"{number:<5}{user[1]:<25}{user[3]}")

        print("\nN. Next page")
        print("P. Previous page")
        print("\nPress B to go back\n")

        choice = input("Choose a user number or N/P: ").strip().lower()

        if choice == "n":
            if page < total_pages - 1:
                page += 1
            else:
                print("You are already on the last page.")

        elif choice == "p":
            if page > 0:
                page -= 1
            else:
                print("You are already on the first page.")


        elif choice == "b":
            return

        elif choice.isdigit():
            number = int(choice)

            if start + 1 <= number <= start + len(current_users):
                selected_user = filtered_users[number - 1]

                print("\n================================")
                print(f"       {selected_user[1]}")
                print("================================")
                print(f"Role: {selected_user[2]}")
                print(f"Status: {selected_user[3]}")


                while True:
                    print("\n1. Edit details")
                    print("2. Delete user")

                    if selected_user[3] == "active":
                        print("3. Disable user")
                    else:
                        print("3. Re-enable user")

                    print("\nPress B to go back\n")

                    action = input("Choose an option (1-3): ").strip().lower()

                    if action == "b":
                        break

                    elif action == "1":
                        show_users_for_edit(connection, selected_user)


                    elif action == "2":
                        if show_delete_user(connection, selected_user):
                            return


                    elif action == "3":
                        if selected_user[3] == "active":
                            if show_disable_user(connection, selected_user):
                                return
                        else:
                            print("Re-enable is not connected yet.")

                    else:
                        print("Please enter 1, 2, 3 or B.")


            else:
                print("Please choose a number shown on this page.")

        else:
            print("Please enter a user number, N, P or B.")



# Display all patients and their allocated MHWPs
def show_allocation_menu(connection):
    patients = get_patients_for_allocation_menu(connection)

    if not patients:
        print("No patients found.")
        return

    page_size = 10
    page = 0
    total_pages = (len(patients) + page_size - 1) // page_size

    while True:
        start = page * page_size
        current_patients = patients[start:start + page_size]

        print("\n================================")
        print("       MANAGE ALLOCATIONS")
        print("================================")
        print(f"Page {page + 1} of {total_pages}\n")

        print(f"{'No':<5}{'Patient':<25}{'Status':<12}{'MHWP'}")

        for number, patient in enumerate(current_patients, start=start + 1):
            mhwp = patient[3] or "None"
            print(f"{number:<5}{patient[1]:<25}{patient[2]:<12}{mhwp}")

        print("\nN. Next page")
        print("P. Previous page")
        print("\nPress B to go back\n")

        choice = input("Choose a patient number or N/P: ").strip().lower()

        if choice == "n":
            if page < total_pages - 1:
                page += 1
            else:
                print("Already on the last page.")

        elif choice == "p":
            if page > 0:
                page -= 1
            else:
                print("Already on the first page.")

        elif choice == "b":
            return

        else:
            print("Please enter N, P or B.")



# Display the main Admin menu
def admin_menu(connection, admin_id):
    while True:
        print(
            "\n================================\n"
            "          ADMIN MENU\n"
            "================================\n"
            "1. Manage Users\n"
            "2. Manage Allocations\n"
            "3. View Reports\n"
            "4. Log Out\n"
        )

        choice = input("Choose an option (1-4): ").strip()

        if choice == "1":
            while True:
                print(
                    "\n================================\n"
                    "          MANAGE USERS\n"
                    "================================\n"
                    "1. Patients\n"
                    "2. Practitioners / MHWPs\n"
                )


                print("\nPress B to go back\n")
                action = input("Choose an option (1-2): ").strip().lower()

                if action == "1":
                    show_users_by_role(connection, "patient")

                elif action == "2":
                    show_users_by_role(connection, "practitioner")

                elif action == "b":
                    break

                else:
                    print("Please enter 1, 2 or B.")


        elif choice == "2":
            show_allocation_menu(connection)

        elif choice == "3":
            screen_reports(connection)

        elif choice == "4":
            print("You have been logged out.")
            return

        else:
            print("Please enter a number from 1 to 4.")
