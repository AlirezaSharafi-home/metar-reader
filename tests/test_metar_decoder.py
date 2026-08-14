from metar_decoder import (
    c_to_f,
    decode_metar,
    degrees_to_compass,
    kt_to_mph,
    parse_altimeter,
    parse_sky_condition,
    parse_temperature,
    parse_visibility,
    parse_weather,
    parse_wind,
    plain_english_lines,
)


def test_c_to_f():
    assert c_to_f(0) == 32
    assert c_to_f(100) == 212
    assert c_to_f(22) == 72


def test_kt_to_mph():
    assert kt_to_mph(0) == 0
    assert kt_to_mph(10) == 12


def test_degrees_to_compass():
    assert degrees_to_compass(0) == "North"
    assert degrees_to_compass(90) == "East"
    assert degrees_to_compass(180) == "South"
    assert degrees_to_compass(330) == "North-Northwest"


class TestParseTemperature:
    def test_positive_temp_and_dewpoint(self):
        result = parse_temperature("22/14")
        assert result == {"temp_c": 22, "temp_f": 72, "dewpoint_c": 14, "dewpoint_f": 57}

    def test_negative_temp(self):
        result = parse_temperature("M05/M12")
        assert result["temp_c"] == -5
        assert result["dewpoint_c"] == -12

    def test_missing_dewpoint(self):
        result = parse_temperature("22/")
        assert "dewpoint_c" not in result

    def test_invalid_token_returns_none(self):
        assert parse_temperature("NOTATEMP") is None


class TestParseWind:
    def test_normal_wind(self):
        result = parse_wind("33004KT")
        assert result["speed_kt"] == 4
        assert result["direction"] == "North-Northwest"

    def test_calm_wind(self):
        result = parse_wind("00000KT")
        assert result["direction"] == "Calm"

    def test_variable_wind(self):
        result = parse_wind("VRB03KT")
        assert result["direction"] == "Variable"

    def test_gusting_wind(self):
        result = parse_wind("18010G18KT")
        assert result["gust_kt"] == 18
        assert result["gust_mph"] == kt_to_mph(18)

    def test_invalid_token_returns_none(self):
        assert parse_wind("10SM") is None


class TestParseVisibility:
    def test_statute_miles(self):
        assert parse_visibility("10SM") == {"visibility_sm": 10.0}

    def test_fractional_miles(self):
        result = parse_visibility("1/2SM")
        assert result["visibility_sm"] == 0.5

    def test_meters_converted_to_miles(self):
        result = parse_visibility("1600")
        assert result["visibility_sm"] == round(1600 / 1609.34, 1)

    def test_invalid_token_returns_none(self):
        assert parse_visibility("KT") is None


class TestParseWeather:
    def test_heavy_thunderstorm_rain(self):
        assert parse_weather("+TSRA") == "Heavy Thunderstorm Rain"

    def test_light_rain(self):
        assert parse_weather("-RA") == "Light Rain"

    def test_mist_no_intensity(self):
        assert parse_weather("BR") == "Mist"

    def test_invalid_token_returns_none(self):
        assert parse_weather("10SM") is None


class TestParseSkyCondition:
    def test_scattered_clouds_with_height(self):
        result = parse_sky_condition("SCT100")
        assert result["description"] == "Scattered Clouds"
        assert result["height_ft"] == 10000

    def test_clear_skies_no_height(self):
        result = parse_sky_condition("CLR")
        assert "height_ft" not in result

    def test_cumulonimbus(self):
        result = parse_sky_condition("OVC015CB")
        assert result["cloud_type"] == "Cumulonimbus"

    def test_invalid_token_returns_none(self):
        assert parse_sky_condition("22/14") is None


class TestParseAltimeter:
    def test_inches_of_mercury(self):
        assert parse_altimeter("A2986") == {"altimeter_inhg": 29.86}

    def test_hectopascals(self):
        assert parse_altimeter("Q1013") == {"altimeter_hpa": 1013}

    def test_invalid_token_returns_none(self):
        assert parse_altimeter("10SM") is None


class TestDecodeMetar:
    def test_full_report(self):
        raw = "METAR KSEA 140353Z 33004KT 10SM FEW050 SCT100 22/14 A2986 RMK AO2 SLP116"
        decoded = decode_metar(raw)
        assert decoded["station"] == "KSEA"
        assert decoded["observation_time"] == {"day": 14, "hour": 3, "minute": 53}
        assert decoded["wind"]["speed_kt"] == 4
        assert decoded["visibility"]["visibility_sm"] == 10.0
        assert len(decoded["sky_conditions"]) == 2
        assert decoded["temperature"]["temp_c"] == 22
        assert decoded["altimeter"] == {"altimeter_inhg": 29.86}

    def test_remarks_are_ignored(self):
        raw = "METAR KJFK 131951Z 18010KT 10SM CLR 28/19 A3000 RMK AO2 T02220139"
        decoded = decode_metar(raw)
        # Nothing from the RMK section should leak into the parsed fields.
        assert decoded["altimeter"] == {"altimeter_inhg": 30.00}

    def test_thunderstorm_report(self):
        raw = "METAR KORD 132251Z 27015KT 1/2SM +TSRA BKN008 OVC015CB 18/17 A2989"
        decoded = decode_metar(raw)
        assert decoded["weather"] == ["Heavy Thunderstorm Rain"]
        assert decoded["visibility"]["visibility_sm"] == 0.5


class TestPlainEnglishLines:
    def test_uses_explicit_observed_at_when_given(self):
        decoded = decode_metar("METAR KSEA 140353Z 33004KT 10SM CLR 22/14 A2986")
        lines = plain_english_lines(decoded, observed_at="8:53 PM PDT")
        assert lines[0] == "Observed at 8:53 PM PDT."

    def test_falls_back_to_utc_when_no_observed_at(self):
        decoded = decode_metar("METAR KSEA 140353Z 33004KT 10SM CLR 22/14 A2986")
        lines = plain_english_lines(decoded)
        assert lines[0] == "Observed at 03:53 UTC."

    def test_calm_wind_reads_as_calm(self):
        decoded = decode_metar("METAR KDEN 132353Z 00000KT 10SM CLR M05/M12 A3025")
        lines = plain_english_lines(decoded)
        assert "Wind is calm." in lines

    def test_gusting_wind_line(self):
        decoded = decode_metar("METAR KJFK 131951Z 18010G18KT 10SM CLR 28/19 A3000")
        lines = plain_english_lines(decoded)
        wind_line = next(line for line in lines if line.startswith("Wind"))
        assert "gusting to" in wind_line
