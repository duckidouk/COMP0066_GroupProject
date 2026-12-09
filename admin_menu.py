import sqlite3
from datetime import datetime

from admin_db import (
    change_patient_allocation,
    delete_user,
    disable_user,
    email_used_by_other_user,
    enable_user,
    error_text,
    get_active_mhwps,
    get_disable_impact,
    get_future_bookings_with_mhwp,
    get_mhwp_patients,
    get_open_alerts,
    get_open_alerts_for_patient,
    get_patients_for_allocation_menu,
    get_user_details,
    get_users_for_edit,
    record_admin_alert_handling,
    update_user_detail,
)
from sending_emails import send_real_email, update_email_table
from suicide_warning import send_admin_alert_emails
from utils import (
    clear_screen,
    is_valid_date_of_birth,
    is_valid_email,
    is_valid_name,
    normalize_name,
    show_paged_list,
)


def email_admins_about_queued_alerts(connection):
    try:
        send_admin_alert_emails(connection)
    except sqlite3.Error:
        pass


def choose_number(
    prompt, maximum, back_to="the previous screen", show_back_line=True
):
    if show_back_line:
        print(f"\nPress [B] to go back to {back_to}")

    while True:
        choice = input(prompt).strip()

        if choice.lower() == "b":
            return 0

        if choice.isdigit() and 1 <= int(choice) <= maximum:
            return int(choice)

        print(f"Please enter a number [1 - {maximum}], or [B].")


def confirm_action(prompt, back_to="the previous screen"):
    print(f"\nPress [B] to go back to {back_to}")

    while True:
        answer = input(prompt).strip().lower()

        if answer == "y":
            return True

        elif answer == "n" or answer == "b":
            return False

        else:
            print("Please enter [Y], [N], or [B].")


GENDERS = [
    ("female", "Female"),
    ("male", "Male"),
    ("non_binary", "Non-binary"),
    ("prefer_not_to_say", "Prefer not to say")
]

def readable_value(field_number, value):
    if field_number == 4:
        return dict(GENDERS).get(value, value)

    return value or "not given"


def ask_new_value(connection, user_id, field_number):
    if field_number == 4:
        print("\nChoose a gender:\n")

        for number, gender in enumerate(GENDERS, start=1):
            print(f"{number}. {gender[1]}")

        number = choose_number(
            "\nChoose a gender: ", len(GENDERS), back_to="the user menu"
        )

        if number == 0:
            return None

        return GENDERS[number - 1][0]

    print("\nPress [B] to go back to the user menu")

    while True:
        if field_number == 5:
            value = input("Enter new date of birth (YYYY-MM-DD): ").strip()
        else:
            value = input("Enter new value: ").strip()

        if value.lower() == "b":
            return None


        if field_number == 1:
            value = normalize_name(value)
            valid = is_valid_name(value)

        elif field_number == 2:
            if not is_valid_email(value):
                print("Invalid email. Please try again.")
                continue

            if email_used_by_other_user(connection, value, user_id):
                print("That email address is already used by another user.")
                continue

            valid = True

        elif field_number == 5:
            valid = is_valid_date_of_birth(value)

        else:
            valid = value == "" or is_valid_email(value)

        if valid:
            return value

        if field_number == 5:
            print("Use the format YYYY-MM-DD, for example 1998-12-31. "
                  "The date must be real, not in the future, "
                  "and not more than 200 years ago.")
        elif field_number == 1:
            print(
                "Enter a name between 2 and 60 characters using letters, "
                "spaces, hyphens, apostrophes, or periods."
            )
        else:
            print("Invalid value. Please try again.")


