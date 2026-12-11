"""Restauracje z OpenStreetMap: pobranie, ranking i wybór 2 polecanych + 1 słabszej."""
import json
import math
import re
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlencode

import httpx
from opening_hours import OpeningHours

from .config import DATA_DIR

CACHE_DIR = DATA_DIR / "cache"
# Baza demonstracyjna Lublina (tools/build_lublin.py) i ręczne poprawki zespołu.
LUBLIN_FILE = Path(__file__).parent / "data" / "lublin.json"
MANUAL_FILE = LUBLIN_FILE.with_name("lublin_reczne.json")
LUBLIN_BOUNDS = (51.13, 51.30, 22.45, 22.68)  # szerokość od-do, długość od-do
# Chatbot działa tylko na bazie demonstracyjnej. False włącza z powrotem OpenStreetMap poza Lublinem.
LUBLIN_ONLY = True
DEMO_KINDS = {"rating": (int, float), "ratings_count": int, "opinions": list, "price": int, "promo": str,
              "gluten_free": bool}
GOOD_RATING = 4.0
CACHE_SECONDS = 24 * 3600
HEADERS = {"User-Agent": "asystent-kulinarny-demo/0.1"}
OVERPASS_URLS = [
    "https://ovp.dresel.systems/api/interpreter",
    "https://overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
]
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"

RELATED = [
    {"chinese", "asian", "dumpling", "noodle"},
    {"japanese", "sushi", "ramen", "asian"},
    {"vietnamese", "thai", "korean", "asian"},
    {"pizza", "italian", "pasta"},
    {"burger", "american", "hot_dog", "fries"},
    {"kebab", "turkish", "arab", "lebanese"},
    {"polish", "regional", "pierogi"},
    {"georgian", "armenian", "caucasian"},
    {"mexican", "tex-mex", "latin_american"},
]
# Początek nazwy kuchni rozpoznawany w nazwie lokalu bez tagu cuisine.
NAME_HINTS = {"pizza": "pizz", "sushi": "sushi", "kebab": "kebab", "ramen": "ramen",
              "burger": "burger", "pierogi": "pierog"}
CUISINE_PL = {
    "polish": "polska", "italian": "włoska", "kebab": "kebab", "pizza": "pizza",
    "burger": "burgery", "vietnamese": "wietnamska", "asian": "azjatycka", "sushi": "sushi",
    "thai": "tajska", "mexican": "meksykańska", "indian": "indyjska", "georgian": "gruzińska",
    "japanese": "japońska", "regional": "regionalna", "sandwich": "kanapki",
    "steak_house": "steki", "greek": "grecka", "chicken": "kurczak", "ramen": "ramen",
    "korean": "koreańska", "seafood": "owoce morza", "international": "międzynarodowa",
    "spanish": "hiszpańska", "mediterranean": "śródziemnomorska", "salad": "sałatki",
    "fries": "frytki", "chinese": "chińska", "dumpling": "pierożki", "american": "amerykańska",
    "turkish": "turecka", "lebanese": "libańska", "arab": "arabska", "ukrainian": "ukraińska",
    "french": "francuska", "pierogi": "pierogi", "fish": "ryby", "czech": "czeska",
}
PLAIN = str.maketrans("ąćęłńóśźż", "acelnoszz")
# Model czasem podaje kuchnię po polsku („gruzińska”) albo z dopiskiem („georgian food”),
# a taka nazwa nie pasowała do żadnego tagu i wyszukiwanie pokazywało lokale z inną kuchnią.
PL_STEMS = {v.translate(PLAIN)[:-1]: k for k, v in CUISINE_PL.items() if v.endswith(("ska", "cka"))}
PL_STEMS.update({"chinszczyzn": "chinese", "pizz": "pizza", "burger": "burger", "kebab": "kebab",
                 "pierog": "pierogi", "sushi": "sushi"})
FILLER = {"kuchnia", "food", "cuisine", "jedzenie", "restaurant", "restauracja"}


def cuisine_tag(text):
    words = [w for w in text.lower().translate(PLAIN).replace("_", " ").split()
             if w not in FILLER]
    tag = "_".join(words)
    if tag in CUISINE_PL:
        return tag
    return next((t for stem, t in PL_STEMS.items() if any(w.startswith(stem) for w in words)), tag)


class SourceError(Exception):
    """Nie udało się pobrać danych z zewnętrznego źródła."""


def distance_m(lat1, lon1, lat2, lon2):
    a, b = math.radians(lat1), math.radians(lat2)
    h = (math.sin((b - a) / 2) ** 2
         + math.cos(a) * math.cos(b) * math.sin(math.radians(lon2 - lon1) / 2) ** 2)
    return round(2 * 6371000 * math.asin(math.sqrt(h)))


def is_open(hours, now):
    """True / False / None, gdy nie wiadomo."""
    if not hours:
        return None
    try:
        parsed = OpeningHours(hours, country="PL")
        if parsed.is_open(now):
            return True
        return False if parsed.is_closed(now) else None
    except Exception:  # dane z OSM bywają zapisane niepoprawnie
        return None


