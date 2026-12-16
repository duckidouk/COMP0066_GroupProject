# GRP006 THERAPYLINK: How to install and run

- The aplication was tested and run on **Python 3.14**. Please install this version of python. 


- Installation for **macOS/Linux**: 
   You want to create + activate a virtual environment. Install the dependency and launch the application:


CODE BELOW: 

  ```bash
  python3.14 -m venv .venv
  source .venv/bin/activate
  python -m pip install -r requirements.txt
  python main.py
  ```

- Installation for **Windows PowerShell**: 
  You want to create a virtual environment and then use its Python executable directly:

CODE BELOW:
  ```powershell
  py -3.14 -m venv .venv
  .\.venv\Scripts\python.exe -m pip install -r requirements.txt
  .\.venv\Scripts\python.exe main.py
  ```

- The dependency *requirement.txt* file contains `plotext==6.1.0` this provides the terminal mood charts.

- The first launch via **main.py** automatically creates `therapy_link.db`. This is the database tables and sample data. 

- Real email delivery is optional. It requires valid sender configuration in `sending_emails.py` and the `THERAPYLINK_SMTP_TOKEN` environment variable.

Email configuration: 
Run export THERAPYLINK_SMTP_TOKEN="tmwyrwiptbxtmltm” in terminal 

Amend the email address in sending_emails.py (line 14) to receive the Cancellation/Confirmation/Suicide Alert email