# A3 - Display patients and MHWPs whose details can be managed
def show_users_for_edit(connection, selected_user):
    print("\n================================")
    print("        EDIT USER DETAILS")
    print("================================")

    print(f"\nSelected: {selected_user['name']} ({selected_user['role']})")


    # Step 4 - Check whether the account is disabled
    if selected_user["account_status"] == "disabled":
        print("This account is disabled and cannot be edited.")
        return

    # Step 5 - Display fields that can be edited
    print("\nWhich detail would you like to edit?")
    print("1. Name")
    print("2. Email")

    if selected_user["role"] == "patient":
        print("3. Emergency contact email")
        print("4. Gender")
        print("5. Date of birth")
        maximum = 5
    else:
        maximum = 2

    # Step 6 - Let the Admin select a field
    field_number = choose_number(
        "\nChoose a field: ", maximum, back_to="the user menu"
    )

    if field_number == 0:
        print("Editing cancelled.")
        return

    fields = [
        "Name", "Email", "Emergency contact email",
        "Gender", "Date of birth"
    ]
    selected_field = fields[field_number - 1]

    # The columns that get_user_details returns, in the same order as the fields
    field_columns = [
        "name", "email", "emergency_contact_email",
        "gender", "date_of_birth"
    ]

    details = get_user_details(connection, selected_user["user_id"])
    old_value = details[field_columns[field_number - 1]]

    print(f"\nSelected field: {selected_field}")
    print(f"Current value: {readable_value(field_number, old_value)}")


    # Step 7 - Ask for a new, valid value
    new_value = ask_new_value(connection, selected_user["user_id"], field_number)

    if new_value is None:
        print("Editing cancelled. No changes saved.")
        return

    # Step 8 - Save the new value
    try:
        success = update_user_detail(
            connection,
            selected_user["user_id"],
            field_number,
            new_value
        )

    except sqlite3.IntegrityError:
        print("Update failed. Email already in use or invalid database value.")
        return

    if success:
        print(
            f"\nSuccessfully updated {selected_field} for {selected_user['name']}: "
            f"{readable_value(field_number, old_value)} -> "
            f"{readable_value(field_number, new_value)}."
        )
    else:
        print(
            "Update failed. Please check that the account is active and "
            "the name is valid."
        )



# A4 - Display the Delete User workflow


def show_delete_user(connection, selected_user):
    print("\n================================")
    print("           DELETE USER")
    print("================================")

    print(f"\nSelected: {selected_user['name']} ({selected_user['role']})")

    # Step 3 - Show the consequences
    bookings, patients = get_disable_impact(
        connection, selected_user["user_id"]
    )

    print(f"\nDeleting {selected_user['name']} will:")
    print("- Permanently remove their account and related records")
    print(f"- Remove {len(bookings)} future live booking(s)")

    if bookings:
        print("- Record cancellation emails for both sides")

    if selected_user["role"] == "practitioner":
        print(f"- Unallocate {len(patients)} patient(s)")

    # Step 4 - Confirm deletion
    confirmed = confirm_action("\nDelete? (y/n): ", back_to="the user menu")

    if not confirmed:
        print("Deletion cancelled. No changes saved.")
        return

    # Step 5 - Delete from the database
    try:
        success = delete_user(connection, selected_user["user_id"])
    except (sqlite3.Error, RuntimeError) as error:
        print(f"Deletion failed. No changes saved: {error_text(error)}")
        return

    if success:
        email_admins_about_queued_alerts(connection)
        print(f"Successfully deleted {selected_user['name']}.")
        return True
    else:
        print("Unable to delete this user.")


# A5 - Disable the selected user
def show_disable_user(connection, selected_user):
    print("\n================================")
    print("          DISABLE USER")
    print("================================")

    print(f"\nSelected: {selected_user['name']} ({selected_user['role']})")


    # Show consequences before confirmation
    bookings, patients = get_disable_impact(
        connection, selected_user["user_id"]
    )

    names = ", ".join(patient["name"] for patient in patients)

    print(f"\nDisabling {selected_user['name']} will:")
    print(f"- Cancel {len(bookings)} future booking(s)")
    print("- Record cancellation emails for both sides")

    if selected_user["role"] == "practitioner":
        print(f"- Unallocate {len(patients)} patient(s): {names or 'None'}")
    elif patients:
        print("- Remove their allocation to an MHWP")

    confirmed = confirm_action("\nContinue? (y/n): ", back_to="the user menu")


    if not confirmed:
        print("Action cancelled. No changes saved.")
        return

    try:
        success = disable_user(connection, selected_user["user_id"])
    except (sqlite3.Error, ValueError) as error:
        print(f"Unable to disable this user: {error_text(error)}")
        return False

    if success:
        email_admins_about_queued_alerts(connection)
        print(f"Successfully disabled {selected_user['name']}.")
        return True
    else:
        print("Unable to disable this user.")
        return False



