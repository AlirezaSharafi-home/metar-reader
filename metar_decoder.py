import re

COMPASS_POINTS = [
    "North", "North-Northeast", "Northeast", "East-Northeast",
    "East", "East-Southeast", "Southeast", "South-Southeast",
    "South", "South-Southwest", "Southwest", "West-Southwest",
    "West", "West-Northwest", "Northwest", "North-Northwest",
]

WEATHER_INTENSITY = {"-": "Light", "+": "Heavy", "VC": "Nearby"}

WEATHER_DESCRIPTOR = {
    "MI": "Shallow", "BC": "Patchy", "PR": "Partial", "TS": "Thunderstorm",
    "BL": "Blowing", "SH": "Showers", "DR": "Drifting", "FZ": "Freezing",
}

WEATHER_PHENOMENON = {
    "DZ": "Drizzle", "RA": "Rain", "SN": "Snow", "SG": "Snow Grains",
    "IC": "Ice Crystals", "PL": "Ice Pellets", "GR": "Hail",
    "GS": "Small Hail/Snow Pellets", "UP": "Unknown Precipitation",
    "BR": "Mist", "FG": "Fog", "FU": "Smoke", "VA": "Volcanic Ash",
    "DU": "Widespread Dust", "SA": "Sand", "HZ": "Haze", "PY": "Spray",
    "PO": "Dust/Sand Whirls", "SQ": "Squalls", "FC": "Funnel Cloud",
    "SS": "Sandstorm", "DS": "Duststorm",
}

SKY_COVER = {
    "SKC": "Sky Clear", "CLR": "Clear Skies", "NSC": "No Significant Clouds",
    "NCD": "No Clouds Detected", "FEW": "A Few Clouds", "SCT": "Scattered Clouds",
    "BKN": "Broken Clouds", "OVC": "Overcast", "VV": "Sky Obscured",
}


def c_to_f(celsius):
    return round(celsius * 9 / 5 + 32)


def kt_to_mph(knots):
    return round(knots * 1.15078)


def degrees_to_compass(degrees):
    index = round(degrees / 22.5) % 16
    return COMPASS_POINTS[index]


def parse_temperature(token):
    match = re.fullmatch(r"(M?\d{2})/(M?\d{2})?", token)
    if not match:
        return None
    temp_raw, dew_raw = match.groups()
    temp_c = -int(temp_raw[1:]) if temp_raw.startswith("M") else int(temp_raw)
    result = {"temp_c": temp_c, "temp_f": c_to_f(temp_c)}
    if dew_raw:
        dew_c = -int(dew_raw[1:]) if dew_raw.startswith("M") else int(dew_raw)
        result["dewpoint_c"] = dew_c
        result["dewpoint_f"] = c_to_f(dew_c)
    return result


def parse_wind(token):
    match = re.fullmatch(r"(VRB|\d{3})(\d{2,3})(?:G(\d{2,3}))?KT", token)
    if not match:
        return None
    direction_raw, speed_raw, gust_raw = match.groups()
    result = {"speed_kt": int(speed_raw), "speed_mph": kt_to_mph(int(speed_raw))}
    if int(speed_raw) == 0:
        result["direction"] = "Calm"
    elif direction_raw == "VRB":
        result["direction"] = "Variable"
    else:
        degrees = int(direction_raw)
        result["direction_degrees"] = degrees
        result["direction"] = degrees_to_compass(degrees)
    if gust_raw:
        result["gust_kt"] = int(gust_raw)
        result["gust_mph"] = kt_to_mph(int(gust_raw))
    return result


def parse_visibility(token):
    if re.fullmatch(r"\d{4}", token):
        meters = int(token)
        return {"visibility_sm": round(meters / 1609.34, 1)}
    match = re.fullmatch(r"(\d+)?\s?(\d/\d)?SM", token)
    if not match or token == "SM":
        return None
    whole, frac = match.groups()
    value = (int(whole) if whole else 0) + (
        int(frac.split("/")[0]) / int(frac.split("/")[1]) if frac else 0
    )
    return {"visibility_sm": value}


def parse_weather(token):
    pattern = r"^(-|\+|VC)?((?:MI|BC|PR|TS|BL|SH|DR|FZ)*)((?:DZ|RA|SN|SG|IC|PL|GR|GS|UP|BR|FG|FU|VA|DU|SA|HZ|PY|PO|SQ|FC|SS|DS)+)$"
    match = re.match(pattern, token)
    if not match:
        return None
    intensity_raw, descriptor_raw, phenomena_raw = match.groups()
    parts = []
    if intensity_raw:
        parts.append(WEATHER_INTENSITY[intensity_raw])
    for i in range(0, len(descriptor_raw), 2):
        parts.append(WEATHER_DESCRIPTOR[descriptor_raw[i:i + 2]])
    phenomena_words = []
    for i in range(0, len(phenomena_raw), 2):
        phenomena_words.append(WEATHER_PHENOMENON[phenomena_raw[i:i + 2]])
    parts.append(" and ".join(phenomena_words))
    return " ".join(parts)


