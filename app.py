import sqlite3
from flask import Flask, render_template, request, redirect, url_for, session, flash, g
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = 'super_secret_key_for_studytrack' # for session security
DATABASE = 'studytrack.db'

# creating database connection function
def get_db():
    db = getattr(g, '_database', None)
    if db is None:
        db = g._database = sqlite3.connect(DATABASE)
        db.row_factory = sqlite3.Row
    return db

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, '_database', None)
    if db is not None:
        db.close()

# creating database table if not exists
def init_db():
    with app.app_context():
        db = get_db()
        db.execute('''CREATE TABLE IF NOT EXISTS users (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        username TEXT UNIQUE NOT NULL,
                        password_hash TEXT NOT NULL)''')
        # Creating courses table with a foreign key reference to users
        db.execute('''CREATE TABLE IF NOT EXISTS courses (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id INTEGER NOT NULL,
                        code TEXT NOT NULL,
                        name TEXT NOT NULL,
                        credits REAL,
                        semester TEXT,
                        FOREIGN KEY (user_id) REFERENCES users (id),
                        UNIQUE(user_id, code))''')
        db.commit()

# --- (Routes) ---

@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        confirm_password = request.form['confirm_password']

        # validation
        if len(password) < 8:
            flash('Password must be at least 8 characters.', 'error')
        elif password != confirm_password:
            flash('Passwords do not match.', 'error')
        else:
            db = get_db()
            try:
                hashed_pw = generate_password_hash(password)
                db.execute('INSERT INTO users (username, password_hash) VALUES (?, ?)', (username, hashed_pw))
                db.commit()
                flash('Registration successful! Please log in.', 'success')
                return redirect(url_for('login'))
            except sqlite3.IntegrityError:
                flash('Username already exists.', 'error')
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        db = get_db()
        user = db.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()
        
        if user and check_password_hash(user['password_hash'], password):
            session['user_id'] = user['id']
            session['username'] = user['username']
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid username or password.', 'error') # general error message
            
    return render_template('login.html')

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    return render_template('dashboard.html', username=session['username'])

@app.route('/courses', methods=['GET', 'POST'])
def courses():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    db = get_db()
    if request.method == 'POST':
        code = request.form['code']
        name = request.form['name']
        credits = request.form['credits']
        semester = request.form['semester']
        
        try:
            db.execute('INSERT INTO courses (user_id, code, name, credits, semester) VALUES (?, ?, ?, ?, ?)',
                       (session['user_id'], code, name, credits, semester))
            db.commit()
            flash('Course added successfully!', 'success')
        except sqlite3.IntegrityError:
            flash('You have already added a course with this code.', 'error')
        return redirect(url_for('courses'))

    # Display user's courses
    user_courses = db.execute('SELECT * FROM courses WHERE user_id = ?', (session['user_id'],)).fetchall()
    return render_template('courses.html', courses=user_courses)

@app.route('/delete_course/<int:id>')
def delete_course(id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    db = get_db()
    # Ensure that the course belongs to the logged-in user before deleting
    db.execute('DELETE FROM courses WHERE id = ? AND user_id = ?', (id, session['user_id']))
    db.commit()
    flash('Course deleted.', 'success')
    return redirect(url_for('courses'))

@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'success')
    return redirect(url_for('login'))

if __name__ == '__main__':
    init_db()
    app.run(debug=True)