# A5 - Re-enable the selected user
def show_enable_user(connection, selected_user):
    print("\n================================")
    print("         RE-ENABLE USER")
    print("================================")

    print(f"\nSelected: {selected_user['name']} ({selected_user['role']})")

    print(f"\nRe-enabling {selected_user['name']} will:")
    print("- Make the account active again")
    print("- Not restore past allocations or cancelled bookings")

    confirmed = confirm_action("\nContinue? (y/n): ", back_to="the user menu")

    if not confirmed:
        print("Action cancelled. No changes saved.")
        return False

    try:
        success = enable_user(connection, selected_user["user_id"])
    except sqlite3.Error as error:
        print(f"Unable to re-enable this user: {error_text(error)}")
        return False

    if success:
        print(f"Successfully re-enabled {selected_user['name']}.")
        return True
    else:
        print("Unable to re-enable this user.")
        return False


def print_table(headers, rows, solid_line=False):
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

    if solid_line:
        # One unbroken line under the titles
        print("  " + "-" * (sum(widths) + 3 * (len(widths) - 1)))
    else:
        print("  " + "---".join("-" * width for width in widths))

    for row in rows:
        print(format_row(row))



def show_mhwp_patients(connection, mhwp):
    get_patients = lambda: get_mhwp_patients(connection, mhwp["user_id"])

    def return_row_text(number, patient):
        return (
            f"{number:<5}{patient['user_id']:<8}"
            f"{patient['name']:<25}{patient['account_status']}"
        )

    if not get_patients():
        print(f"\n{mhwp['name']} has no patients.")
        input("\nPress Enter to continue...")
        return

    show_paged_list(
        load_items=get_patients,
        screen_title=f"PATIENTS OF {mhwp['name'].upper()}",
        column_titles=f"{'No':<5}{'ID':<8}{'Name':<25}{'Status'}",
        make_row_text=return_row_text,
        item_name="patient",
        back_to="the MHWP",
        search_columns=("user_id", "name"),
        search_hint="name or ID",
    )


# Display patients or practitioners, 10 per page
def show_users_by_role(connection, role):
    def get_users():
        return [
            user for user in get_users_for_edit(connection)
            if user["role"] == role
        ]

    def return_row_text(number, user):
        return f"{number:<5}{user['name']:<25}{user['username']:<20}{user['account_status']}"

    # Returns True when the user list should close (after a delete or disable)
    def open_user(selected_user):
        def show_header():
            print("\n================================")
            print(f"       {selected_user['name']}")
            print("================================")
            print(f"{'Username:':<11}{selected_user['username']}")
            print(f"{'Role:':<11}{selected_user['role']}")
            print(f"{'Status:':<11}{selected_user['account_status']}")

        clear_screen()
        show_header()

        while True:
            if selected_user["account_status"] == "active":
                print("\n1. Edit details")
            else:
                print("\n1. Edit details (not available while disabled)")

            print("2. Delete user")

            if selected_user["account_status"] == "active":
                print("3. Disable user")
            else:
                print("3. Re-enable user")

            # Only an MHWP has patients, so only an MHWP gets option 4
            is_mhwp = selected_user["role"] == "practitioner"
            if is_mhwp:
                print("4. View patients")
            last_option = "4" if is_mhwp else "3"

            print("\nPress [B] to go back to the user list\n")

            action = input(f"Choose an option [1-{last_option}] or [B]: ").strip().lower()

            if action == "b":
                return False

            elif action == "4" and is_mhwp:
                show_mhwp_patients(connection, selected_user)
                clear_screen()
                show_header()

            elif action == "1":
                show_users_for_edit(connection, selected_user)

                # Load the user again so the name and status are up to date
                for user in get_users():
                    if user["user_id"] == selected_user["user_id"]:
                        selected_user = user
                show_header()

            elif action == "2":
                if show_delete_user(connection, selected_user):
                    return True

            elif action == "3":
                if selected_user["account_status"] == "active":
                    if show_disable_user(connection, selected_user):
                        return True
                elif show_enable_user(connection, selected_user):
                    # Load the user again so the status is up to date
                    for user in get_users():
                        if user["user_id"] == selected_user["user_id"]:
                            selected_user = user
                    show_header()

            else:
                print(f"Please enter a number from 1 to {last_option}, or [B].")

    show_paged_list(
        load_items=get_users,
        screen_title=f"{role.upper()}S",
        column_titles=f"{'No':<5}{'Name':<25}{'Username':<20}{'Status'}",
        make_row_text=return_row_text,
        open_item=open_user,
        item_name="user",
        back_to="Manage Users",
        search_columns=("name", "username"),
    )