def parse_sky_condition(token):
    match = re.fullmatch(r"(SKC|CLR|NSC|NCD|FEW|SCT|BKN|OVC|VV)(\d{3})?(CB|TCU)?", token)
    if not match:
        return None
    cover, height_raw, cloud_type = match.groups()
    result = {"cover": cover, "description": SKY_COVER[cover]}
    if height_raw:
        result["height_ft"] = int(height_raw) * 100
    if cloud_type == "CB":
        result["cloud_type"] = "Cumulonimbus"
    elif cloud_type == "TCU":
        result["cloud_type"] = "Towering Cumulus"
    return result


def parse_altimeter(token):
    match = re.fullmatch(r"A(\d{4})", token)
    if match:
        return {"altimeter_inhg": int(match.group(1)) / 100}
    match = re.fullmatch(r"Q(\d{4})", token)
    if match:
        return {"altimeter_hpa": int(match.group(1))}
    return None


def decode_metar(raw_metar):
    raw_metar = raw_metar.strip()
    tokens = raw_metar.split()
    if tokens and tokens[0] == "METAR":
        tokens = tokens[1:]

    result = {
        "raw": raw_metar,
        "station": None,
        "observation_time": None,
        "wind": None,
        "visibility": None,
        "weather": [],
        "sky_conditions": [],
        "temperature": None,
        "altimeter": None,
        "auto": False,
    }

    idx = 0
    if idx < len(tokens) and re.fullmatch(r"[A-Z]{4}", tokens[idx]):
        result["station"] = tokens[idx]
        idx += 1

    if idx < len(tokens) and re.fullmatch(r"\d{6}Z", tokens[idx]):
        raw_time = tokens[idx]
        result["observation_time"] = {
            "day": int(raw_time[0:2]),
            "hour": int(raw_time[2:4]),
            "minute": int(raw_time[4:6]),
        }
        idx += 1

    if idx < len(tokens) and tokens[idx] == "AUTO":
        result["auto"] = True
        idx += 1

    remaining = tokens[idx:]
    for token in remaining:
        if token in ("RMK",):
            break
        if result["wind"] is None:
            wind = parse_wind(token)
            if wind:
                result["wind"] = wind
                continue
        if re.fullmatch(r"\d{3}V\d{3}", token):
            continue
        if result["visibility"] is None:
            vis = parse_visibility(token)
            if vis:
                result["visibility"] = vis
                continue
        weather = parse_weather(token)
        if weather:
            result["weather"].append(weather)
            continue
        sky = parse_sky_condition(token)
        if sky:
            result["sky_conditions"].append(sky)
            continue
        altimeter = parse_altimeter(token)
        if altimeter:
            result["altimeter"] = altimeter
            continue
        temperature = parse_temperature(token)
        if temperature:
            result["temperature"] = temperature
            continue

    return result


def summarize_sky(sky_conditions):
    if not sky_conditions:
        return "Sky condition unavailable"
    best = sky_conditions[-1]
    if best["cover"] in ("SKC", "CLR", "NSC", "NCD"):
        return best["description"]
    if "height_ft" in best:
        return f"{best['description']} at {best['height_ft']:,} feet"
    return best["description"]


def plain_english_lines(decoded, observed_at=None):
    lines = []

    if observed_at:
        lines.append(f"Observed at {observed_at}.")
    else:
        obs = decoded.get("observation_time")
        if obs:
            lines.append(f"Observed at {obs['hour']:02d}:{obs['minute']:02d} UTC.")

    weather = decoded.get("weather")
    sky = decoded.get("sky_conditions")
    if weather:
        lines.append(", ".join(weather) + ".")
    elif sky:
        lines.append(summarize_sky(sky) + ".")
    else:
        lines.append("No significant weather reported.")

    temp = decoded.get("temperature")
    if temp:
        sentence = f"Temperature is {temp['temp_f']}°F ({temp['temp_c']}°C)"
        if "dewpoint_f" in temp:
            sentence += f", dewpoint {temp['dewpoint_f']}°F ({temp['dewpoint_c']}°C)"
        lines.append(sentence + ".")

    wind = decoded.get("wind")
    if wind and wind["direction"] == "Calm":
        lines.append("Wind is calm.")
    elif wind:
        if wind["direction"] == "Variable":
            sentence = f"Wind is variable at {wind['speed_mph']} mph"
        else:
            sentence = f"Wind is {wind['speed_mph']} mph from the {wind['direction']}"
        if "gust_mph" in wind:
            sentence += f", gusting to {wind['gust_mph']} mph"
        lines.append(sentence + ".")
    else:
        lines.append("Wind is calm.")

    visibility = decoded.get("visibility")
    if visibility:
        lines.append(f"Visibility is {visibility['visibility_sm']} miles.")

    altimeter = decoded.get("altimeter")
    if altimeter:
        if "altimeter_inhg" in altimeter:
            lines.append(f"Barometric pressure is {altimeter['altimeter_inhg']:.2f} inHg.")
        else:
            lines.append(f"Barometric pressure is {altimeter['altimeter_hpa']} hPa.")

    return lines