def _read_cache(path):
    try:
        return json.loads(path.read_text("utf-8"))
    except (OSError, ValueError):
        return None


def fetch(lat, lon, radius):
    # Zaokrąglenie do ok. 100 m: dokładne położenie nie opuszcza komputera.
    lat, lon = round(lat, 3), round(lon, 3)
    path = CACHE_DIR / f"{lat}_{lon}_{radius}.json"
    cached = _read_cache(path)
    if cached is not None and time.time() - path.stat().st_mtime < CACHE_SECONDS:
        return cached
    query = (f'[out:json][timeout:20];nwr["amenity"~"^(restaurant|fast_food)$"]["name"]'
             f"(around:{radius},{lat},{lon});out center tags;")
    for url in OVERPASS_URLS:
        try:
            response = httpx.post(url, data={"data": query}, headers=HEADERS, timeout=15)
            response.raise_for_status()
            body = response.json()
            if "remark" in body:  # Overpass zgłasza tak błędy mimo kodu 200
                continue
            elements = body["elements"]
        except (httpx.HTTPError, ValueError, KeyError):
            continue
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(elements), "utf-8")
        return elements
    if cached is not None:
        return cached
    raise SourceError("Mapa restauracji jest teraz niedostępna. Spróbuj ponownie za chwilę.")


def _match(tags, cuisine):
    """0: ta kuchnia, 1: zbliżona, 2: inna."""
    if not cuisine:
        return 0
    own = {c.strip() for c in tags.get("cuisine", "").lower().replace(",", ";").split(";")}
    hint = NAME_HINTS.get(cuisine)
    if cuisine in own or (hint and hint in tags["name"].lower()):
        return 0
    return 1 if any(cuisine in group and own & group for group in RELATED) else 2


def _opinion(item):
    return isinstance(item, dict) and isinstance(item.get("text"), str) and type(item.get("stars")) is int


def local_places(lat, lon):
    """Lokale z pliku dla punktu w Lublinie; None, gdy trzeba pytać serwer map."""
    south, north, west, east = LUBLIN_BOUNDS
    if not (south <= lat <= north and west <= lon <= east):
        return None
    data = _read_cache(LUBLIN_FILE)
    if not data:
        return None
    manual = _read_cache(MANUAL_FILE)
    manual = manual if isinstance(manual, dict) else {}
    places = []
    for element in data["elements"]:
        own = manual.get(f"{element['type']}/{element['id']}")
        if isinstance(own, dict):
            # Wpis o złym typie jest pomijany, żeby literówka nie wywróciła wyszukiwania.
            fixed = {k: v for k, v in own.items() if k in DEMO_KINDS and isinstance(v, DEMO_KINDS[k])}
            if "opinions" in fixed:
                fixed["opinions"] = [o for o in fixed["opinions"] if _opinion(o)]
            element = {**element, "demo": {**element["demo"], **fixed}}
        places.append(element)
    return places


def _web(value, host=""):
    """Adres z tagu OSM jako http(s) albo pusty napis. Z hostem: sama nazwa profilu też działa."""
    value = (value or "").split(";")[0].strip()
    if not value or " " in value:
        return ""
    if re.match(r"https?://", value, re.IGNORECASE):
        return value
    if ":" in value.split("/")[0]:  # javascript:, mailto: itp.
        return ""
    if host and "facebook." not in value:
        value = f"{host}/{value.lstrip('@/')}"
    return f"https://{value}"


def _place(element, lat, lon, cuisine, now):
    tags = element["tags"]
    point = element.get("center", element)
    demo = element.get("demo", {})
    address = " ".join(filter(None, (tags.get("addr:street") or tags.get("addr:place"),
                                     tags.get("addr:housenumber"))))
    city = tags.get("addr:city") or ("Lublin" if demo else "")
    query = ", ".join(filter(None, (tags["name"], address, city)))
    if not (address or city):
        query += f", {point['lat']},{point['lon']}"
    return {
        **{key: demo[key] for key in DEMO_KINDS if key in demo},
        "name": tags["name"],
        "cuisine": ", ".join(CUISINE_PL.get(c.strip(), c.strip().replace("_", " "))
                             for c in tags.get("cuisine", "").split(";") if c.strip()),
        "distance_m": distance_m(lat, lon, point["lat"], point["lon"]),
        "hours": tags.get("opening_hours", ""),
        "open": is_open(tags.get("opening_hours"), now),
        "phone": tags.get("phone") or tags.get("contact:phone", ""),
        "address": address,
        "approx_address": bool(address) and element.get("approx_address", False),
        "map_url": f"https://www.openstreetmap.org/{element['type']}/{element['id']}",
        "google_url": "https://www.google.com/maps/search/?" + urlencode({"api": 1, "query": query}),
        "website": _web(tags.get("website") or tags.get("contact:website") or tags.get("url")),
        "facebook": _web(tags.get("contact:facebook") or tags.get("facebook"), "facebook.com"),
        "match": _match(tags, cuisine),
    }


