# TherapyLink: installation and running

- Install **Python 3.14**, the Python version used for testing. Internet access is required to download the dependency from the Python Package Index (PyPI).

- Download and extract the project, or clone the repository. Open a terminal in `COMP0066_GroupProject`, the folder containing `main.py` and `requirements.txt`.

- On **macOS/Linux**, create and activate a virtual environment, install the dependency and launch the application:

  ```bash
  python3.14 -m venv .venv
  source .venv/bin/activate
  python -m pip install -r requirements.txt
  python main.py
  ```

- On **Windows PowerShell**, create a virtual environment and use its Python executable directly:

  ```powershell
  py -3.14 -m venv .venv
  .\.venv\Scripts\python.exe -m pip install -r requirements.txt
  .\.venv\Scripts\python.exe main.py
  ```

- The dependency file contains `plotext==6.1.0`, which provides the terminal mood charts. Python's built-in modules, including `sqlite3`, `datetime` and `calendar`, need no separate installation.

- The first launch automatically creates `therapy_link.db`, the database tables and sample data. No separate database server is required. Launch the application from the project folder so it uses the intended database file.

- Choose **Login** and use one of the sample accounts below. For each account, leave the password blank and press Enter. The password prompt does not display typed characters.

  | Role | Username | Password |
  | --- | --- | --- |
  | Administrator | `admin` | Blank; press Enter |
  | Practitioner | `mhwp1` | Blank; press Enter |
  | Patient | `patient1` | Blank; press Enter |

- Use a terminal that supports colour, such as the VS Code Terminal panel, to display the mood charts. Select **3** at the main menu to quit.

- Real email delivery is optional. It requires valid sender configuration in `sending_emails.py` and the `THERAPYLINK_SMTP_TOKEN` environment variable. Without SMTP credentials, email notifications are still stored inside the application. Do not put working SMTP credentials in this guide.

- For subsequent launches on **macOS/Linux**, open the project folder and run:

  ```bash
  source .venv/bin/activate
  python main.py
  ```

- For subsequent launches on **Windows PowerShell**, open the project folder and run:

  ```powershell
  .\.venv\Scripts\python.exe main.py
  ```

## Verification

- Tested with Python **3.14.7** in an isolated environment containing **plotext 6.1.0**, with NumPy, pandas, python-dateutil and tzdata absent.
- Passed checks for fresh database creation, repeat startup, authentication for the three sample accounts, patient and practitioner calendars, a calendar month boundary, available appointment slots, mood chart rendering and database integrity.
- The test session could not resolve PyPI's address, so a fresh package download could not be verified. Runtime checks used a copy of the already-installed plotext package. Verify `python -m pip install -r requirements.txt` on another laptop before submission.
- Windows was not tested. Some practitioner screens currently use `clear`, a macOS/Linux command, which may display screen-clearing errors on Windows.
- These checks cover setup and the listed features; they are not a complete test of every application workflow.
