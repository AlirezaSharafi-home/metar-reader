import json
from datetime import datetime, timezone
from unittest.mock import Mock, patch

import pytest
import requests

from app import fetch_metar, format_pacific_time, app


@pytest.fixture
def client():
    app.config.update(TESTING=True)
    with app.test_client() as test_client:
        yield test_client


def _mock_response(payload):
    """Build a Mock standing in for requests.Response with a JSON body."""
    response = Mock()
    response.text = json.dumps(payload)
    response.json.return_value = payload
    response.raise_for_status.return_value = None
    return response


KSEA_PAYLOAD = [
    {
        "rawOb": "METAR KSEA 140353Z 33004KT 10SM CLR 22/14 A2986",
        "name": "Seattle-Tacoma Intl, WA, US",
        "obsTime": 1786679580,
    }
]


class TestFetchMetar:
    @patch("app.requests.get")
    def test_returns_parsed_station_data(self, mock_get):
        mock_get.return_value = _mock_response(KSEA_PAYLOAD)
        result = fetch_metar("KSEA")
        assert result["raw"] == KSEA_PAYLOAD[0]["rawOb"]
        assert result["station_name"] == "Seattle-Tacoma Intl, WA, US"
        assert result["obs_epoch"] == 1786679580

    @patch("app.requests.get")
    def test_unknown_airport_returns_none(self, mock_get):
        # aviationweather.gov replies with HTTP 200 and an empty body
        # for airport codes it doesn't recognize.
        response = Mock()
        response.text = ""
        response.raise_for_status.return_value = None
        mock_get.return_value = response
        assert fetch_metar("ZZZZ") is None

    @patch("app.requests.get")
    def test_empty_json_array_returns_none(self, mock_get):
        mock_get.return_value = _mock_response([])
        assert fetch_metar("ZZZZ") is None


class TestFormatPacificTime:
    def test_none_epoch_returns_none(self):
        assert format_pacific_time(None) is None

    def test_summer_epoch_shows_pdt(self):
        epoch = datetime(2026, 7, 15, 12, 0, tzinfo=timezone.utc).timestamp()
        assert format_pacific_time(epoch) == "5:00 AM PDT"

    def test_winter_epoch_shows_pst(self):
        epoch = datetime(2026, 1, 15, 12, 0, tzinfo=timezone.utc).timestamp()
        assert format_pacific_time(epoch) == "4:00 AM PST"


class TestIndexRoute:
    def test_get_renders_form(self, client):
        response = client.get("/")
        assert response.status_code == 200
        assert b"METAR Reader" in response.data

    @patch("app.requests.get")
    def test_post_valid_airport_shows_summary(self, mock_get, client):
        mock_get.return_value = _mock_response(KSEA_PAYLOAD)
        response = client.post("/", data={"airport_code": "ksea"})
        assert response.status_code == 200
        assert b"Seattle-Tacoma Intl" in response.data
        assert b"Wind is 5 mph" in response.data

    def test_post_rejects_malformed_code(self, client):
        response = client.post("/", data={"airport_code": "1"})
        assert b"valid 3-4 letter airport code" in response.data

    @patch("app.requests.get")
    def test_post_unknown_airport_shows_not_found(self, mock_get, client):
        response = Mock()
        response.text = ""
        response.raise_for_status.return_value = None
        mock_get.return_value = response
        response_data = client.post("/", data={"airport_code": "ZZZZ"})
        assert b"No METAR data found" in response_data.data

    @patch("app.requests.get")
    def test_post_network_error_shows_friendly_message(self, mock_get, client):
        mock_get.side_effect = requests.ConnectionError("boom")
        response = client.post("/", data={"airport_code": "KSEA"})
        assert b"Could not reach the weather service" in response.data