def format_booking_dates(bookings):
    lines = []

    for booking in bookings:
        when = datetime.fromisoformat(booking["scheduled_time"])
        lines.append(f"- {when:%A %d %B %Y} at {when:%H:%M}")

    return "\n".join(lines)


def send_new_allocation_emails(
    connection, patient_id, patient_name, mhwp_id, mhwp_name
):
    subject = "New Allocation Notification"

    patient_body = (
        f"You have been allocated to {mhwp_name}."
    )
    mhwp_body = (
        f"The patient {patient_name} has been allocated to you."
    )

    update_email_table(connection, patient_id, subject, patient_body)
    update_email_table(connection, mhwp_id, subject, mhwp_body)


def send_open_alert_emails(
    connection, patient_id, patient_name, mhwp_id, mhwp_name
):
    mhwp = connection.execute(
        "SELECT email FROM users WHERE user_id = ?", (mhwp_id,)
    ).fetchone()

    alerts = [
        alert for alert in get_open_alerts_for_patient(connection, patient_id)
        if alert["mhwp_id"] == mhwp_id
    ]

    for alert in alerts:
        created = alert["created_at"][:16].replace("T", " ")
        body = (
            f"Dear {mhwp_name},\n\n"
            f"Alert #{alert['alert_id']} was recorded from a "
            f"{alert['entry_type']} entry on {created}. Please review it in the "
            f"Suicide Warning Alerts section of TherapyLink.\n\n"
            f"Sincerely,\nTherapyLink"
        )
        if not send_real_email(
            mhwp["email"], f"Risk alert for {patient_name}", body
        ):
            print("(The risk alert email could not be sent out, but the alert is saved under the notifications.)")


def send_allocation_removed_emails(
    connection, patient_id, patient_name, old_mhwp_id, old_mhwp_name
):
    subject = "Allocation Removed Notification"

    patient_body = (
        f"Your allocation to {old_mhwp_name} has been removed. "
        f"You will be reallocated to a new MHWP."
    )
    mhwp_body = (
        f"The patient {patient_name} has been removed from your allocation."
    )

    update_email_table(connection, patient_id, subject, patient_body)
    update_email_table(connection, old_mhwp_id, subject, mhwp_body)


def send_allocation_change_emails(
    connection, patient_id, patient_name,
    old_mhwp_id, old_mhwp_name, cancelled, reallocated
):
    if reallocated:
        reason = "of the reallocation"
    else:
        reason = "the patient's allocation has been cancelled"

    dates = format_booking_dates(cancelled)
    subject = "Appointments Cancellation Notification"

    patient_body = (
        f"Your future requested and confirmed booking(s) with {old_mhwp_name} were cancelled "
        f"because {reason}.\n\nCancelled appointments:\n{dates}"
    )
    mhwp_body = (
        f"Future requested and confirmed booking(s) with your patient {patient_name} were cancelled "
        f"because {reason}.\n\nCancelled appointments:\n{dates}"
    )

    update_email_table(connection, patient_id, subject, patient_body)
    update_email_table(connection, old_mhwp_id, subject, mhwp_body)


