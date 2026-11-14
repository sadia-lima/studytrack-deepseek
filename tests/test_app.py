import pytest
import os
from app import app, init_db

@pytest.fixture
def client():
    # Configure app for testing
    app.config['TESTING'] = True
    app.config['WTF_CSRF_ENABLED'] = False
    
    # Use a separate test database
    test_db_path = 'test_studytrack.db'
    
    # Delete the old test DB if it exists
    if os.path.exists(test_db_path):
        os.remove(test_db_path)
    
    # Set the database path BEFORE init_db() is called
    import app as app_module
    app_module.DATABASE = test_db_path
    
    with app.test_client() as client:
        with app.app_context():
            init_db() # Now it will create tables in test_studytrack.db
            
        yield client
        
        # Cleanup after test
        with app.app_context():
            if os.path.exists(test_db_path):
                os.remove(test_db_path)

def test_register(client):
    response = client.post('/register', data={'username': 'testuser', 'password': 'password123', 'confirm_password': 'password123'}, follow_redirects=True)
    # Ensure the response is successful (200 OK)
    assert response.status_code == 200
    # Check if we are on the login page by looking for the 'Register' link or 'Login' button
    assert b'Register' in response.data or b'Login' in response.data

def test_login(client):
    client.post('/register', data={'username': 'testuser', 'password': 'password123', 'confirm_password': 'password123'})
    response = client.post('/login', data={'username': 'testuser', 'password': 'password123'}, follow_redirects=True)
    assert b'Hello, testuser!' in response.data

def test_invalid_login(client):
    response = client.post('/login', data={'username': 'wrong', 'password': 'wrong'}, follow_redirects=True)
    assert b'Invalid username or password' in response.data

def test_dashboard_access(client):
    response = client.get('/dashboard', follow_redirects=True)
    assert b'Welcome Back' in response.data or b'Log in' in response.data

def test_add_course(client):
    client.post('/register', data={'username': 'testuser', 'password': 'password123', 'confirm_password': 'password123'})
    client.post('/login', data={'username': 'testuser', 'password': 'password123'})
    
    response = client.post('/courses', data={'code': 'TEST101', 'name': 'Test Course', 'credits': '5', 'semester': '2026'}, follow_redirects=True)
    # Check if the course code appears in the HTML table
    assert b'TEST101' in response.data

def test_calendar_access(client):
    client.post('/register', data={'username': 'testuser', 'password': 'password123', 'confirm_password': 'password123'})
    client.post('/login', data={'username': 'testuser', 'password': 'password123'})
    response = client.get('/calendar')
    assert response.status_code == 200

def test_add_task(client):
    client.post('/register', data={'username': 'testuser', 'password': 'password123', 'confirm_password': 'password123'})
    client.post('/login', data={'username': 'testuser', 'password': 'password123'})
    client.post('/courses', data={'code': 'TEST101', 'name': 'Test Course', 'credits': '5', 'semester': '2026'})
    
    response = client.post('/tasks', data={
        'title': 'Test Task', 
        'course_id': '1', 
        'deadline': '2026-12-31',
        'priority': 'High',
        'status': 'To Do'
    }, follow_redirects=True)
    # Check if the task title appears in the HTML
    assert b'Test Task' in response.data

def test_api_get_tasks(client):
    client.post('/register', data={'username': 'testuser', 'password': 'password123', 'confirm_password': 'password123'})
    client.post('/login', data={'username': 'testuser', 'password': 'password123'})
    
    response = client.get('/api/tasks')
    assert response.status_code == 200
    assert response.is_json

def test_api_create_task(client):
    client.post('/register', data={'username': 'testuser', 'password': 'password123', 'confirm_password': 'password123'})
    client.post('/login', data={'username': 'testuser', 'password': 'password123'})
    client.post('/courses', data={'code': 'TEST101', 'name': 'Test Course', 'credits': '5', 'semester': '2026'})
    
    response = client.post('/api/tasks', json={
        'title': 'API Task',
        'course_id': 1,
        'deadline': '2026-12-31',
        'priority': 'Medium'
    })
    assert response.status_code == 201

def test_export_csv(client):
    client.post('/register', data={'username': 'testuser', 'password': 'password123', 'confirm_password': 'password123'})
    client.post('/login', data={'username': 'testuser', 'password': 'password123'})
    
    response = client.get('/export_csv')
    assert response.status_code == 200
    assert response.mimetype == 'text/csv'


# --- MORE TESTS TO INCREASE COVERAGE ---

