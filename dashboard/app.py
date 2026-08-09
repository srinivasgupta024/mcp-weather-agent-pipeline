"""
Weather Dashboard Flask app.
Serves a user interface to visualize current conditions, multi-day forecasts, and recommendations.
"""

import os
from flask import Flask, jsonify, render_template, request

import weather_broker

app = Flask(__name__)


@app.route("/healthz")
def healthz():
    return jsonify({"status": "ok"})


@app.errorhandler(Exception)
def handle_exception(err):
    """Ensure all unhandled errors return JSON (not an HTML error page)."""
    status_code = getattr(err, "code", 500)
    if not isinstance(status_code, int):
        status_code = 500
    return jsonify({"error": str(err)}), status_code


@app.route("/")
def index():
    """Dashboard UI showing current and forecast weather details."""
    return render_template("index.html")


@app.route("/api/current")
def api_current():
    """Get current weather conditions for a given location."""
    location = request.args.get("location", "")
    if not location:
        return jsonify({"error": "Location query parameter is required"}), 400
    try:
        data = weather_broker.get_current_weather(location)
        return jsonify(data)
    except Exception as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/forecast")
def api_forecast():
    """Get daily forecast for a given location."""
    location = request.args.get("location", "")
    days = int(request.args.get("days", 3))
    if not location:
        return jsonify({"error": "Location query parameter is required"}), 400
    try:
        data = weather_broker.get_forecast(location, days)
        return jsonify(data)
    except Exception as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/recommendation")
def api_recommendation():
    """Get travel recommendation for a location and target date."""
    location = request.args.get("location", "")
    date_str = request.args.get("date", "")
    if not location or not date_str:
        return jsonify({"error": "Both location and date parameters are required"}), 400
    try:
        data = weather_broker.get_travel_recommendation(location, date_str)
        return jsonify(data)
    except Exception as e:
        return jsonify({"error": str(e)}), 400


if __name__ == "__main__":
    host = os.getenv("FLASK_RUN_HOST", "0.0.0.0")
    port = int(os.getenv("FLASK_RUN_PORT", 8001))
    app.run(debug=True, host=host, port=port)
