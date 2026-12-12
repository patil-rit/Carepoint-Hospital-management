from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from database import get_db
import os

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "change-this-secret-key")

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in first.", "warning")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def admin_required(fn):
    @wraps(fn)
    @login_required
    def wrapper(*args, **kwargs):
        if session.get("role") != "admin":
            flash("Administrator access required.", "danger")
            return redirect(url_for("dashboard"))
        return fn(*args, **kwargs)
    return wrapper

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form["name"].strip()
        email = request.form["email"].strip().lower()
        password = request.form["password"]
        if not name or not email or len(password) < 8:
            flash("Enter all details. Password must be at least 8 characters.", "danger")
            return redirect(url_for("register"))
        db = get_db()
        cur = db.cursor()
        try:
            cur.execute("INSERT INTO users(name,email,password_hash,role) VALUES(%s,%s,%s,'patient')",
                        (name, email, generate_password_hash(password)))
            db.commit()
            flash("Account created. Please log in.", "success")
            return redirect(url_for("login"))
        except Exception:
            db.rollback()
            flash("Email may already be registered.", "danger")
        finally:
            cur.close()
            db.close()
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"].strip().lower()
        password = request.form["password"]
        db = get_db()
        cur = db.cursor(dictionary=True)
        cur.execute("SELECT * FROM users WHERE email=%s", (email,))
        user = cur.fetchone()
        cur.close()
        db.close()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["name"] = user["name"]
            session["role"] = user["role"]
            return redirect(url_for("dashboard"))
        flash("Invalid email or password.", "danger")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))

@app.route("/dashboard")
@login_required
def dashboard():
    db = get_db()
    cur = db.cursor(dictionary=True)
    if session["role"] == "admin":
        cur.execute("SELECT COUNT(*) AS n FROM patients"); patients = cur.fetchone()["n"]
        cur.execute("SELECT COUNT(*) AS n FROM doctors WHERE active=1"); doctors = cur.fetchone()["n"]
        cur.execute("SELECT COUNT(*) AS n FROM appointments"); appointments = cur.fetchone()["n"]
        cur.execute("SELECT COUNT(*) AS n FROM invoices"); invoices = cur.fetchone()["n"]
        stats = {"patients": patients, "doctors": doctors, "appointments": appointments, "invoices": invoices}
        cur.execute("""SELECT a.id,a.visit_date,a.visit_time,a.status,p.full_name AS patient,
                       d.full_name AS doctor FROM appointments a JOIN patients p ON p.id=a.patient_id
                       JOIN doctors d ON d.id=a.doctor_id ORDER BY a.visit_date DESC,a.visit_time DESC LIMIT 8""")
        recent = cur.fetchall()
        cur.close(); db.close()
        return render_template("admin_dashboard.html", stats=stats, recent=recent)
    cur.execute("SELECT * FROM patients WHERE user_id=%s", (session["user_id"],))
    patient = cur.fetchone()
    appointments = []
    if patient:
        cur.execute("""SELECT a.*,d.full_name AS doctor,d.specialization FROM appointments a
                       JOIN doctors d ON d.id=a.doctor_id WHERE a.patient_id=%s
                       ORDER BY a.visit_date DESC,a.visit_time DESC""", (patient["id"],))
        appointments = cur.fetchall()
    cur.execute("SELECT * FROM doctors WHERE active=1 ORDER BY full_name")
    doctors = cur.fetchall()
    cur.close(); db.close()
    return render_template("patient_dashboard.html", patient=patient, appointments=appointments, doctors=doctors)

@app.route("/patient/profile", methods=["GET", "POST"])
@login_required
def patient_profile():
    db = get_db()
    cur = db.cursor(dictionary=True)
    cur.execute("SELECT * FROM patients WHERE user_id=%s", (session["user_id"],))
    patient = cur.fetchone()
    if request.method == "POST":
        data = (request.form["full_name"].strip(), request.form.get("dob") or None,
                request.form.get("gender") or None, request.form.get("phone") or None,
                request.form.get("blood_group") or None, request.form.get("address") or None,
                session["user_id"])
        if patient:
            cur.execute("""UPDATE patients SET full_name=%s,dob=%s,gender=%s,phone=%s,
                           blood_group=%s,address=%s WHERE user_id=%s""", data)
        else:
            cur.execute("""INSERT INTO patients(full_name,dob,gender,phone,blood_group,address,user_id)
                           VALUES(%s,%s,%s,%s,%s,%s,%s)""", data)
        db.commit()
        cur.close(); db.close()
        flash("Patient profile saved.", "success")
        return redirect(url_for("patient_profile"))
    cur.close(); db.close()
    return render_template("patient_profile.html", patient=patient)

