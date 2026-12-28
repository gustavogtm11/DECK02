"""Clima pelo Open-Meteo (gratuito, sem chave)."""
import os, json, time, threading, urllib.request, urllib.parse, urllib.error
import extras
FILE = os.path.join(extras.DATA, "city.json")
state, changed = {}, threading.Event()

def get(url, timeout=6):
    req = urllib.request.Request(url, headers={"User-Agent": "DeckPC/21.3 (weather)"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        payload = json.load(r)
    if not isinstance(payload, dict):
        raise ValueError("Resposta inválida do serviço de clima")
    return payload

def cities(name):
    name = " ".join(str(name or "").split())[:80]
    if len(name) < 2:
        return []
    q = urllib.parse.urlencode({"name": name, "count": 8, "language": "pt", "format": "json"})
    data = get("https://geocoding-api.open-meteo.com/v1/search?" + q, timeout=7)
    results = data.get("results") or []
    if not isinstance(results, list):
        raise ValueError("O serviço de cidades retornou dados inválidos")
    found = []
    for c in results:
        try:
            label = ", ".join(str(x) for x in (c["name"], c.get("admin1"), c.get("country")) if x)
            found.append({"label": label, "name": str(c["name"]), "lat": float(c["latitude"]), "lon": float(c["longitude"])})
        except (KeyError, TypeError, ValueError):
            continue
    return found

def choose(city):
    if not isinstance(city, dict) or not city.get("name"):
        raise ValueError("Cidade inválida")
    lat, lon = float(city["lat"]), float(city["lon"])
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("Coordenadas inválidas")
    safe = {"name": str(city["name"])[:100], "lat": lat, "lon": lon}
    os.makedirs(os.path.dirname(FILE), exist_ok=True)
    tmp = FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(safe, f, ensure_ascii=False)
    os.replace(tmp, FILE)
    state.clear(); changed.set()

def describe(code):
    for codes, text, icon in (((0,), "Céu limpo", "☀️"), ((1, 2), "Parcialmente nublado", "⛅"), ((3,), "Nublado", "☁️"), ((45, 48), "Neblina", "🌫️"),
                              ((51, 53, 55, 56, 57), "Garoa", "🌦️"), ((61, 63, 65, 66, 67, 80, 81, 82), "Chuva", "🌧️"), ((71, 73, 75, 77, 85, 86), "Neve", "❄️"), ((95, 96, 99), "Tempestade", "⛈️")):
        if code in codes: return text, icon
    return "", ""

def run():
    while True:
        wait = 600
        try:
            with open(FILE, encoding="utf-8") as f: city = json.load(f)
            d = get("https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode({"latitude": city["lat"], "longitude": city["lon"], "timezone": "auto",
                    "current": "temperature_2m,apparent_temperature,relative_humidity_2m,weather_code", "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max"}), timeout=7)
            now, day = d["current"], d["daily"]
            text, icon = describe(now["weather_code"])
            state.update(city=city["name"], temp=round(now["temperature_2m"]), feels=round(now["apparent_temperature"]), humidity=now["relative_humidity_2m"],
                         text=text, icon=icon, max=round(day["temperature_2m_max"][0]), min=round(day["temperature_2m_min"][0]), rain=day["precipitation_probability_max"][0], error="")
        except FileNotFoundError:
            pass
        except Exception as e:
            state["error"] = str(e)[:240]
            print("Clima:", e)
            wait = 90
        changed.wait(wait); changed.clear()
