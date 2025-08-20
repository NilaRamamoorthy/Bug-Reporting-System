from flask import Flask, render_template, request, redirect, url_for, flash, session
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, login_user, login_required, logout_user, current_user, UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import os

# ---------------- Setup ----------------
app = Flask(__name__)
app.config['SECRET_KEY'] = 'bugsecretkey'

# Absolute path for DB to avoid OneDrive / relative path issues
basedir = os.path.abspath(os.path.dirname(__file__))
db_path = os.path.join(basedir, 'instance', 'app.db')
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + db_path
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Ensure instance folder exists
if not os.path.exists(os.path.join(basedir, 'instance')):
    os.makedirs(os.path.join(basedir, 'instance'))

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

# ---------------- Models ----------------
class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    bugs = db.relationship('Bug', backref='owner', lazy=True, cascade='all, delete-orphan')

class Bug(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    date = db.Column(db.Date, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

# ---------------- Login Loader ----------------
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# ---------------- Auto-create DB ----------------
with app.app_context():
    if not os.path.exists(db_path):
        db.create_all()
        print("✅ Database created at", db_path)

# ---------------- Routes ----------------
@app.route("/")
def home():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))

# ----- Register -----
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]

        if len(password) < 8:
            flash("Password must be at least 8 characters.", "danger")
            return redirect(url_for("register"))

        if User.query.filter_by(username=username).first():
            flash("Username already exists.", "danger")
            return redirect(url_for("register"))

        hashed_pw = generate_password_hash(password)
        user = User(username=username, password=hashed_pw)
        db.session.add(user)
        db.session.commit()
        flash("Registered successfully! Please login.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")

# ----- Login -----
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]

        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password, password):
            login_user(user)
            flash(f"Welcome, {user.username}!", "success")
            return redirect(url_for("dashboard"))
        flash("Invalid credentials.", "danger")

    return render_template("login.html")

# ----- Logout -----
@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("Logged out.", "info")
    return redirect(url_for("login"))

# ----- Dashboard -----
@app.route("/dashboard")
@login_required
def dashboard():
    bugs = Bug.query.filter_by(user_id=current_user.id).order_by(Bug.date.desc()).all()
    last_bug = session.get("last_bug", None)
    return render_template("dashboard.html", bugs=bugs, last_bug=last_bug)

# ----- Submit Bug -----
@app.route("/submit_bug", methods=["GET", "POST"])
@login_required
def submit_bug():
    if request.method == "POST":
        title = request.form["title"].strip()
        description = request.form["description"].strip()

        if not title or not description:
            flash("Title and description are required.", "danger")
            return redirect(url_for("submit_bug"))

        bug = Bug(
            title=title,
            description=description,
            date=datetime.today().date(),
            user_id=current_user.id
        )
        db.session.add(bug)
        db.session.commit()

        session["last_bug"] = title  # store last submitted title
        flash("Bug submitted successfully!", "success")
        return redirect(url_for("dashboard"))

    return render_template("submit_bug.html")

# ----- Run App -----
if __name__ == "__main__":
    app.run(debug=False)
