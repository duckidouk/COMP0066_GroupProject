import math
import sqlite3
from datetime import datetime

from admin_db import (
    change_patient_allocation,
    delete_user,
    disable_user,
    email_used_by_other_user,
    enable_user,
    get_active_mhwps,
    get_disable_impact,
    get_future_bookings_with_mhwp,
    get_mhwp_patient_counts,
    get_mhwp_weekly_bookings,
    get_patient_allocations,
    get_patients_for_allocation_menu,
    get_user_details,
    get_user_statuses,
    get_users_for_edit,
    get_weekly_booking_totals,
    update_user_detail,
)
from admin_reports import screen_reports
from sending_emails import update_email_table
from utils import (
    clear_screen,
    is_valid_date_of_birth,
    is_valid_email,
    is_valid_name,
)

# Check that the Admin selects a valid menu number

def choose_number(prompt, maximum, back_to="the previous screen"):
    print(f"\nPress [B] to go back to {back_to}")

    while True:
        choice = input(prompt).strip()

        if choice.lower() == "b":
            return 0

        if choice.isdigit() and 1 <= int(choice) <= maximum:
            return int(choice)

        print(f"Please enter a number [1 - {maximum}], or B.")

# Ask the Admin to confirm an action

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

# A3 - Ask for a new value and validate it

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
            valid = 2 <= len(value) <= 60 and is_valid_name(value)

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
        else:
            print("Invalid value. Please try again.")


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

    details = get_user_details(connection, selected_user[0])
    old_value = details[field_number - 1]

    print(f"\nSelected field: {selected_field}")
    print(f"Current value: {readable_value(field_number, old_value)}")


    # Step 7 - Ask for a new, valid value
    new_value = ask_new_value(connection, selected_user[0], field_number)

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
    confirmed = confirm_action("\nDelete? (y/n): ", back_to="the user menu")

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

    if selected_user[2] == "practitioner":
        print(f"- Unallocate {len(patients)} patient(s): {names or 'None'}")
    elif patients:
        print("- Remove their allocation to an MHWP")

    confirmed = confirm_action("\nContinue? (y/n): ", back_to="the user menu")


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



# A5 - Re-enable the selected user
def show_enable_user(connection, selected_user):
    print("\n================================")
    print("         RE-ENABLE USER")
    print("================================")

    print(f"\nSelected: {selected_user[1]} ({selected_user[2]})")

    print(f"\nRe-enabling {selected_user[1]} will:")
    print("- Make the account active again")
    print("- Not restore past allocations or cancelled bookings")

    confirmed = confirm_action("\nContinue? (y/n): ", back_to="the user menu")

    if not confirmed:
        print("Action cancelled. No changes saved.")
        return False

    try:
        success = enable_user(connection, selected_user[0])
    except sqlite3.Error as error:
        print(f"Unable to re-enable this user: {error}")
        return False

    if success:
        print(f"Successfully re-enabled {selected_user[1]}.")
        return True
    else:
        print("Unable to re-enable this user.")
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

    print("\nALLOCATIONS\n")

    allocated = [
        (patient[0], patient[1])
        for patient in patients
        if patient[1] is not None
    ]

    print_table(["Patient", "MHWP"], allocated)

    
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


