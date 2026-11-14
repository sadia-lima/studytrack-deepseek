# 📚 StudyTrack

**StudyTrack** is a comprehensive web-based study planner and task management application built with **Python Flask**. It helps students organize their courses, manage academic tasks, track study sessions, and monitor their productivity through an intuitive dashboard.

## ✨ Features

- 🔐 **User Authentication** – Secure registration and login with hashed passwords.
- 📖 **Course Management** – Add and delete courses.
- ✅ **Task Management** – Create, edit, delete, and manage recurring tasks.
- 📅 **Interactive Calendar** – View and organize tasks through a calendar interface.
- ⏱️ **Live Study Timer** – Track study sessions in real time.
- 📊 **Statistics & Analytics** – Visualize study progress and productivity using Chart.js.
- 🔍 **Task Search & Filtering** – Search, filter, and sort tasks easily.
- 📥 **CSV Import & Export** – Import and export task data.
- 🔌 **REST API** – Access application functionality through API endpoints.
- 👑 **Admin Panel** – Administrative interface for managing the application.

## 🛠️ Tech Stack

| Category | Technologies |
|---|---|
| Backend | Python, Flask |
| Database | SQLite |
| Frontend | HTML, CSS, JavaScript |
| Visualization | Chart.js |
| Authentication & Security | Flask-WTF, Werkzeug |
| CSRF Protection | Flask-WTF |
| Testing | Pytest, Pytest-Cov |
| Containerization | Docker |
| CI/CD | GitHub Actions |

## 🚀 Getting Started

Follow these instructions to set up and run StudyTrack locally.

### Prerequisites

Make sure you have the following installed:

- Python 3.10 or higher
- Git
- Docker (Optional)

### 1. Clone the Repository

```bash
git clone https://github.com/sadia-lima/studytrack-sadia.git
```

Navigate to the project directory:

```bash
cd studytrack-sadia
```

### 2. Create a Virtual Environment

Create a Python virtual environment:

```bash
python -m venv venv
```

Activate the environment:

**Windows (PowerShell / CMD):**

```bash
venv\Scripts\activate
```

**Linux / macOS:**

```bash
source venv/bin/activate
```

### 3. Install Dependencies

Install the required Python packages:

```bash
pip install -r requirements.txt
```

### 4. Run the Application

Start the Flask development server:

```bash
python app.py
```

### 5. Open in Browser

Once the server is running, visit:

```text
http://127.0.0.1:5000
```

## 🐳 Running with Docker

If Docker is installed, you can run the application using Docker Compose:

```bash
docker-compose up --build
```

To stop the containers:

```bash
docker-compose down
```

## 🧪 Running Tests

StudyTrack uses **Pytest** and **Pytest-Cov** for automated testing and code coverage.

Run the test suite with coverage:

```bash
pytest --cov=app tests/
```

## 🏗️ Project Architecture

The application follows a modular project structure:

```text
studytrack-sadia/
│
├── app.py                  # Main Flask application
├── requirements.txt        # Python dependencies
├── templates/              # Jinja2 HTML templates
├── static/                 # Static assets (CSS, JS, images, logos)
├── tests/                  # Automated test cases
├── Dockerfile              # Docker configuration
├── docker-compose.yml      # Docker Compose configuration
└── README.md               # Project documentation
```

## 📸 Screenshots

### Dashboard

Add a screenshot of the StudyTrack dashboard here.

```markdown
![StudyTrack Dashboard](screenshots/dashboard.png)
```

### Calendar View

Add a screenshot of the interactive calendar here.

```markdown
![StudyTrack Calendar](screenshots/calendar.png)
```

> **Note:** Place your screenshots inside a `screenshots/` directory in the project root.

## 🔒 Security

StudyTrack implements essential security practices, including:

- Password hashing using Werkzeug.
- CSRF protection using Flask-WTF.
- Secure user authentication.
- Form validation and request protection.

## 📄 License

This project is licensed under the **MIT License**.

See the [LICENSE](LICENSE) file for details.

---

<div align="center">

**📚 StudyTrack — Plan Better. Study Smarter. Achieve More.**

Developed with ❤️ using Python and Flask.

</div>