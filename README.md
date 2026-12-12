# CarePoint Hospital Management System

A beginner-friendly academic project built with Python Flask, MySQL, HTML and CSS.

## Features
- Patient registration, login and profile management
- Admin dashboard with patient, doctor, appointment and invoice counts
- Doctor directory management
- Appointment booking and status updates
- Patient list
- Invoice creation and paid/unpaid tracking

## Requirements
- Python 3.10+
- MySQL Server and MySQL Workbench
- VS Code (recommended)

## Setup on Windows
1. Extract the ZIP and open the folder in VS Code.
2. Open a terminal in the project folder.
3. Create and activate a virtual environment:

   ```powershell
   python -m venv venv
   venv\Scripts\activate
   ```

4. Install dependencies:

   ```powershell
   pip install -r requirements.txt
   ```

5. In MySQL Workbench, open and execute `database/hospital.sql`.
6. Set database environment variables in the same PowerShell terminal (replace the password):

   ```powershell
   $env:DB_HOST="localhost"
   $env:DB_USER="root"
   $env:DB_PASSWORD="your_mysql_password"
   $env:DB_NAME="hospital_db"
   $env:SECRET_KEY="use-a-long-random-secret"
   ```

7. Start the app:

   ```powershell
   python app.py
   ```

8. Open http://127.0.0.1:5000

## Create an admin account
1. Register an account using the website.
2. Run this SQL in MySQL Workbench, replacing the email:

   ```sql
   USE hospital_db;
   UPDATE users SET role='admin' WHERE email='admin@example.com';
   ```
3. Log out and log back in. The admin dashboard and admin navigation will appear.

## Important
This is a learning/demo project, not a production-ready hospital system. Do not enter real patient medical information. Before real deployment, add role-specific authorization, audit logs, CSRF protection, input validation, secure secret management, backups, encryption, privacy/legal compliance, and professional security review. Billing only tracks invoice status; it does not process online payments. This starter does not yet include prescriptions, lab reports, pharmacy, inpatient/bed management, or medical-record workflows.