def change_allocation_for_patient(connection, patient):
    patient_id = patient["user_id"]
    patient_name = patient["name"]
    status = patient["account_status"]
    current_name = patient["mhwp_name"]
    current_id = patient["assigned_practitioner_id"]

    if status != "active":
        print(f"\n{patient_name} is disabled. Re-enable the user before changing the allocation.")
        return False

    mhwps = get_active_mhwps(connection)

    print("\n================================")
    print("       CHANGE ALLOCATION")
    print("================================")
    print(f"\nPatient: {patient_name}")
    print(f"Current MHWP: {current_name or 'None'}")

    if not mhwps:
        print("\nNo active MHWPs are available.")
        return False

    print("\nAvailable MHWPs:\n")

    name_width = max(len("MHWP"), max(len(mhwp["name"]) for mhwp in mhwps))
    leader = "-" * 9

    header = f"{'No.':>4}   {'MHWP':<{name_width}}   {' ' * len(leader)}   Patients"
    print(header)
    print("-" * len(header))

    for number, mhwp in enumerate(mhwps, start=1):
        marker = "   (current)" if mhwp["user_id"] == current_id else ""
        print(
            f"{number:>4}   {mhwp['name']:<{name_width}}   {leader}   "
            f"{mhwp['patient_count']:<2}{marker}".rstrip()
        )

    print("\n- Select an MHWP to reallocate the patient")
    print("▪ Press [R] to remove the current allocation")
    print("▪ Press [B] to go back to the allocation list\n")

    while True:
        choice = input(
            f"Choose an MHWP (1-{len(mhwps)}), [R] or [B]: "
        ).strip().lower()

        if choice == "b":
            print("Allocation not changed.")
            return False

        if choice == "r":
            if current_id is None:
                print(f"{patient_name} already has no MHWP.")
                return False

            new_id = None
            new_name = None
            break

        if choice.isdigit() and 1 <= int(choice) <= len(mhwps):
            mhwp = mhwps[int(choice) - 1]

            if mhwp["user_id"] == current_id:
                print(f"{patient_name} is already allocated to {mhwp['name']}.")
                return False

            new_id = mhwp["user_id"]
            new_name = mhwp["name"]
            break

        print(f"Please enter a number from 1 to {len(mhwps)}, [R] or [B].")

    bookings = []

    if current_id is not None:
        bookings = get_future_bookings_with_mhwp(
            connection, patient_id, current_id
        )

    print("\n================================")
    print("       CONFIRM CHANGE")
    print("================================")
    print(f"Patient:  {patient_name}")
    print(f"From:     {current_name or 'No MHWP'}")
    print(f"To:       {new_name or 'No MHWP'}")

    if bookings:
        print(f"\nBookings that will be cancelled ({len(bookings)}):")
        print("  " + format_booking_dates(bookings).replace("\n", "\n  "))
    elif current_id is not None:
        print("\nNo future bookings will be cancelled.")

    print("\nEmails that will be sent:")

    if bookings:
        print(f"  - Cancellation:    {patient_name}, {current_name}")

    if new_id is None:
        print(f"  - Removal:         {patient_name}, {current_name}")
    else:
        print(f"  - New allocation:  {patient_name}, {new_name}")

    if not confirm_action(
        "\nConfirm change? (y/n): ", back_to="the allocation list"
    ):
        print("Allocation not changed. No changes saved.")
        return False

    try:
        success, cancelled = change_patient_allocation(
            connection, patient_id, new_id
        )
    except (sqlite3.Error, ValueError) as error:
        print(f"Change failed. No changes saved: {error_text(error)}")
        return False

    if not success:
        print("Change failed. Please check that both users are active.")
        return False

    email_admins_about_queued_alerts(connection)

    if new_id is None:
        print(f"Removed the MHWP from {patient_name}.")
    else:
        print(f"Successfully allocated {patient_name} to {new_name}.")

    if cancelled:
        print(f"Cancelled {len(cancelled)} future booking(s) with {current_name}.")

        send_allocation_change_emails(
            connection, patient_id, patient_name,
            current_id, current_name, cancelled,
            reallocated=new_id is not None
        )

    if new_id is None:
        send_allocation_removed_emails(
            connection, patient_id, patient_name, current_id, current_name
        )

    if new_id is not None:
        send_new_allocation_emails(
            connection, patient_id, patient_name, new_id, new_name
        )
        send_open_alert_emails(
            connection, patient_id, patient_name, new_id, new_name
        )

    return success


