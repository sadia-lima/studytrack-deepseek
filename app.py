import sqlite3
from flask import Flask, render_template, request, redirect, url_for, session, flash, g
from werkzeug.security import generate_password_hash, check_password_hash
from flask_wtf.csrf import CSRFProtect
from flask_wtf import FlaskForm
from wtforms import StringField, SubmitField, validators, SelectField, DateField, FloatField
from datetime import datetime
import calendar

app = Flask(__name__)
app.secret_key = 'super_secret_key_for_studytrack' # for session security
CSRFProtect(app) # CSRF Protection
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


  # --- form classes (for-Validation) ---
class CourseForm(FlaskForm):
    code = StringField('Course Code', [validators.DataRequired(message="Course code is required."), validators.Length(min=3, max=20)])
    name = StringField('Course Name', [validators.DataRequired(message="Course name is required.")])
    credits = FloatField('Credits', [validators.DataRequired(message="Credits are required."), validators.NumberRange(min=0.5, max=30)])
    semester = StringField('Semester', [validators.DataRequired(message="Semester is required.")])
    submit = SubmitField('Add Course')

class TaskForm(FlaskForm):
    title = StringField('Task Title', [validators.DataRequired(message="Task title is required.")])
    course_id = SelectField('Course', coerce=int, validators=[validators.DataRequired()])
    deadline = DateField('Deadline', format='%Y-%m-%d', validators=[validators.DataRequired(message="Deadline is required.")])
    priority = SelectField('Priority', choices=[('Low', 'Low'), ('Medium', 'Medium'), ('High', 'High')])
    status = SelectField('Status', choices=[('To Do', 'To Do'), ('In Progress', 'In Progress'), ('Done', 'Done')])
    estimated_hours = FloatField('Estimated Hours (Optional)', validators=[validators.Optional()])
    description = StringField('Description (Optional)')
    submit = SubmitField('Add Task')      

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
        
        # নতুন টাস্ক টেবিল (এখানে কোনো বাড়তি স্পেস থাকবে না)
        db.execute('''CREATE TABLE IF NOT EXISTS tasks (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id INTEGER NOT NULL,
                        course_id INTEGER NOT NULL,
                        title TEXT NOT NULL,
                        description TEXT,
                        deadline TEXT,
                        priority TEXT,
                        status TEXT,
                        estimated_hours REAL,
                        FOREIGN KEY (user_id) REFERENCES users (id),
                        FOREIGN KEY (course_id) REFERENCES courses (id))''')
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
    
    db = get_db()
    user_id = session['user_id']
    today = datetime.now().strftime('%Y-%m-%d')
    
    # Calculating the date 7 days from today
    from datetime import timedelta
    next_week = (datetime.now() + timedelta(days=7)).strftime('%Y-%m-%d')

    # 1. Upcoming tasks
    upcoming_tasks = db.execute('''SELECT tasks.*, courses.code as course_code 
                                   FROM tasks JOIN courses ON tasks.course_id = courses.id 
                                   WHERE tasks.user_id = ? AND tasks.deadline >= ? AND tasks.deadline <= ? AND tasks.status != 'Done'
                                   ORDER BY tasks.deadline ASC''', (user_id, today, next_week)).fetchall()

    # 2.Overdue tasks
    overdue_tasks = db.execute('''SELECT tasks.*, courses.code as course_code 
                                  FROM tasks JOIN courses ON tasks.course_id = courses.id 
                                  WHERE tasks.user_id = ? AND tasks.deadline < ? AND tasks.status != 'Done'
                                  ORDER BY tasks.deadline ASC''', (user_id, today)).fetchall()

    # 3.(Progress %)
    courses = db.execute('SELECT * FROM courses WHERE user_id = ?', (user_id,)).fetchall()
    course_progress = []
    for course in courses:
        total_tasks = db.execute('SELECT COUNT(*) FROM tasks WHERE course_id = ? AND user_id = ?', (course['id'], user_id)).fetchone()[0]
        done_tasks = db.execute('SELECT COUNT(*) FROM tasks WHERE course_id = ? AND user_id = ? AND status = "Done"', (course['id'], user_id)).fetchone()[0]
        
        progress = 0
        if total_tasks > 0:
            progress = int((done_tasks / total_tasks) * 100)
        
        course_progress.append({
            'code': course['code'],
            'name': course['name'],
            'total': total_tasks,
            'done': done_tasks,
            'progress': progress
        })

    # ৪. summary statistics
    total_courses = len(courses)
    total_tasks = db.execute('SELECT COUNT(*) FROM tasks WHERE user_id = ?', (user_id,)).fetchone()[0]
    completed_tasks = db.execute('SELECT COUNT(*) FROM tasks WHERE user_id = ? AND status = "Done"', (user_id,)).fetchone()[0]

    return render_template('dashboard.html', 
                           username=session['username'], 
                           upcoming_tasks=upcoming_tasks, 
                           overdue_tasks=overdue_tasks, 
                           course_progress=course_progress,
                           total_courses=total_courses,
                           total_tasks=total_tasks,
                           completed_tasks=completed_tasks)

