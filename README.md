# METAR Reader

A small Flask web app that translates cryptic aviation weather reports
(METARs) into plain English. Type in an airport code and get back a
readable summary — sky conditions, temperature, wind, visibility, and
pressure — instead of a string like:

```
METAR KSEA 140453Z 32004KT 10SM SCT100 22/14 A2987 RMK AO2 SLP119 FU SCT100 T02220139 $
```

which becomes:

> Observed at 10:53 PM PDT.
> Scattered Clouds at 10,000 feet.
> Temperature is 72°F (22°C), dewpoint 57°F (14°C).
> Wind is 5 mph from the Northwest.
> Visibility is 10 miles.
> Barometric pressure is 29.87 inHg.

## How it works

- Weather data is fetched live from the free, public
  [aviationweather.gov](https://aviationweather.gov/) API — no API key required.
- `metar_decoder.py` parses the raw METAR string (wind, visibility,
  temperature/dewpoint, sky cover, weather phenomena, altimeter) and
  converts it into plain-English sentences.
- `app.py` is the Flask web app: it takes the airport code from the
  form, calls the weather API, decodes the result, and renders it.

## Requirements

- Python 3.10+

## Installation

1. Clone the repository:

   ```bash
   git clone <your-repo-url>
   cd myproject
   ```

2. Create and activate a virtual environment:

   ```bash
   python3 -m venv venv
   source venv/bin/activate    # Windows: venv\Scripts\activate
   ```

3. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

## Running the app

```bash
python3 app.py
```

By default the app runs at **http://127.0.0.1:5050**. Open that URL in
your browser, type in an airport code (e.g. `KSEA`, `KJFK`, `EGLL`),
and click "Get Weather".

## Running the tests

Install the extra test dependency and run pytest:

```bash
pip install -r requirements-dev.txt
pytest
```

The test suite covers the METAR parsing logic (`tests/test_metar_decoder.py`)
and the Flask routes (`tests/test_app.py`). It mocks the aviationweather.gov
HTTP call, so it runs offline and doesn't depend on live weather data.

## Project structure

```
app.py                    # Flask routes and request handling
metar_decoder.py          # METAR parsing and plain-English formatting
templates/index.html      # Web page (form + results)
tests/                    # Pytest test suite
requirements.txt          # Runtime dependencies
requirements-dev.txt      # Runtime + test dependencies
```

## Notes

- Airport codes are typically 4-letter ICAO identifiers (e.g. `KSEA`
  for Seattle-Tacoma), though many 3-letter IATA codes also work.
- Observation times are displayed in Pacific time (PST/PDT).
- This is a development server (`flask run` / `app.run(debug=True)`) —
  it is not intended for production deployment as-is.