# Shows 10 items per page.
# The admin can move between pages, jump to a page, or pick an item.
def show_paged_list(
    load_items, screen_title, column_titles, make_row_text, open_item,
    item_name, back_to, search_columns=(1,)
):
    page_size = 10
    page = 1
    search = ""  # the text the Admin searched for
    all_items = load_items()

    # Keep the items where any search column contains the search text
    def apply_search():
        if not search:
            return all_items
        return [
            item for item in all_items
            if any(search in str(item[col] or "").lower() for col in search_columns)
        ]

    items = apply_search()
    clear_next = True  # False when a message is on screen that the Admin must still read

    while True:
        if clear_next:
            clear_screen()
        clear_next = True

        if not items: # not items is true when the list is empty
            if search:
                print(f"No {item_name}s match '{search}'.")
                search = ""
                items = apply_search()
                page = 1
                clear_next = False
                continue
            print(f"No {item_name}s found.")
            return

        # math.ceil rounds up to the next whole number
        total_pages = math.ceil(len(items) / page_size) # len(items) = the number of items
        page = min(page, total_pages)  # chooses the smaller one because the list may be shorter after a reload

        start = (page - 1) * page_size
        page_items = items[start:start + page_size]

        print("\n================================")
        print(f"       {screen_title}")
        print("================================")
        print(f"Page {page} of {total_pages}")
        if search:
            print(f"Showing {len(items)} of {len(all_items)} for '{search}'")
        print()
        print(column_titles)

        for number, item in enumerate(page_items, start + 1):
            print(make_row_text(number, item))

        print(f"\nType a row number to edit a {item_name}\n")
        print("Pages:   [N] next page    [P] previous page    or type 'page 3'")
        print("Search:  type 's riley' to search by name or username")
        if search:
            print("Search:  [C] clear the search")
        print(f"Leave:   [B] back to {back_to}\n")

        choice = input(f"Enter a {item_name} number or a key: ").strip().lower()

        if choice == "b":
            clear_screen()
            return

        elif choice == "n":
            if page < total_pages:
                page += 1
            else:
                print("You are already on the last page.")
                clear_next = False

        elif choice == "p":
            if page > 1:
                page -= 1
            else:
                print("You are already on the first page.")
                clear_next = False

        elif choice == "c" and search:
            search = ""
            items = apply_search()
            page = 1

        elif choice.startswith("s "):  # for example "s riley"
            text = choice[2:].strip()
            if text:
                search = text
                items = apply_search()
                page = 1
            else:
                print("Please enter some text to search for.")
                clear_next = False

        elif choice.startswith("page"):  # for example "page 3"
            page_text = choice[4:].strip()
            if not page_text.isdigit():
                print("Please enter a valid key.")
                clear_next = False
            elif 1 <= int(page_text) <= total_pages:
                page = int(page_text)
            else:
                print(f"Please enter a page from 1 to {total_pages}.")
                clear_next = False

        elif choice.isdigit():
            number = int(choice)
            if start < number <= start + len(page_items):
                if open_item(items[number - 1]):
                    return
                all_items = load_items()  # reload so the screen shows changes
                items = apply_search()
            else:
                print("Please choose a number shown on this page.")
                clear_next = False

        else:
            print(f"Please enter a {item_name} number or enter a valid key.")
            clear_next = False


# Display patients or practitioners, 10 per page
def show_users_by_role(connection, role):
    def get_users():
        return [
            user for user in get_users_for_edit(connection)
            if user[2] == role
        ]

    def show_row(number, user):
        return f"{number:<5}{user[1]:<25}{user[4]:<20}{user[3]}"

    # Returns True when the user list should close (after a delete or disable)
    def open_user(selected_user):
        def show_header():
            print("\n================================")
            print(f"       {selected_user[1]}")
            print("================================")
            print(f"{'Username:':<11}{selected_user[4]}")
            print(f"{'Role:':<11}{selected_user[2]}")
            print(f"{'Status:':<11}{selected_user[3]}")

        clear_screen()
        show_header()

        while True:
            if selected_user[3] == "active":
                print("\n1. Edit details")
            else:
                print("\n1. Edit details (not available while disabled)")

            print("2. Delete user")

            if selected_user[3] == "active":
                print("3. Disable user")
            else:
                print("3. Re-enable user")

            print("\nPress [B] to go back to the user list\n")

            action = input("Choose an option [1-3] or [B]: ").strip().lower()

            if action == "b":
                return False

            elif action == "1":
                show_users_for_edit(connection, selected_user)

                # Load the user again so the name and status are up to date
                for user in get_users():
                    if user[0] == selected_user[0]:
                        selected_user = user
                show_header()

            elif action == "2":
                if show_delete_user(connection, selected_user):
                    return True

            elif action == "3":
                if selected_user[3] == "active":
                    if show_disable_user(connection, selected_user):
                        return True
                elif show_enable_user(connection, selected_user):
                    # Load the user again so the status is up to date
                    for user in get_users():
                        if user[0] == selected_user[0]:
                            selected_user = user
                    show_header()

            else:
                print("Please enter 1, 2, 3 or B.")

    show_paged_list(
        load_items=get_users,
        screen_title=f"{role.upper()}S",
        column_titles=f"{'No':<5}{'Name':<25}{'Username':<20}{'Status'}",
        make_row_text=show_row,
        open_item=open_user,
        item_name="user",
        back_to="Manage Users",
        search_columns=(1, 4)  # name and username
    )