def show_allocation_menu(connection):
    def get_patients():
        return get_patients_for_allocation_menu(connection)

    def return_row_text(number, patient):
        mhwp = patient["mhwp_name"] or "None"
        return (
            f"{number:<5}{patient['name']:<25}{patient['username']:<14}"
            f"{patient['account_status']:<12}{mhwp}"
        )

    def change_allocation(patient):
        change_allocation_for_patient(connection, patient)

        input("\nPress Enter to continue...")

    show_paged_list(
        load_items=get_patients,
        screen_title="MANAGE ALLOCATIONS",
        column_titles=f"{'No':<5}{'Patient':<25}{'Username':<14}{'Status':<12}{'MHWP'}",
        make_row_text=return_row_text,
        open_item=change_allocation,
        item_name="patient",
        back_to="the Admin menu",
        search_columns=("name", "mhwp_name", "username"),
    )


def count_text(count, label):
    return f"{count} {label} risk alert{'' if count == 1 else 's'}"


def alert_summary_line(connection):
    alerts = get_open_alerts(connection)
    overdue = sum(1 for alert in alerts if alert["kind"] == "overdue")
    unallocated = sum(1 for alert in alerts if alert["kind"] == "unallocated")

    line = (
        f"{count_text(overdue, 'overdue')}. "
        f"{count_text(unallocated, 'unallocated')}."
    )

    if overdue + unallocated == 0:
        return line

    return (
        f"URGENT: {overdue + unallocated} risk alert(s) need attention.\n" + line
    )


def format_action_time(saved_time):
    return datetime.fromisoformat(saved_time).strftime("%d %b %H:%M")


def handled_text(action, saved_time):
    if not action:
        return "-"
    return f"{action.capitalize()} {format_action_time(saved_time)}"


def seen_text(acknowledged_at):
    if not acknowledged_at:
        return "Not seen"
    return format_action_time(acknowledged_at)


def open_risk_alert(connection, alert):
    patient_id = alert["patient_id"]
    patient_name = alert["patient_name"]
    patient_username = alert["patient_username"]
    created_at = alert["created_at"]
    kind = alert["kind"]
    mhwp_id = alert["mhwp_id"]
    mhwp_name = alert["mhwp_name"]
    mhwp_username = alert["mhwp_username"]
    mhwp_email = alert["mhwp_email"]
    handled = {
        "action": alert["admin_action"],
        "at": alert["admin_action_at"],
    }

    def show_header():
        print("\n================================")
        print("          RISK ALERT")
        print("================================")
        print(f"{'Patient:':<10}{patient_name}")
        print(f"{'Username:':<10}{patient_username}")
        print(f"{'Created:':<10}{created_at}")

        if kind == "unallocated":
            print(f"{'Status:':<10}Unallocated (patient has no MHWP)")
        else:
            if kind == "overdue":
                print(f"{'Status:':<10}Overdue (open with {mhwp_name})")
            else:
                print(f"{'Status:':<10}Open with {mhwp_name}")
            print(f"{'Seen:':<10}{seen_text(alert['acknowledged_at'])}")

        if handled["action"]:
            print(
                f"{'Handled:':<10}"
                f"{handled_text(handled['action'], handled['at'])}"
            )

    message = ""

    while True:
        clear_screen()
        show_header()
        if message:
            print(message)
            message = ""

        if kind == "overdue":
            print("\n[C] Contact the MHWP")
        print("[A] Allocate the patient")
        print("\nPress [B] to go back to the risk alert list\n")

        choices = "C, A or B" if kind == "overdue" else "A or B"
        action = input(f"Choose {choices}: ").strip().lower()

        if action == "b":
            return False

        elif action == "c" and kind == "overdue":
            message = (
                f"\nMHWP:     {mhwp_name}\n"
                f"Username: {mhwp_username}\n"
                f"Email:    {mhwp_email}"
            )

            if handled["action"] == "contacted":
                print(message)
                print(
                    f"\nAn email was already sent to {mhwp_name} on "
                    f"{format_action_time(handled['at'])}."
                )
                if not confirm_action(
                    "\nSend another email? (y/n): ", back_to="this alert"
                ):
                    message += "\n\nNo new email was sent."
                    continue

            sent = update_email_table(
                connection, mhwp_id,
                "Overdue Risk Alert Needs Your Attention",
                f"An admin asks you to review an overdue risk alert "
                f"for your patient {patient_name}. The alert was created "
                f"on {created_at[:16].replace('T', ' ')}.",
                show_warning=False
            )
            record_admin_alert_handling(connection, alert["alert_id"], "contacted")
            handled["action"] = "contacted"
            handled["at"] = datetime.now().isoformat(timespec="seconds")

            if sent:
                message += f"\n\nA risk alert email was sent to {mhwp_name}."
            else:
                message += (
                    f"\n\nThe email to {mhwp_name} could not be sent out, "
                    f"but it is saved under the notifications."
                )

        elif action == "a":
            patients = [
                patient for patient in get_patients_for_allocation_menu(connection)
                if patient["user_id"] == patient_id
            ]

            change_allocation_for_patient(connection, patients[0])
            input("\nPress Enter to continue...")
            return False

        else:
            message = f"\nPlease enter {choices}."


