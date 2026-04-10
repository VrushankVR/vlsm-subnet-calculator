"""
app.py — Flask web server for the VLSM Subnet Calculator.

Routes:
  GET  /           → serve the SPA (index.html)
  POST /calculate  → accept JSON, run VLSM, return JSON result
  GET  /health     → quick health-check
"""

from flask import Flask, request, jsonify, render_template
from vlsm import calculate_vlsm

app = Flask(__name__)


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/")
def index():
    return render_template("index.html")


@app.post("/calculate")
def calculate():
    """
    Expected JSON body:
    {
        "network": "192.168.10.0/24",
        "subnets": [
            {"name": "Management", "hosts": 50},
            {"name": "Engineering", "hosts": 100},
            {"name": "Servers",     "hosts": 20}
        ]
    }
    """
    data = request.get_json(silent=True)

    if not data:
        return jsonify({"success": False, "error": "No JSON body received."}), 400

    network = data.get("network", "").strip()
    subnets = data.get("subnets", [])

    if not network:
        return jsonify({"success": False, "error": "Missing 'network' field."}), 400

    if not isinstance(subnets, list) or len(subnets) == 0:
        return jsonify({"success": False, "error": "Provide at least one subnet in 'subnets'."}), 400

    result = calculate_vlsm(network, subnets)
    status_code = 200 if result.success else 422
    return jsonify(result.to_dict()), status_code


@app.get("/health")
def health():
    return jsonify({"status": "ok"}), 200


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    print("Starting VLSM Subnet Calculator...")
    print("Open http://127.0.0.1:5000 in your browser.")
    app.run(debug=True, port=5000)
