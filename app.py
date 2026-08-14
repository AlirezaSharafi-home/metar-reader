"""METAR Reader web app.

A small Flask application that looks up the current METAR (aviation
weather report) for an airport and renders it as a plain-English
summary. Weather data is sourced live from the public
aviationweather.gov API.
"""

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


def fetch_metar(airport_code: str) -> dict | None:
    """Look up the latest METAR for an airport via aviationweather.gov.

    Args:
        airport_code: ICAO/IATA station identifier, e.g. "KSEA".

    Returns:
        A dict with the raw METAR text, station name, and observation
        time (as a Unix epoch), or None if the airport code is unknown.

    Raises:
        requests.RequestException: If the HTTP request itself fails
            (network error, timeout, non-2xx status, etc.).
    """
    response = requests.get(
        METAR_URL,
        params={"ids": airport_code, "format": "json"},
        timeout=10,
    )
    response.raise_for_status()

    # Unknown airport codes return a 200 with an empty body rather than
    # an error status, so an empty response must be treated as "not found".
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


def format_pacific_time(obs_epoch: int | None) -> str | None:
    """Convert a Unix epoch timestamp to a human-readable Pacific time string.

    Uses the IANA "America/Los_Angeles" zone so the displayed label
    automatically reflects PST or PDT depending on the observation date.

    Args:
        obs_epoch: Observation time as seconds since the Unix epoch (UTC).

    Returns:
        A string like "10:53 PM PDT", or None if no timestamp was given.
    """
    if obs_epoch is None:
        return None
    obs_utc = datetime.fromtimestamp(obs_epoch, tz=timezone.utc)
    obs_pacific = obs_utc.astimezone(PACIFIC_TZ)
    return obs_pacific.strftime("%-I:%M %p %Z")


@app.route("/", methods=["GET", "POST"])
def index():
    """Render the search form and, on submit, the decoded weather report."""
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
