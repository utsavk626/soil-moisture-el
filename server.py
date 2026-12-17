"""Receives readings from the ESP32 and serves the dashboard.
Run:  pip install flask   then   python server.py   ->  http://localhost:5000"""
import csv, os, time
from flask import Flask, jsonify, request, send_from_directory

app = Flask(__name__, static_folder="static")
state = {"plot": None, "readings": {}, "current": 0}
LOG = "readings_log.csv"                      # permanent record of every reading

@app.get("/")
def index():
    return send_from_directory("static", "index.html")

@app.get("/api/state")
def get_state():
    return jsonify(state)

@app.post("/api/plot")                        # dashboard sends the generated points
def set_plot():
    state.update(plot=request.get_json(), readings={}, current=0)
    return jsonify(ok=True)

@app.post("/api/current")                     # farmer clicks a point to (re)measure it
def set_current():
    state["current"] = int(request.get_json()["id"])
    return jsonify(ok=True)

@app.post("/api/reading")                     # called by the ESP32
def add_reading():
    d = request.get_json(force=True)
    if not state["plot"]:
        return jsonify(error="Generate points on the dashboard first"), 409
    n = len(state["plot"]["points"])
    pid = int(d.get("point", state["current"]))
    if not 0 <= pid < n:
        return jsonify(error="All points already measured"), 409
    r = dict(moisture=float(d["moisture"]), temp=float(d["temp"]),
             humidity=float(d.get("humidity", 0)), ts=time.time())
    state["readings"][str(pid)] = r
    state["current"] = next((i for i in range(n) if str(i) not in state["readings"]), n)
    new = not os.path.exists(LOG)
    with open(LOG, "a", newline="") as f:
        w = csv.writer(f)
        if new: w.writerow(["time", "point", "moisture_pct", "temp_c", "air_humidity_pct"])
        w.writerow([time.strftime("%F %T"), pid + 1, r["moisture"], r["temp"], r["humidity"]])
    return jsonify(ok=True, point=pid + 1, next=state["current"] + 1)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)        # 0.0.0.0 so the ESP32 can reach it over Wi-Fi
