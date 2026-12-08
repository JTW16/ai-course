from flask import Flask, render_template, request, jsonify
import os
import sqlite3
from datetime import datetime
import sys

# Add app directory to path so we can import extract
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from extract.main import extract_schedules


DB_PATH = os.path.join(os.path.dirname(__file__), 'schedule.db')

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_db_connection() as conn:
        conn.execute('''
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                date TEXT,
                time TEXT,
                place TEXT,
                note TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        conn.commit()

init_db()
app = Flask(__name__, static_folder='static', template_folder='templates')

@app.route('/')
def index():
    return render_template('index.html')
@app.route('/process', methods=['POST'])
def process_images():
    """Common handler for both /upload and /share logic"""
    files = request.files.getlist('images')
    if not files or files[0].filename == '':
        return jsonify({"error": "No images uploaded"}), 400

    image_bytes_list = []
    for f in files:
        image_bytes_list.append(f.read())

    # Get today's date for Gemma (e.g., "2026-12-08 (Mon)")
    today_str = datetime.now().strftime("%Y-%m-%d (%a)")
    
    # 1. Extract schedules using Gemma 4
    # Note: In production, GEMMA_API_KEY should be in env
    extracted_events = extract_schedules(image_bytes_list, today_str)

    if not extracted_events:
        return jsonify({"status": "no_events", "events": []})

    # 2. Save to DB
    saved_events = []
    with get_db_connection() as conn:
        cursor = conn.cursor()
        for ev in extracted_events:
            cursor.execute('''
                INSERT INTO events (title, date, time, place, note)
                VALUES (?, ?, ?, ?, ?)
            ''', (ev['title'], ev['date'], ev['time'], ev['place'], ev['note']))
            new_id = cursor.lastrowid
            # Return the event with its new ID
            ev['id'] = new_id
            saved_events.append(ev)
        conn.commit()

    return jsonify({"status": "success", "events": saved_events})


@app.route('/share', methods=['POST'])
    # Redirect to process logic. In a real PWA, we might want to handle 
    # the AJAX response differently, but for simplicity we use the same endpoint.
    return process_images()

@app.route('/upload', methods=['POST'])
def upload():
    return process_images()
    })

if __name__ == '__main__':
    app.run(debug=True, port=5000)