def show_risk_alerts(connection):
    def get_alerts():
        return get_open_alerts(connection)

    def return_row_text(number, alert):
        if alert["kind"] == "unallocated":
            seen = "-"
        elif alert["acknowledged_at"]:
            seen = "Yes"
        else:
            seen = "No"

        return (
            f"{number:<5}{alert['patient_name']:<25}{alert['patient_username']:<14}"
            f"{alert['created_at'][:16].replace('T', ' '):<18}"
            f"{alert['kind']:<13}"
            f"{seen:<6}"
            f"{handled_text(alert['admin_action'], alert['admin_action_at'])}"
        )

    show_paged_list(
        load_items=get_alerts,
        screen_title="RISK ALERTS",
        column_titles=(
            f"{'No':<5}{'Patient':<25}{'Username':<14}"
            f"{'Created':<18}{'Type':<13}{'Seen':<6}{'Handled'}"
        ),
        make_row_text=return_row_text,
        open_item=lambda alert: open_risk_alert(connection, alert),
        item_name="risk alert",
        back_to="the Admin menu",
        search_columns=("patient_name", "patient_username"),
        action_text="open",
        search_hint="patient name or username",
    )


# Display the main Admin menu
def admin_menu(connection, admin_id):
    while True:
        print(
            "\n================================\n"
            "          ADMIN MENU\n"
            "================================\n"
        )
        print(alert_summary_line(connection) + "\n")
        print(
            "1. Manage Users\n"
            "2. Manage Allocations\n"
            "3. Manage Risk Alerts\n"
            "4. View Reports\n"
            "5. Log Out\n"
        )

        choice = input("Choose an option [1-5]: ").strip()

        if choice == "1":
            clear_screen()
            while True:
                print(
                    "\n================================\n"
                    "          MANAGE USERS\n"
                    "================================\n"
                    "1. Patients\n"
                    "2. MHWPs\n"
                )


                print("\nPress [B] to go back to the Admin menu\n")
                action = input("Choose an option [1-2]: ").strip().lower()

                if action == "1":
                    show_users_by_role(connection, "patient")

                elif action == "2":
                    show_users_by_role(connection, "practitioner")

                elif action == "b":
                    clear_screen()
                    break

                else:
                    print("Please enter [1], [2] or [B].")


        elif choice == "2":
            show_allocation_menu(connection)

        elif choice == "3":
            show_risk_alerts(connection)

        elif choice == "4":
            from admin_reports import screen_reports

            screen_reports(connection)

        elif choice == "5":
            print("You have been logged out.")
            return

        else:
            print("Please enter a number from [1-5].")