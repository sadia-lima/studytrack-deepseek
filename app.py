import sqlite3
from dateutil.relativedelta import relativedelta
from flask import Flask, render_template, request, redirect, url_for, session, flash, g
from werkzeug.security import generate_password_hash, check_password_hash
from flask_wtf.csrf import CSRFProtect
from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField, validators, SelectField, DateField, FloatField
from datetime import datetime
import calendar
import csv
import io
from flask import jsonify, Response

app = Flask(__name__)
app.secret_key = 'super_secret_key_for_studytrack' 
CSRFProtect(app) 
import os
DATABASE = os.environ.get('DATABASE_URL', 'studytrack.db')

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

# --- Form Classes ---
class RegisterForm(FlaskForm):
    username = StringField('Username', [validators.DataRequired(message="Username is required.")])
    password = PasswordField('Password', [validators.DataRequired(message="Password is required."), validators.Length(min=8, message="Password must be at least 8 characters.")])
    confirm_password = PasswordField('Confirm Password', [validators.DataRequired(message="Please confirm your password."), validators.EqualTo('password', message='Passwords must match')])
    submit = SubmitField('Register')

class LoginForm(FlaskForm):
    username = StringField('Username', [validators.DataRequired(message="Username is required.")])
    password = PasswordField('Password', [validators.DataRequired(message="Password is required.")])
    submit = SubmitField('Login')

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
    repeat_type = SelectField('Repeat', choices=[('none', 'Does not repeat'), ('weekly', 'Weekly'), ('biweekly', 'Every 2 weeks'), ('monthly', 'Monthly')])
    repeat_end = DateField('Repeat End Date (If repeating)', format='%Y-%m-%d', validators=[validators.Optional()])
    submit = SubmitField('Add Task')      