@app.route("/appointments/book", methods=["POST"])
@login_required
def book_appointment():
    if session["role"] == "admin":
        flash("Use the patient account to book an appointment.", "warning")
        return redirect(url_for("dashboard"))
    db = get_db()
    cur = db.cursor(dictionary=True)
    cur.execute("SELECT id FROM patients WHERE user_id=%s", (session["user_id"],))
    patient = cur.fetchone()
    if not patient:
        cur.close(); db.close()
        flash("Complete your patient profile before booking.", "warning")
        return redirect(url_for("patient_profile"))
    try:
        cur.execute("""INSERT INTO appointments(patient_id,doctor_id,visit_date,visit_time,reason,status)
                       VALUES(%s,%s,%s,%s,%s,'Pending')""",
                    (patient["id"], request.form["doctor_id"], request.form["visit_date"],
                     request.form["visit_time"], request.form.get("reason","").strip()))
        db.commit()
        flash("Appointment request submitted.", "success")
    except Exception:
        db.rollback()
        flash("Unable to book appointment. Check the selected details.", "danger")
    finally:
        cur.close(); db.close()
    return redirect(url_for("dashboard"))

@app.route("/admin/doctors", methods=["GET", "POST"])
@admin_required
def doctors():
    db = get_db()
    cur = db.cursor(dictionary=True)
    if request.method == "POST":
        cur.execute("""INSERT INTO doctors(full_name,specialization,phone,email,consultation_fee)
                       VALUES(%s,%s,%s,%s,%s)""",
                    (request.form["full_name"], request.form["specialization"],
                     request.form.get("phone"), request.form.get("email"),
                     request.form.get("consultation_fee") or 0))
        db.commit()
        flash("Doctor added.", "success")
        cur.close(); db.close()
        return redirect(url_for("doctors"))
    cur.execute("SELECT * FROM doctors ORDER BY full_name")
    rows = cur.fetchall()
    cur.close(); db.close()
    return render_template("doctors.html", doctors=rows)

@app.route("/admin/appointments")
@admin_required
def appointments():
    db = get_db()
    cur = db.cursor(dictionary=True)
    cur.execute("""SELECT a.*,p.full_name AS patient,d.full_name AS doctor FROM appointments a
                   JOIN patients p ON p.id=a.patient_id JOIN doctors d ON d.id=a.doctor_id
                   ORDER BY a.visit_date DESC,a.visit_time DESC""")
    rows = cur.fetchall()
    cur.close(); db.close()
    return render_template("appointments.html", appointments=rows)

@app.route("/admin/appointment/<int:appointment_id>/status", methods=["POST"])
@admin_required
def update_appointment(appointment_id):
    status = request.form["status"]
    if status not in ("Pending", "Confirmed", "Completed", "Cancelled"):
        flash("Invalid appointment status.", "danger")
        return redirect(url_for("appointments"))
    db = get_db()
    cur = db.cursor()
    cur.execute("UPDATE appointments SET status=%s WHERE id=%s", (status, appointment_id))
    db.commit()
    cur.close(); db.close()
    flash("Appointment status updated.", "success")
    return redirect(url_for("appointments"))

@app.route("/admin/patients")
@admin_required
def patients():
    db = get_db()
    cur = db.cursor(dictionary=True)
    cur.execute("SELECT * FROM patients ORDER BY created_at DESC")
    rows = cur.fetchall()
    cur.close(); db.close()
    return render_template("patients.html", patients=rows)

@app.route("/admin/billing", methods=["GET", "POST"])
@admin_required
def billing():
    db = get_db()
    cur = db.cursor(dictionary=True)
    if request.method == "POST":
        cur.execute("""INSERT INTO invoices(patient_id,description,amount,payment_status)
                       VALUES(%s,%s,%s,'Unpaid')""",
                    (request.form["patient_id"], request.form["description"], request.form["amount"]))
        db.commit()
        flash("Invoice created.", "success")
        cur.close(); db.close()
        return redirect(url_for("billing"))
    cur.execute("SELECT id,full_name FROM patients ORDER BY full_name")
    patient_rows = cur.fetchall()
    cur.execute("""SELECT i.*,p.full_name AS patient FROM invoices i
                   JOIN patients p ON p.id=i.patient_id ORDER BY i.created_at DESC""")
    invoices = cur.fetchall()
    cur.close(); db.close()
    return render_template("billing.html", patients=patient_rows, invoices=invoices)

@app.route("/admin/invoice/<int:invoice_id>/paid", methods=["POST"])
@admin_required
def mark_paid(invoice_id):
    db = get_db()
    cur = db.cursor()
    cur.execute("UPDATE invoices SET payment_status='Paid' WHERE id=%s", (invoice_id,))
    db.commit()
    cur.close(); db.close()
    flash("Invoice marked as paid.", "success")
    return redirect(url_for("billing"))

if __name__ == "__main__":
    app.run(debug=True)