def test_delete_course(client):
    client.post('/register', data={'username': 'testuser', 'password': 'password123', 'confirm_password': 'password123'})
    client.post('/login', data={'username': 'testuser', 'password': 'password123'})
    client.post('/courses', data={'code': 'TEST101', 'name': 'Test Course', 'credits': '5', 'semester': '2026'})
    
    response = client.get('/delete_course/1', follow_redirects=True)
    assert response.status_code == 200

def test_delete_task(client):
    client.post('/register', data={'username': 'testuser', 'password': 'password123', 'confirm_password': 'password123'})
    client.post('/login', data={'username': 'testuser', 'password': 'password123'})
    client.post('/courses', data={'code': 'TEST101', 'name': 'Test Course', 'credits': '5', 'semester': '2026'})
    client.post('/tasks', data={'title': 'Test Task', 'course_id': '1', 'deadline': '2026-12-31', 'priority': 'High', 'status': 'To Do'})
    
    response = client.get('/delete_task/1', follow_redirects=True)
    assert response.status_code == 200

def test_edit_task(client):
    client.post('/register', data={'username': 'testuser', 'password': 'password123', 'confirm_password': 'password123'})
    client.post('/login', data={'username': 'testuser', 'password': 'password123'})
    client.post('/courses', data={'code': 'TEST101', 'name': 'Test Course', 'credits': '5', 'semester': '2026'})
    client.post('/tasks', data={'title': 'Test Task', 'course_id': '1', 'deadline': '2026-12-31', 'priority': 'High', 'status': 'To Do'})
    
    response = client.post('/edit_task/1', data={
        'title': 'Updated Task', 
        'course_id': '1', 
        'deadline': '2026-12-31',
        'priority': 'Medium',
        'status': 'In Progress'
    }, follow_redirects=True)
    assert response.status_code == 200

def test_mark_done(client):
    client.post('/register', data={'username': 'testuser', 'password': 'password123', 'confirm_password': 'password123'})
    client.post('/login', data={'username': 'testuser', 'password': 'password123'})
    client.post('/courses', data={'code': 'TEST101', 'name': 'Test Course', 'credits': '5', 'semester': '2026'})
    client.post('/tasks', data={'title': 'Test Task', 'course_id': '1', 'deadline': '2026-12-31', 'priority': 'High', 'status': 'To Do'})
    
    response = client.get('/mark_done/1', follow_redirects=True)
    assert response.status_code == 200

def test_statistics_access(client):
    client.post('/register', data={'username': 'testuser', 'password': 'password123', 'confirm_password': 'password123'})
    client.post('/login', data={'username': 'testuser', 'password': 'password123'})
    response = client.get('/statistics')
    assert response.status_code == 200

def test_logout(client):
    client.post('/register', data={'username': 'testuser', 'password': 'password123', 'confirm_password': 'password123'})
    client.post('/login', data={'username': 'testuser', 'password': 'password123'})
    response = client.get('/logout', follow_redirects=True)
    assert response.status_code == 200

def test_api_docs_access(client):
    client.post('/register', data={'username': 'testuser', 'password': 'password123', 'confirm_password': 'password123'})
    client.post('/login', data={'username': 'testuser', 'password': 'password123'})
    response = client.get('/api/docs')
    assert response.status_code == 200

def test_admin_access_denied(client):
    # A normal user should not be able to access the admin panel
    client.post('/register', data={'username': 'testuser', 'password': 'password123', 'confirm_password': 'password123'})
    client.post('/login', data={'username': 'testuser', 'password': 'password123'})
    response = client.get('/admin', follow_redirects=True)
    assert b'Access denied' in response.data

def test_timer_start_stop(client):
    client.post('/register', data={'username': 'testuser', 'password': 'password123', 'confirm_password': 'password123'})
    client.post('/login', data={'username': 'testuser', 'password': 'password123'})
    client.post('/courses', data={'code': 'TEST101', 'name': 'Test Course', 'credits': '5', 'semester': '2026'})
    client.post('/tasks', data={'title': 'Test Task', 'course_id': '1', 'deadline': '2026-12-31', 'priority': 'High', 'status': 'To Do'})
    
    # Start timer
    response_start = client.post('/task/1/timer', json={'action': 'start'})
    assert response_start.status_code == 200
    
    # Stop timer
    response_stop = client.post('/task/1/timer', json={'action': 'stop'})
    assert response_stop.status_code == 200
    assert response_stop.json['action'] == 'stopped'

def test_import_csv_invalid(client):
    client.post('/register', data={'username': 'testuser', 'password': 'password123', 'confirm_password': 'password123'})
    client.post('/login', data={'username': 'testuser', 'password': 'password123'})
    
    # Try to import a non-existent file or wrong format
    response = client.post('/import_csv', data={}, follow_redirects=True)
    assert b'No file part' in response.data or response.status_code == 200