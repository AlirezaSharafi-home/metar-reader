import re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import requests
from flask import Flask, render_template, request

from metar_decoder import decode_metar, plain_english_lines

app = Flask(__name__)

METAR_URL = "https://aviationweather.gov/api/data/metar"
AIRPORT_CODE_PATTERN = re.compile(r"^[A-Za-z0-9]{3,4}$")
PACIFIC_TZ = ZoneInfo("America/Los_Angeles")


def fetch_metar(airport_code):
    response = requests.get(
        METAR_URL,
        params={"ids": airport_code, "format": "json"},
        timeout=10,
    )
    response.raise_for_status()
    if not response.text.strip():
        return None
    stations = response.json()
    if not stations:
        return None
    station = stations[0]
    return {
        "raw": station.get("rawOb", "").strip(),
        "station_name": station.get("name"),
        "obs_epoch": station.get("obsTime"),
    }


def format_pacific_time(obs_epoch):
    if obs_epoch is None:
        return None
    obs_utc = datetime.fromtimestamp(obs_epoch, tz=timezone.utc)
    obs_pacific = obs_utc.astimezone(PACIFIC_TZ)
    return obs_pacific.strftime("%-I:%M %p %Z")


@app.route("/", methods=["GET", "POST"])
def index():
    context = {
        "airport_code": "",
        "station_name": None,
        "raw_metar": None,
        "summary_lines": None,
        "error": None,
    }

    if request.method == "POST":
        airport_code = request.form.get("airport_code", "").strip().upper()
        context["airport_code"] = airport_code

        if not AIRPORT_CODE_PATTERN.match(airport_code):
            context["error"] = "Please enter a valid 3-4 letter airport code (e.g. KSEA, SEA)."
            return render_template("index.html", **context)

        try:
            data = fetch_metar(airport_code)
        except requests.RequestException:
            context["error"] = "Could not reach the weather service. Please try again."
            return render_template("index.html", **context)

        if not data or not data["raw"]:
            context["error"] = f"No METAR data found for '{airport_code}'. Check the airport code and try again."
            return render_template("index.html", **context)

        decoded = decode_metar(data["raw"])
        context["raw_metar"] = data["raw"]
        context["station_name"] = data["station_name"]
        observed_at = format_pacific_time(data["obs_epoch"])
        context["summary_lines"] = plain_english_lines(decoded, observed_at=observed_at)

    return render_template("index.html", **context)


if __name__ == "__main__":
    app.run(debug=True, port=5050)