# Write the bookings as a list
def format_booking_dates(bookings):
    lines = []

    for booking in bookings:
        when = datetime.fromisoformat(booking[1])
        lines.append(f"- {when:%A %d %B %Y} at {when:%H:%M}")

    return "\n".join(lines)


# Email the patient and the new MHWP about the new allocation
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


# Email the patient and the old MHWP about the removed allocation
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


# Email the patient and the old MHWP about the cancelled bookings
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
        f"Your future booking(s) with {old_mhwp_name} were cancelled "
        f"because {reason}.\n\nCancelled appointments:\n{dates}"
    )
    mhwp_body = (
        f"Future booking(s) with your patient {patient_name} were cancelled "
        f"because {reason}.\n\nCancelled appointments:\n{dates}"
    )

    update_email_table(connection, patient_id, subject, patient_body)
    update_email_table(connection, old_mhwp_id, subject, mhwp_body)


# Allocate or remove the allocation
def change_allocation_for_patient(connection, patient):
    patient_id = patient[0]
    patient_name = patient[1]
    status = patient[2]
    current_name = patient[3]
    current_id = patient[4]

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

    for number, mhwp in enumerate(mhwps, start=1):
        marker = "  (current)" if mhwp[0] == current_id else ""
        print(f"{number}. {mhwp[1]}{marker}")

    print("\n- Select an MHWP to reallocate the patient")
    print("▪ Press [R] to remove the current allocation")
    print("▪ Press [B] to go back to the allocation list\n")

    # Choose a new MHWP, remove the allocation, or cancel
    while True:
        choice = input(
            f"Choose an MHWP (1-{len(mhwps)}), R or B: "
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

            if mhwp[0] == current_id:
                print(f"{patient_name} is already allocated to {mhwp[1]}.")
                return False

            new_id = mhwp[0]
            new_name = mhwp[1]
            break

        print(f"Please enter a number from 1 to {len(mhwps)}, R or B.")

    # Show the change and ask the Admin to confirm
    bookings = []

    # The future bookings with the old MHWP will be cancelled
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

    # Save the change
    try:
        success, cancelled = change_patient_allocation(
            connection, patient_id, new_id
        )
    except (sqlite3.Error, ValueError) as error:
        print(f"Change failed. No changes saved: {error}")
        return False

    if not success:
        print("Change failed. Please check that both users are active.")
        return False

    if new_id is None:
        print(f"Removed the MHWP from {patient_name}.")
    else:
        print(f"Successfully allocated {patient_name} to {new_name}.")

    # Tell the patient and the old MHWP about the cancelled bookings
    if cancelled:
        print(f"Cancelled {len(cancelled)} future booking(s) with {current_name}.")

        send_allocation_change_emails(
            connection, patient_id, patient_name,
            current_id, current_name, cancelled,
            reallocated=new_id is not None
        )

    # Tell the patient and the old MHWP that the allocation was removed
    if new_id is None:
        send_allocation_removed_emails(
            connection, patient_id, patient_name, current_id, current_name
        )

    # Tell the patient and the new MHWP about the new allocation
    if new_id is not None:
        send_new_allocation_emails(
            connection, patient_id, patient_name, new_id, new_name
        )

    return success


# Display all patients and their allocated MHWPs
def show_allocation_menu(connection):
    def get_patients():
        return get_patients_for_allocation_menu(connection)

    def show_row(number, patient):
        mhwp = patient[3] or "None"
        return f"{number:<5}{patient[1]:<25}{patient[5]:<14}{patient[2]:<12}{mhwp}"

    def change_allocation(patient):
        change_allocation_for_patient(connection, patient)

        # The list clears the screen next, so let the Admin read the result first
        input("\nPress Enter to continue...")

    show_paged_list(
        load_items=get_patients,
        screen_title="MANAGE ALLOCATIONS",
        column_titles=f"{'No':<5}{'Patient':<25}{'Username':<14}{'Status':<12}{'MHWP'}",
        make_row_text=show_row,
        open_item=change_allocation,
        item_name="patient",
        back_to="the Admin menu",
        search_columns=(1, 3, 5)  # patient name, MHWP name and username
    )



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
                    print("Please enter 1, 2 or B.")


        elif choice == "2":
            show_allocation_menu(connection)

        elif choice == "3":
            screen_reports(connection)

        elif choice == "4":
            print("You have been logged out.")
            return

        else:
            print("Please enter a number from [1-4].")