@app.route('/courses', methods=['GET', 'POST'])
def courses():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    db = get_db()
    form = CourseForm()
    
    if form.validate_on_submit():
        try:
            db.execute('INSERT INTO courses (user_id, code, name, credits, semester) VALUES (?, ?, ?, ?, ?)',
                       (session['user_id'], form.code.data, form.name.data, form.credits.data, form.semester.data))
            db.commit()
            flash('Course added successfully!', 'success')
            return redirect(url_for('courses'))
        except sqlite3.IntegrityError:
            flash('You have already added a course with this code.', 'error')

    user_courses = db.execute('SELECT * FROM courses WHERE user_id = ?', (session['user_id'],)).fetchall()
    return render_template('courses.html', courses=user_courses, form=form)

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



@app.route('/tasks', methods=['GET', 'POST'])
def tasks():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    db = get_db()
    form = TaskForm()
    
    # Populating the dropdown with the user's courses
    user_courses = db.execute('SELECT * FROM courses WHERE user_id = ?', (session['user_id'],)).fetchall()
    form.course_id.choices = [(c['id'], f"{c['code']} - {c['name']}") for c in user_courses]

    if form.validate_on_submit():
        db.execute('''INSERT INTO tasks (user_id, course_id, title, description, deadline, priority, status, estimated_hours) 
                      VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
                   (session['user_id'], form.course_id.data, form.title.data, form.description.data, 
                    form.deadline.data.strftime('%Y-%m-%d'), form.priority.data, form.status.data, form.estimated_hours.data))
        db.commit()
        flash('Task added successfully!', 'success')
        return redirect(url_for('tasks'))

    user_tasks = db.execute('''SELECT tasks.*, courses.code as course_code 
                               FROM tasks JOIN courses ON tasks.course_id = courses.id 
                               WHERE tasks.user_id = ? ORDER BY tasks.deadline ASC''', (session['user_id'],)).fetchall()
    
    today = datetime.now().strftime('%Y-%m-%d')
    return render_template('tasks.html', courses=user_courses, tasks=user_tasks, today=today, form=form)

@app.route('/delete_task/<int:id>')
def delete_task(id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    db = get_db()
    db.execute('DELETE FROM tasks WHERE id = ? AND user_id = ?', (id, session['user_id']))
    db.commit()
    flash('Task deleted.', 'success')
    return redirect(url_for('tasks'))


@app.route('/calendar')
def calendar_view():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    db = get_db()
    user_id = session['user_id']
    
    #  URL paramaeters to get year and month, default to current year and month
    now = datetime.now()
    year = request.args.get('year', now.year, type=int)
    month = request.args.get('month', now.month, type=int)
    
    # pythone calandar module use 
    # 0 = Monday, 6 = Sunday (Sunday 0 for our calendar)
    cal = calendar.Calendar(firstweekday=6) 
    month_days = cal.monthdayscalendar(year, month)
    
    # call task for the month
    start_date = f"{year}-{month:02d}-01"
    if month == 12:
        end_date = f"{year+1}-01-01"
    else:
        end_date = f"{year}-{month+1:02d}-01"
        
    tasks = db.execute('''SELECT tasks.*, courses.code as course_code 
                          FROM tasks JOIN courses ON tasks.course_id = courses.id 
                          WHERE tasks.user_id = ? AND tasks.deadline >= ? AND tasks.deadline < ?''', 
                       (user_id, start_date, end_date)).fetchall()
    
    # task deadline wise group
    tasks_by_day = {}
    for task in tasks:
        day = int(task['deadline'].split('-')[2])
        if day not in tasks_by_day:
            tasks_by_day[day] = []
        tasks_by_day[day].append(task)

    # Previous & Next month calculation
    if month == 1:
        prev_month, prev_year = 12, year - 1
    else:
        prev_month, prev_year = month - 1, year
        
    if month == 12:
        next_month, next_year = 1, year + 1
    else:
        next_month, next_year = month + 1, year

    return render_template('calendar.html', 
                           year=year, 
                           month=month, 
                           month_name=calendar.month_name[month],
                           month_days=month_days,
                           tasks_by_day=tasks_by_day,
                           today=now.strftime('%Y-%m-%d'),
                           prev_month=prev_month, prev_year=prev_year,
                           next_month=next_month, next_year=next_year)














@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'success')
    return redirect(url_for('login'))

if __name__ == '__main__':
    init_db()
    app.run(debug=True)