def _low(p):
    return p.get("rating", GOOD_RATING) < GOOD_RATING


def _rank(p):
    # Promocje celowo nie wpływają na kolejność.
    return (p["match"] == 2, p["open"] is False, p["match"], p["open"] is None, _low(p), p["distance_m"])


def _why_weaker(p, better):
    reasons = []
    if p["match"] > better["match"]:
        reasons.append("zbliżona kuchnia" if p["match"] == 1 else "inna kuchnia")
    if p["open"] is False and better["open"] is not False:
        reasons.append("teraz zamknięte")
    if p["open"] is None and better["open"] is True:
        reasons.append("brak godzin otwarcia")
    if _low(p) and not _low(better):
        reasons.append("niższa ocena")
    extra = p["distance_m"] - better["distance_m"]
    if extra > 0:
        reasons.append(f"dalej o {extra} m" if extra < 1000
                       else f"dalej o {extra / 1000:.1f} km".replace(".", ","))
    return reasons


def pick_three(places):
    """Dwie najlepsze i trzecia słabsza, z powodem wynikającym z danych (nie mamy ocen)."""
    ranked = sorted(places, key=_rank)
    top, rest = ranked[:2], ranked[2:]
    for p in top:
        p["role"], p["why"] = "polecana", ""
    if not rest:
        return top
    second = top[1]
    same_kind = [p for p in rest if p["match"] < 2 and p["open"] is not False] or rest
    clearly = [p for p in same_kind if p["match"] > second["match"] or p["open"] != second["open"]
               or _low(p) > _low(second) or p["distance_m"] - second["distance_m"] >= 300]
    third = (clearly or same_kind)[0]
    third["role"] = "słabsza"
    third["why"] = ", ".join(_why_weaker(third, second)) or "niżej w rankingu"
    return top + [third]


def search(lat, lon, cuisine="", name="", diet="", open_now=False, max_price=0, promo_only=False,
           now=None):
    now = now or datetime.now()
    cuisine, name = cuisine_tag(cuisine), name.lower().strip()
    local = local_places(lat, lon)
    if local is None and LUBLIN_ONLY:
        return {"exact_match": False, "demo_data": False, "restaurants": [], "outside": True}
    places = []
    # Plik obejmuje całe miasto, więc można szukać dalej niż przez serwer map.
    for radius in (2000, 5000) if local is None else (2000, 5000, 20000):
        try:
            elements = fetch(lat, lon, radius) if local is None else local
        except SourceError:
            if places:  # szerszy promień zawiódł, ale mniejszy dał wyniki
                break
            raise
        places = []
        for element in elements:
            tags = element.get("tags", {})
            if not tags.get("name") or name not in tags["name"].lower():
                continue
            # Dieta z OSM albo (tylko bezglutenowa) przykładowa z bazy Lublina.
            if diet and tags.get(f"diet:{diet}") not in ("yes", "only") \
                    and element.get("demo", {}).get(diet) is not True:
                continue
            p = _place(element, lat, lon, cuisine, now)
            # Ceny i promocje są tylko w bazie lokalnej; poza nią te filtry nie mają na czym działać.
            if local is not None and ((max_price and p.get("price", math.inf) > max_price)
                                      or (promo_only and not p.get("promo"))):
                continue
            if p["distance_m"] <= radius and not (open_now and p["open"] is False):
                places.append(p)
        exact = [p for p in places if p["match"] == 0]
        if len(exact) >= (1 if name else 3):
            break
    if name:
        # Pytanie o konkretny lokal to nie rekomendacja.
        found = sorted(places, key=_rank)[:3]
        for p in found:
            p["role"], p["why"] = "", ""
    else:
        found = pick_three(places)
    return {"exact_match": any(p["match"] == 0 for p in found), "demo_data": local is not None,
            "restaurants": found}


def geocode(text):
    try:
        response = httpx.get(NOMINATIM_URL, headers=HEADERS, timeout=10, params={
            "format": "jsonv2", "limit": 1, "countrycodes": "pl", "layer": "address",
            "addressdetails": 1, "accept-language": "pl", "q": text})
        response.raise_for_status()
        results = response.json()
        if not results:
            return None
        hit = results[0]
        a = hit.get("address", {})
        street = " ".join(filter(None, (a.get("road"), a.get("house_number"))))
        city = a.get("city") or a.get("town") or a.get("village")
        label = ", ".join(filter(None, (street, city))) or hit["display_name"]
        return {"lat": float(hit["lat"]), "lon": float(hit["lon"]), "label": label}
    except (httpx.HTTPError, ValueError, KeyError) as error:
        raise SourceError("Wyszukiwarka adresów jest niedostępna. Spróbuj za chwilę.") from error
