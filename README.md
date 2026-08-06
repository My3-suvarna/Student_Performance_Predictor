# EduPulse 2 — Student Performance Analytics

EduPulse is an AI-powered student performance prediction and intervention system designed for educators. It enables faculty and administrators to track academic progress, identify students at risk, and make data-driven decisions to support student success.

## Key Features

- **Predictive Analytics**: Utilizes a machine learning pipeline (`scikit-learn`) to predict student performance and group them into risk cohorts based on their academic metrics.
- **Teacher Setup Wizard**: Guides educators through setting up their academic sessions and subjects effortlessly.
- **Interactive Dashboard**: A sleek, modern dashboard built with HTML/CSS/JS and Chart.js for data visualization.
- **PostgreSQL Database**: Robust relational database architecture to securely store student records, subject marks, and system settings.
- **RESTful API backend**: Built using Flask to serve the frontend and handle data processing.

## Technology Stack

- **Backend**: Python, Flask, Pandas, Scikit-learn, Joblib
- **Database**: PostgreSQL (`psycopg2`)
- **Frontend**: HTML5, CSS3, JavaScript (Vanilla), Chart.js
- **Machine Learning**: K-Means clustering algorithm for cohort prediction

## Prerequisites

Before setting up the project, make sure you have the following installed:
- Python 3.8+
- PostgreSQL server (running locally or remotely)
- Basic knowledge of Python virtual environments (recommended)

## Setup & Installation

1. **Clone or Navigate to the Project Directory**:
   ```bash
   cd "EduPulse"
   ```

2. **Set up a Virtual Environment**:
   ```bash
   python -m venv .venv
   # On Windows:
   .venv\Scripts\activate
   # On macOS/Linux:
   source .venv/bin/activate
   ```

3. **Install Dependencies**:
   Install the necessary Python packages (assuming a `requirements.txt` might be generated or just install manually):
   ```bash
   pip install flask flask-cors psycopg2 pandas scikit-learn joblib
   ```

4. **Database Configuration**:
   - Ensure your PostgreSQL instance is running.
   - Create a database named `edupulse_db`.
   - The default connection in `backend/app.py` is set to `host="localhost"`, `user="postgres"`, and `password="0820"`. Update these credentials if your local database configuration differs.
   - Run the initial database migration or setup scripts in the `backend/` directory (e.g. `migrate_db.py`, `seed_db.py`).

5. **Run the Application**:
   Execute the Flask backend application.
   ```bash
   cd backend
   python app.py
   ```

6. **Access the Application**:
   Open your browser and navigate to `http://localhost:5000/`.

## Project Structure

- `backend/`: Contains the Flask server (`app.py`), database migration scripts, and the trained ML model directory (`model/`).
- `frontend/`: Contains the UI assets such as `index.html`, CSS, and JavaScript files for the web application dashboard.
- `dataset/` & `dummy_cohorts/`: Sample datasets used for modeling and testing predictions.
- Root scripts (`cleanup.py`, `patch*.py`): Utility scripts for maintaining the system or applying hotfixes.

## License
[Add License Information Here]
