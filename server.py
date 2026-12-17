"""Dashboard server for the Arduino Mega 2560 soil node.
Install:  pip install flask pyserial
Run:      python server.py            (finds the Mega automatically)
          python server.py COM3       (or name the port: COM3, /dev/ttyACM0, ...)
Then open http://localhost:5000  (any browser).
Close the Arduino IDE Serial Monitor first: only one program can use the port."""
import csv, json, os, sys, threading, time
import serial, serial.tools.list_ports
from flask import Flask, jsonify, request, send_from_directory

app = Flask(__name__, static_folder="static")
state = {"plot": None, "readings": {}, "current": 0}
LOG = "readings_log.csv"                       # permanent record of every reading
dev, lock = None, threading.Lock()

def find_port():
    if len(sys.argv) > 1:
        return sys.argv[1]
    for p in serial.tools.list_ports.comports():
        if p.vid in (0x2341, 0x2A03, 0x1A86) or any(k in (p.description or "") for k in ("Arduino", "Mega", "CH340")):
            return p.device                    # official Mega, or a CH340 clone
    return None

def connect():
    global dev
    port = find_port()
    if not port:
        print("No Mega found. Plug it in, or run: python server.py <port>"); return
    try:
        dev = serial.Serial(port, 9600, timeout=1)
        time.sleep(2)                          # the Mega resets when the port opens
        print("Mega connected on", port)
    except serial.SerialException as e:
        dev = None; print("Could not open", port, "-", e)

def save_reading(pid, d):
    r = dict(moisture=float(d["moisture"]), temp=float(d["temp"]),
             humidity=float(d.get("humidity", 0)), ts=time.time())
    state["readings"][str(pid)] = r
    n = len(state["plot"]["points"])
    state["current"] = next((i for i in range(n) if str(i) not in state["readings"]), n)
    new = not os.path.exists(LOG)
    with open(LOG, "a", newline="") as f:
        w = csv.writer(f)
        if new: w.writerow(["time", "point", "moisture_pct", "temp_c", "air_humidity_pct", "raw_adc"])
        w.writerow([time.strftime("%F %T"), pid + 1, r["moisture"], r["temp"], r["humidity"], d.get("raw", "")])

@app.get("/")
def index():
    return send_from_directory(".", "index.html")

@app.get("/api/state")
def get_state():
    return jsonify(**state, device=dev.port if dev else None)

@app.post("/api/plot")                         # dashboard sends the generated points
def set_plot():
    state.update(plot=request.get_json(), readings={}, current=0)
    return jsonify(ok=True)

@app.post("/api/current")                      # farmer clicks a point to measure it again
def set_current():
    state["current"] = int(request.get_json()["id"])
    return jsonify(ok=True)

@app.post("/api/measure")                      # "Take reading" button: ask the Mega for a reading
def measure():
    global dev
    if not state["plot"]:
        return jsonify(error="Generate points first"), 409
    pid = state["current"]
    if pid >= len(state["plot"]["points"]):
        return jsonify(error="All points are already measured"), 409
    if dev is None:
        connect()
    if dev is None:
        return jsonify(error="Mega not found. Plug it in, close the Serial Monitor, then restart server.py"), 503
    with lock:
        try:
            dev.reset_input_buffer(); dev.write(b"R")
            data, end = None, time.time() + 5
            while time.time() < end and data is None:
                line = dev.readline().decode(errors="ignore").strip()
                if line.startswith("{"): data = json.loads(line)
        except (serial.SerialException, ValueError):
            dev = None
            return jsonify(error="Lost connection to the Mega. Check the USB cable and try again"), 503
    if data is None:
        return jsonify(error="The Mega did not reply. Is mega_soil_node.ino uploaded?"), 504
    if "error" in data:
        return jsonify(error="DHT11 read failed. Check its wiring and try again"), 502
    save_reading(pid, data)
    return jsonify(ok=True, point=pid + 1, **data)

if __name__ == "__main__":
    connect()
    app.run(host="127.0.0.1", port=5000)