# --- Database Init ---
def init_db():
    with app.app_context():
        db = get_db()
        db.execute('''CREATE TABLE IF NOT EXISTS users (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        username TEXT UNIQUE NOT NULL,
                        password_hash TEXT NOT NULL,
                        is_admin BOOLEAN DEFAULT 0)''')
        
        db.execute('''CREATE TABLE IF NOT EXISTS courses (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id INTEGER NOT NULL,
                        code TEXT NOT NULL,
                        name TEXT NOT NULL,
                        credits REAL,
                        semester TEXT,
                        FOREIGN KEY (user_id) REFERENCES users (id),
                        UNIQUE(user_id, code))''')
        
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
                        is_recurring BOOLEAN DEFAULT 0,
                        recurrence_end TEXT,
                        FOREIGN KEY (user_id) REFERENCES users (id),
                        FOREIGN KEY (course_id) REFERENCES courses (id))''')
        
        db.execute('''CREATE TABLE IF NOT EXISTS task_times (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id INTEGER NOT NULL,
                        task_id INTEGER NOT NULL,
                        start_time TEXT,
                        end_time TEXT,
                        duration INTEGER,  -- in seconds
                        FOREIGN KEY (user_id) REFERENCES users (id),
                        FOREIGN KEY (task_id) REFERENCES tasks (id))''')
        db.commit()

# --- Routes ---

@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    form = RegisterForm()
    if form.validate_on_submit():
        username = form.username.data
        password = form.password.data
        
        db = get_db()
        try:
            hashed_pw = generate_password_hash(password)
            db.execute('INSERT INTO users (username, password_hash) VALUES (?, ?)', (username, hashed_pw))
            db.commit()
            flash('Registration successful! Please log in.', 'success')
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash('Username already exists.', 'error')
            
    return render_template('register.html', form=form)

@app.route('/login', methods=['GET', 'POST'])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        username = form.username.data
        password = form.password.data
        
        db = get_db()
        user = db.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()
        
        if user and check_password_hash(user['password_hash'], password):
            session['user_id'] = user['id']
            session['username'] = user['username']
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid username or password.', 'error')
            
    return render_template('login.html', form=form)

@app.route('/admin')
def admin_panel():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    db = get_db()
    # Check if current user is admin
    user = db.execute('SELECT is_admin FROM users WHERE id = ?', (session['user_id'],)).fetchone()
    if not user or not user['is_admin']:
        flash('Access denied. You are not an admin.', 'error')
        return redirect(url_for('dashboard'))
    
    # Get all users and their task counts
    users = db.execute('''SELECT users.id, users.username, users.is_admin, 
                          COUNT(tasks.id) as task_count 
                          FROM users LEFT JOIN tasks ON users.id = tasks.user_id 
                          GROUP BY users.id''').fetchall()
    
    return render_template('admin.html', users=users)


@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    db = get_db()
    user_id = session['user_id']
    today = datetime.now().strftime('%Y-%m-%d')
    next_week = (datetime.now() + relativedelta(days=7)).strftime('%Y-%m-%d')

    # Fetch upcoming and overdue tasks
    upcoming_tasks = db.execute('''SELECT tasks.*, courses.code as course_code 
                                   FROM tasks JOIN courses ON tasks.course_id = courses.id 
                                   WHERE tasks.user_id = ? AND tasks.deadline >= ? AND tasks.deadline <= ? AND tasks.status != 'Done'
                                   ORDER BY tasks.deadline ASC''', (user_id, today, next_week)).fetchall()

    overdue_tasks = db.execute('''SELECT tasks.*, courses.code as course_code 
                                  FROM tasks JOIN courses ON tasks.course_id = courses.id 
                                  WHERE tasks.user_id = ? AND tasks.deadline < ? AND tasks.status != 'Done'
                                  ORDER BY tasks.deadline ASC''', (user_id, today)).fetchall()

    # Calculate course progress
    courses = db.execute('SELECT * FROM courses WHERE user_id = ?', (user_id,)).fetchall()
    course_progress = []
    for course in courses:
        total_tasks = db.execute('SELECT COUNT(*) FROM tasks WHERE course_id = ? AND user_id = ?', (course['id'], user_id)).fetchone()[0]
        done_tasks = db.execute('SELECT COUNT(*) FROM tasks WHERE course_id = ? AND user_id = ? AND status = "Done"', (course['id'], user_id)).fetchone()[0]
        
        progress = 0
        if total_tasks > 0:
            progress = int((done_tasks / total_tasks) * 100)
        
        course_progress.append({
            'code': course['code'], 'name': course['name'], 'total': total_tasks, 'done': done_tasks, 'progress': progress
        })

    # Summary statistics
    total_courses = len(courses)
    total_tasks = db.execute('SELECT COUNT(*) FROM tasks WHERE user_id = ?', (user_id,)).fetchone()[0]
    completed_tasks = db.execute('SELECT COUNT(*) FROM tasks WHERE user_id = ? AND status = "Done"', (user_id,)).fetchone()[0]

    return render_template('dashboard.html', 
                           username=session['username'], upcoming_tasks=upcoming_tasks, overdue_tasks=overdue_tasks, 
                           course_progress=course_progress, total_courses=total_courses, total_tasks=total_tasks, completed_tasks=completed_tasks)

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
    user_courses = db.execute('SELECT * FROM courses WHERE user_id = ?', (session['user_id'],)).fetchall()
    form.course_id.choices = [(c['id'], f"{c['code']} - {c['name']}") for c in user_courses]

    # Handle form submission for adding a task
    if form.validate_on_submit():
        deadline = form.deadline.data
        repeat_type = form.repeat_type.data
        repeat_end = form.repeat_end.data
        
        db.execute('''INSERT INTO tasks (user_id, course_id, title, description, deadline, priority, status, estimated_hours, is_recurring, recurrence_end) 
                      VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                   (session['user_id'], form.course_id.data, form.title.data, form.description.data, 
                    deadline.strftime('%Y-%m-%d'), form.priority.data, form.status.data, form.estimated_hours.data,
                    repeat_type != 'none', repeat_end.strftime('%Y-%m-%d') if repeat_end else None))
        
        if repeat_type != 'none' and repeat_end:
            current_date = deadline
            while True:
                if repeat_type == 'weekly':
                    current_date = current_date + relativedelta(weeks=1)
                elif repeat_type == 'biweekly':
                    current_date = current_date + relativedelta(weeks=2)
                elif repeat_type == 'monthly':
                    current_date = current_date + relativedelta(months=1)
                
                if current_date > repeat_end:
                    break
                    
                db.execute('''INSERT INTO tasks (user_id, course_id, title, description, deadline, priority, status, estimated_hours, is_recurring, recurrence_end) 
                              VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                           (session['user_id'], form.course_id.data, form.title.data, form.description.data, 
                            current_date.strftime('%Y-%m-%d'), form.priority.data, form.status.data, form.estimated_hours.data,
                            True, repeat_end.strftime('%Y-%m-%d')))
                            
        db.commit()
        flash('Task(s) added successfully!', 'success')
        return redirect(url_for('tasks'))

    # --- FEATURE 8: Search, Filter & Sort Logic ---
    search = request.args.get('search', '')
    filter_course = request.args.get('filter_course', '')
    filter_status = request.args.get('filter_status', '')
    filter_priority = request.args.get('filter_priority', '')
    sort_by = request.args.get('sort_by', 'deadline') # Default sort

    query = '''SELECT tasks.*, courses.code as course_code, 
               (SELECT SUM(duration) FROM task_times WHERE task_id = tasks.id) as total_time
               FROM tasks JOIN courses ON tasks.course_id = courses.id 
               WHERE tasks.user_id = ?'''
    params = [session['user_id']]

    if search:
        query += " AND (tasks.title LIKE ? OR tasks.description LIKE ?)"
        params.extend([f'%{search}%', f'%{search}%'])
    if filter_course:
        query += " AND tasks.course_id = ?"
        params.append(filter_course)
    if filter_status:
        query += " AND tasks.status = ?"
        params.append(filter_status)
    if filter_priority:
        query += " AND tasks.priority = ?"
        params.append(filter_priority)

    # Sorting
    if sort_by == 'priority':
        query += " ORDER BY CASE tasks.priority WHEN 'High' THEN 1 WHEN 'Medium' THEN 2 WHEN 'Low' THEN 3 END"
    else:
        query += " ORDER BY tasks.deadline ASC"

    user_tasks = db.execute(query, params).fetchall()
    
    today = datetime.now().strftime('%Y-%m-%d')
    return render_template('tasks.html', courses=user_courses, tasks=user_tasks, today=today, form=form, 
                           search=search, filter_course=filter_course, filter_status=filter_status, 
                           filter_priority=filter_priority, sort_by=sort_by)

@app.route('/delete_task/<int:id>')
def delete_task(id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    db = get_db()
    db.execute('DELETE FROM tasks WHERE id = ? AND user_id = ?', (id, session['user_id']))
    db.commit()
    flash('Task deleted.', 'success')
    return redirect(url_for('tasks'))

@app.route('/edit_task/<int:id>', methods=['GET', 'POST'])
def edit_task(id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    db = get_db()
    task = db.execute('SELECT * FROM tasks WHERE id = ? AND user_id = ?', (id, session['user_id'])).fetchone()
    
    if not task:
        flash('Task not found.', 'error')
        return redirect(url_for('tasks'))

    form = TaskForm()
    user_courses = db.execute('SELECT * FROM courses WHERE user_id = ?', (session['user_id'],)).fetchall()
    form.course_id.choices = [(c['id'], f"{c['code']} - {c['name']}") for c in user_courses]

    if form.validate_on_submit():
        db.execute('''UPDATE tasks SET title=?, course_id=?, description=?, deadline=?, priority=?, status=?, estimated_hours=? 
                      WHERE id=? AND user_id=?''',
                   (form.title.data, form.course_id.data, form.description.data, form.deadline.data.strftime('%Y-%m-%d'),
                    form.priority.data, form.status.data, form.estimated_hours.data, id, session['user_id']))
        db.commit()
        flash('Task updated successfully!', 'success')
        return redirect(url_for('tasks'))

    # Populate form with existing data on GET request
    if request.method == 'GET':
        form.title.data = task['title']
        form.course_id.data = task['course_id']
        form.description.data = task['description']
        form.priority.data = task['priority']
        form.status.data = task['status']
        form.estimated_hours.data = task['estimated_hours']
        if task['deadline']:
            form.deadline.data = datetime.strptime(task['deadline'], '%Y-%m-%d').date()

    user_tasks = db.execute('''SELECT tasks.*, courses.code as course_code 
                               FROM tasks JOIN courses ON tasks.course_id = courses.id 
                               WHERE tasks.user_id = ? ORDER BY tasks.deadline ASC''', (session['user_id'],)).fetchall()
    
    today = datetime.now().strftime('%Y-%m-%d')
    return render_template('tasks.html', courses=user_courses, tasks=user_tasks, today=today, form=form, edit_task=task)

@app.route('/task/<int:id>/timer', methods=['POST'])
def task_timer(id):
    if 'user_id' not in session:
        return {"status": "error", "message": "Unauthorized"}, 401
    
    action = request.json.get('action')
    db = get_db()
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    if action == 'start':
        # Create a new timer record
        db.execute('INSERT INTO task_times (user_id, task_id, start_time) VALUES (?, ?, ?)', 
                   (session['user_id'], id, now))
        db.commit()
        return {"status": "success", "action": "started", "time": now}
    
    elif action == 'stop':
        # Find the last open timer for this task
        timer = db.execute('''SELECT * FROM task_times WHERE task_id = ? AND user_id = ? AND end_time IS NULL 
                              ORDER BY id DESC LIMIT 1''', (id, session['user_id'])).fetchone()
        if timer:
            start_time = datetime.strptime(timer['start_time'], '%Y-%m-%d %H:%M:%S')
            end_time = datetime.strptime(now, '%Y-%m-%d %H:%M:%S')
            duration = int((end_time - start_time).total_seconds())
            
            db.execute('UPDATE task_times SET end_time = ?, duration = ? WHERE id = ?', 
                       (now, duration, timer['id']))
            db.commit()
            return {"status": "success", "action": "stopped", "duration": duration}
    
    return {"status": "error", "message": "Invalid action"}, 400


# --- NEW ROUTE TO MARK TASK AS DONE ---
@app.route('/mark_done/<int:id>')
def mark_done(id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    db = get_db()
    # Update the task status to 'Done' for the specific user
    db.execute('UPDATE tasks SET status = "Done" WHERE id = ? AND user_id = ?', (id, session['user_id']))
    db.commit()
    
    flash('Task marked as completed! Great job!', 'success')
    return redirect(url_for('dashboard'))

@app.route('/calendar')
def calendar_view():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    db = get_db()
    user_id = session['user_id']
    now = datetime.now()
    year = request.args.get('year', now.year, type=int)
    month = request.args.get('month', now.month, type=int)
    
    cal = calendar.Calendar(firstweekday=6) 
    month_days = cal.monthdayscalendar(year, month)
    
    start_date = f"{year}-{month:02d}-01"
    if month == 12:
        end_date = f"{year+1}-01-01"
    else:
        end_date = f"{year}-{month+1:02d}-01"
        
    tasks = db.execute('''SELECT tasks.*, courses.code as course_code 
                          FROM tasks JOIN courses ON tasks.course_id = courses.id 
                          WHERE tasks.user_id = ? AND tasks.deadline >= ? AND tasks.deadline < ?''', 
                       (user_id, start_date, end_date)).fetchall()
    
    tasks_by_day = {}
    for task in tasks:
        day = int(task['deadline'].split('-')[2])
        if day not in tasks_by_day:
            tasks_by_day[day] = []
        tasks_by_day[day].append(task)

    if month == 1:
        prev_month, prev_year = 12, year - 1
    else:
        prev_month, prev_year = month - 1, year
        
    if month == 12:
        next_month, next_year = 1, year + 1
    else:
        next_month, next_year = month + 1, year

    return render_template('calendar.html', year=year, month=month, month_name=calendar.month_name[month],
                           month_days=month_days, tasks_by_day=tasks_by_day, today=now.strftime('%Y-%m-%d'),
                           prev_month=prev_month, prev_year=prev_year, next_month=next_month, next_year=next_year)

# --- FEATURE 10: Statistics ---
@app.route('/statistics')
def statistics():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    db = get_db()
    user_id = session['user_id']
    
    # 1. Estimated vs Actual hours per course
    courses = db.execute('SELECT * FROM courses WHERE user_id = ?', (user_id,)).fetchall()
    course_labels = []
    estimated_hours_list = []
    actual_hours_list = []
    
    for course in courses:
        course_labels.append(course['code'])
        
        # Sum of estimated hours for tasks in this course
        est = db.execute('SELECT SUM(estimated_hours) FROM tasks WHERE course_id = ? AND user_id = ?', (course['id'], user_id)).fetchone()[0]
        estimated_hours_list.append(round(est, 2) if est else 0)
        
        # Sum of actual time (converted to hours) from task_times
        actual_secs = db.execute('''SELECT SUM(task_times.duration) FROM task_times 
                                    JOIN tasks ON task_times.task_id = tasks.id 
                                    WHERE tasks.course_id = ? AND tasks.user_id = ?''', (course['id'], user_id)).fetchone()[0]
        actual_hours_list.append(round((actual_secs / 3600), 2) if actual_secs else 0)

    # 2. Tasks completed per week (Last 4 weeks)
    # Note: This is a simplified query to get tasks marked as done recently.
    # For a real app, you'd need a 'completed_at' timestamp.
    completed_tasks = db.execute('''SELECT deadline FROM tasks WHERE user_id = ? AND status = 'Done' ''', (user_id,)).fetchall()
    
    # Mocking weekly data for demo (as we don't track completion date in DB)
    weekly_labels = ['Week 1', 'Week 2', 'Week 3', 'Week 4']
    weekly_data = [2, 5, 3, 8] # Placeholder data

    return render_template('statistics.html', 
                           course_labels=course_labels, 
                           estimated_hours=estimated_hours_list, 
                           actual_hours=actual_hours_list,
                           weekly_labels=weekly_labels,
                           weekly_data=weekly_data)


# --- FEATURE 11: REST API ---
@app.route('/api/tasks', methods=['GET'])
def api_get_tasks():
    if 'user_id' not in session:
        return jsonify({"error": "Unauthorized"}), 401
    
    db = get_db()
    tasks = db.execute('''SELECT tasks.id, tasks.title, tasks.deadline, tasks.priority, tasks.status, courses.code as course_code 
                          FROM tasks JOIN courses ON tasks.course_id = courses.id 
                          WHERE tasks.user_id = ?''', (session['user_id'],)).fetchall()
    
    # Convert sqlite3.Row to dictionary
    tasks_list = [dict(task) for task in tasks]
    return jsonify(tasks_list)

@app.route('/api/tasks', methods=['POST'])
def api_create_task():
    if 'user_id' not in session:
        return jsonify({"error": "Unauthorized"}), 401
    
    data = request.get_json()
    if not data or not data.get('title') or not data.get('course_id') or not data.get('deadline'):
        return jsonify({"error": "Missing required fields (title, course_id, deadline)"}), 400
    
    db = get_db()
    try:
        db.execute('''INSERT INTO tasks (user_id, course_id, title, description, deadline, priority, status) 
                      VALUES (?, ?, ?, ?, ?, ?, ?)''',
                   (session['user_id'], data['course_id'], data['title'], data.get('description', ''), 
                    data['deadline'], data.get('priority', 'Medium'), data.get('status', 'To Do')))
        db.commit()
        return jsonify({"message": "Task created successfully"}), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# A simple documentation page for the API
@app.route('/api/docs')
def api_docs():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    return render_template('api_docs.html')


# --- FEATURE 12: CSV Export/Import ---
@app.route('/export_csv')
def export_csv():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    db = get_db()
    tasks = db.execute('''SELECT tasks.title, courses.code as course_code, tasks.description, tasks.deadline, tasks.priority, tasks.status, tasks.estimated_hours 
                          FROM tasks JOIN courses ON tasks.course_id = courses.id 
                          WHERE tasks.user_id = ?''', (session['user_id'],)).fetchall()
    
    # Create CSV in memory
    output = io.StringIO()
    writer = csv.writer(output)
    
    # Write header
    writer.writerow(['Title', 'Course Code', 'Description', 'Deadline', 'Priority', 'Status', 'Estimated Hours'])
    
    # Write data
    for task in tasks:
        writer.writerow([task['title'], task['course_code'], task['description'], task['deadline'], task['priority'], task['status'], task['estimated_hours']])
        
    output.seek(0)
    return Response(output, mimetype="text/csv", headers={"Content-Disposition": "attachment;filename=studytrack_tasks.csv"})

@app.route('/import_csv', methods=['POST'])
def import_csv():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    if 'file' not in request.files:
        flash('No file part', 'error')
        return redirect(url_for('tasks'))
        
    file = request.files['file']
    if file.filename == '':
        flash('No selected file', 'error')
        return redirect(url_for('tasks'))
        
    if file and file.filename.endswith('.csv'):
        db = get_db()
        try:
            # Read the file
            stream = io.StringIO(file.stream.read().decode("UTF8"), newline=None)
            csv_input = csv.DictReader(stream)
            
            success_count = 0
            for row in csv_input:
                # Find the course ID based on Course Code
                course = db.execute('SELECT id FROM courses WHERE code = ? AND user_id = ?', (row['Course Code'], session['user_id'])).fetchone()
                
                if course:
                    db.execute('''INSERT INTO tasks (user_id, course_id, title, description, deadline, priority, status, estimated_hours) 
                                  VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
                               (session['user_id'], course['id'], row['Title'], row.get('Description', ''), 
                                row['Deadline'], row.get('Priority', 'Medium'), row.get('Status', 'To Do'), row.get('Estimated Hours', None)))
                    success_count += 1
            db.commit()
            flash(f'Successfully imported {success_count} tasks!', 'success')
        except Exception as e:
            flash(f'Error importing CSV: {str(e)}', 'error')
            
    else:
        flash('Invalid file format. Please upload a .csv file.', 'error')
        
    return redirect(url_for('tasks'))














@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'success')
    return redirect(url_for('login'))

if __name__ == '__main__':
    init_db()
    app.run(debug=True, port=5001)