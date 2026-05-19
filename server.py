import sqlite3
import requests
from flask import Flask, render_template_string, request, redirect, jsonify

app = Flask(__name__)
DB_NAME = "database.db"
ESP_IP = "http://192.168.4.1"


def init_db():
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS presets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                motor1_speed INTEGER NOT NULL,
                motor2_angle INTEGER NOT NULL,
                description TEXT
            )
        ''')
        cursor.execute("SELECT COUNT(*) FROM presets")
        if cursor.fetchone()[0] == 0:
            cursor.executemany('''
                INSERT INTO presets (name, motor1_speed, motor2_angle, description)
                VALUES (?, ?, ?, ?)
            ''', [
                ("Sorting: Bin No.1 (Light Cargo)", 450, 30, "Maximum hoist speed, sorting bin set to 30 degrees"),
                ("Sorting: Bin No.2 (Heavy Cargo)", 200, 90, "Reduced speed for high tension weight, bin set to 90 degrees"),
                ("Sorting: Bin No.3 (Fragile Cargo)", 120, 180, "Minimum speed for delicate handling, bin set to 180 degrees")
            ])
        conn.commit()


HTML_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>IoT Sorting Control System</title>
    <style>
        body { background: #0d1117; color: #e6edf3; font-family: Arial, sans-serif; text-align: center; padding: 20px; }
        .container { max-width: 600px; margin: auto; }
        .card { background: #161b22; border-radius: 12px; padding: 20px; margin: 15px 0; border: 1px solid #30363d; text-align: left; }
        .preset-item { display: flex; justify-content: space-between; align-items: center; padding: 10px; border-bottom: 1px solid #21262d; }
        button { padding: 8px 15px; border: none; border-radius: 6px; cursor: pointer; font-weight: bold; }
        .btn-run { background: #238636; color: white; }
        .btn-add { background: #1f6feb; color: white; width: 100%; padding: 10px; margin-top: 10px; }
        .btn-stop { background: #da3633; color: white; width: 100%; padding: 12px; font-size: 16px; margin-top: 20px; }
        input, textarea { width: 95%; padding: 8px; margin: 5px 0 15px 0; background: #0d1117; color: white; border: 1px solid #30363d; border-radius: 6px; }
        label { font-weight: bold; font-size: 14px; }
    </style>
</head>
<body>
    <div class="container">
        <h2>IoT Automated Sorting System Panel</h2>

        <div class="card">
            <h3>Saved sorting profiles </h3>
            {% for row in presets %}
            <div class="preset-item">
                <div>
                    <strong>{{ row[1] }}</strong><br>
                    <small style="color: #8b949e;">M1 Hoist speed: {{ row[2] }} step/s | M2 Bin angle: {{ row[3] }}°<br>{{ row[4] }}</small>
                </div>
                <button class="btn-run" onclick="runPreset({{ row[0] }}, {{ row[2] }}, {{ row[3] }})">Start</button>
            </div>
            {% endfor %}
        </div>

        <div class="card">
            <h3>Sorting preset constructor (Add to DB)</h3>
            <form action="/add-preset" method="POST">
                <label>Configuration name:</label>
                <input type="text" name="name" required placeholder="e.g., Session_04: Glass">

                <label>Vertical hoist speed (M1):</label>
                <input type="number" name="m1_speed" min="50" max="500" value="200" required>

                <label>Sorting bin positioning angle (M2):</label>
                <input type="number" name="m2_angle" min="10" max="360" value="90" required>

                <label>Engineering notes / Description:</label>
                <textarea name="description" rows="2" placeholder="Enter process constraints or other specs..."></textarea>

                <button type="submit" class="btn-add">Save Configuration to Database</button>
            </form>
        </div>

        <button class="btn-stop" onclick="stopSystem()">EMERGENCY STOP</button>
    </div>

    <script>
        function runPreset(id, speed1, angle2) {
            console.log(`Launching profile ID ${id}: Speed1=${speed1}, Angle2=${angle2}`);
            fetch(`/api/run?speed1=${speed1}&angle2=${angle2}`)
                .then(r => r.json())
                .then(data => alert(data.status))
                .catch(err => alert("Network error: Failed to communicate with server"));
        }

        function stopSystem() {
            fetch('/api/stop')
                .then(r => r.json())
                .then(data => alert("Emergency stop signal sent successfully."));
        }
    </script>
</body>
</html>
"""


@app.route('/')
def index():
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id, name, motor1_speed, motor2_angle, description FROM presets")
        presets = cursor.fetchall()
    return render_template_string(HTML_TEMPLATE, presets=presets)


@app.route('/add-preset', methods=['POST'])
def add_preset():
    name = request.form.get('name')
    m1_speed = request.form.get('m1_speed')
    m2_angle = request.form.get('m2_angle')
    description = request.form.get('description')

    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO presets (name, motor1_speed, motor2_angle, description)
            VALUES (?, ?, ?, ?)
        ''', (name, m1_speed, m2_angle, description))
        conn.commit()
    return redirect('/')


@app.route('/api/run')
def run_preset():
    s1 = request.args.get('speed1', 200)
    a2 = request.args.get('angle2', 90)

    try:
        url = f"{ESP_IP}/api-control?speed1={s1}&angle2={a2}"
        response = requests.get(url, timeout=5)
        if response.status_code == 423:
            return jsonify({"status": "Execution Rejected: Hardware is currently busy!"})
        return jsonify({"status": f"Success! ESP response: {response.text}"})
    except requests.exceptions.RequestException:
        return jsonify({"status": "Error: ESP8266 controller is unreachable on the network"}), 500


@app.route('/api/stop')
def stop_system():
    try:
        requests.get(f"{ESP_IP}/api-stop", timeout=3)
        return jsonify({"status": "System Halts via Emergency Stop Signal"})
    except:
        return jsonify({"status": "Error processing stop sequence"}), 500


if __name__ == '__main__':
    init_db()
    app.run(host='0.0.0.0', port=5000, debug=True)