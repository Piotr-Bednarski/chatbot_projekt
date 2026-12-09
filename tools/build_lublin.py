"""Buduje app/data/lublin.json.

Nazwy, adresy, godziny i linki pochodzą z OpenStreetMap (brakujące adresy z Nominatim).
Oceny, opinie, ceny i promocje są ZMYŚLONE na potrzeby pokazu i tak mają być oznaczane.

Uruchomienie: python tools/build_lublin.py [--force]
"""
import json
import random
import sys
import time
from datetime import date
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import restaurants as r  # noqa: E402

LUBLIN_AREA = 3602206549  # relacja OSM 2206549: miasto Lublin
QUERY = (f'[out:json][timeout:60];area({LUBLIN_AREA})->.a;'
         'nwr["amenity"~"^(restaurant|fast_food)$"]["name"](area.a);out center tags;')
REVERSE_URL = "https://nominatim.openstreetmap.org/reverse"
ADDRESS_CACHE = r.CACHE_DIR / "lublin_adresy.json"
SEED = "lublin-demo-1"
KEEP = ("name", "amenity", "cuisine", "opening_hours", "phone", "contact:phone", "website",
        "contact:website", "url", "contact:facebook", "facebook")

# Średnia cena na osobę w zł (od, do) według kuchni.
PRICES = {"pizza": (30, 55), "burger": (30, 55), "kebab": (22, 38), "sushi": (55, 110),
          "asian": (30, 55), "polish": (35, 70), "italian": (45, 80), "indian": (45, 75),
          "georgian": (45, 80), "steak_house": (80, 140), "sandwich": (18, 32)}
GROUPS = {"chinese": "asian", "vietnamese": "asian", "thai": "asian", "japanese": "sushi",
          "ramen": "asian", "korean": "asian", "regional": "polish", "pierogi": "polish",
          "turkish": "kebab", "arab": "kebab", "american": "burger"}

FOOD = {
    "pizza": {
        "good": ["Pizza na cienkim cieście, dobrze wypieczona.", "Dużo dodatków i wyrazisty sos pomidorowy.",
                 "Ciasto chrupiące na brzegach, składniki świeże."],
        "mid": ["Pizza poprawna, ale bez zachwytu.", "Ciasto w porządku, dodatków mogłoby być więcej."],
        "bad": ["Pizza dotarła na stół letnia.", "Spód twardy, a dodatków niewiele jak na tę cenę."]},
    "burger": {
        "good": ["Burger soczysty, bułka miękka i lekko przypieczona.", "Mięso dobrze przyprawione, frytki chrupiące."],
        "mid": ["Burger niezły, frytki przeciętne.", "Smacznie, choć porcja mogłaby być większa."],
        "bad": ["Mięso przesuszone, bułka się rozpadała.", "Frytki zimne i miękkie."]},
    "kebab": {
        "good": ["Duża porcja, świeże warzywa i dobry sos.", "Mięso dobrze doprawione, najeść się można do syta."],
        "mid": ["Kebab jak kebab, sosu trochę za dużo.", "Porcja w porządku, smak przeciętny."],
        "bad": ["Więcej surówki niż mięsa.", "Sos zdominował cały smak."]},
    "sushi": {
        "good": ["Rolki świeże i starannie podane.", "Ryba delikatna, ryż dobrze doprawiony."],
        "mid": ["Sushi poprawne, wybór mógłby być szerszy.", "Świeże, ale ryżu sporo w stosunku do ryby."],
        "bad": ["Rolki rozpadały się przy jedzeniu.", "Za tę cenę smak rozczarowuje."]},
    "asian": {
        "good": ["Dania aromatyczne i hojnie nałożone.", "Warzywa chrupiące, sos dobrze zbalansowany."],
        "mid": ["Smacznie, choć przyprawione dość zachowawczo.", "Porcja duża, smak bez niespodzianek."],
        "bad": ["Danie zbyt słodkie i mdłe.", "Makaron rozgotowany."]},
    "polish": {
        "good": ["Domowy smak, zupa jak u babci.", "Pierogi lepione na miejscu, z dobrym farszem."],
        "mid": ["Obiad poprawny, nic szczególnego.", "Porcje uczciwe, doprawienie mogłoby być lepsze."],
        "bad": ["Ziemniaki chłodne, mięso twarde.", "Surówki bez smaku."]},
    "inne": {
        "good": ["Jedzenie świeże i dobrze doprawione.", "Porcje solidne, smak na wysokim poziomie.",
                 "Wszystko podane estetycznie i na ciepło."],
        "mid": ["Jedzenie w porządku, bez fajerwerków.", "Smak poprawny, porcja średnia."],
        "bad": ["Danie przeciętne i letnie.", "Porcja mała w stosunku do ceny."]},
}
SERVICE = {
    "good": ["Obsługa miła i sprawna.", "Krótki czas oczekiwania.", "Przytulne wnętrze, można spokojnie posiedzieć.",
             "Ceny uczciwe jak na tę jakość."],
    "mid": ["Obsługa uprzejma, ale trochę zagoniona.", "W godzinach szczytu trzeba poczekać.",
            "Lokal niewielki, bywa głośno."],
    "bad": ["Czas oczekiwania zdecydowanie za długi.", "Obsługa wyraźnie nie nadążała."],
}
CLOSING = {
    "good": ["Polecam!", "Na pewno warto wrócić.", "Dobre miejsce na obiad po pracy."],
    "mid": ["Można dać szansę.", "Do powtórzenia, jeśli będzie po drodze."],
    "bad": ["Tym razem bez polecenia.", "Raczej nie wrócę."],
}
PROMOS = ["-10% na dania główne od poniedziałku do czwartku", "Zestaw lunchowy 12:00-15:00 w dni robocze w niższej cenie",
          "Napój gratis do dania głównego", "-15% dla studentów z legitymacją", "-20% na odbiór własny we wtorki",
          "-10% w godzinach 15:00-17:00", "Deser za 1 zł przy zamówieniu od 60 zł"]
GROUP_PROMOS = {"pizza": "Druga pizza -50% w środy", "burger": "Frytki gratis do burgera w czwartki",
                "sushi": "-20% na zestawy sushi w poniedziałki", "kebab": "Większy rozmiar w cenie mniejszego w piątki"}


def group(tags):
    for cuisine in tags.get("cuisine", "").lower().replace(",", ";").split(";"):
        cuisine = GROUPS.get(cuisine.strip(), cuisine.strip())
        if cuisine in PRICES:
            return cuisine
    name = tags["name"].lower()
    return next((kind for kind, hint in r.NAME_HINTS.items() if hint in name and kind in PRICES),
                "polish" if "pierog" in name else "inne")


def opinion(rng, kind, rating):
    stars = min(5, max(2, round(rng.gauss(rating, 0.7))))
    tone = "good" if stars >= 4 else "mid" if stars == 3 else "bad"
    parts = [rng.choice(FOOD.get(kind, FOOD["inne"])[tone])]
    if rng.random() < 0.7:
        parts.append(rng.choice(SERVICE[tone]))
    if rng.random() < 0.4:
        parts.append(rng.choice(CLOSING[tone]))
    return stars, parts


def demo(element):
    """Zmyślone dane; to samo ziarno i lokal dają zawsze ten sam wynik."""
    rng = random.Random(f"{SEED}:{element['type']}/{element['id']}")
    tags = element["tags"]
    kind = group(tags)
    low, high = PRICES.get(kind, (22, 40) if tags.get("amenity") == "fast_food" else (40, 75))
    rating = round(min(4.9, max(3.4, rng.gauss(4.35, 0.3))), 1)
    opinions, used = [], set()
    while len(opinions) < 3:
        stars, parts = opinion(rng, kind, rating)
        if used.isdisjoint(parts):  # żadne zdanie nie powtarza się w obrębie lokalu
            used.update(parts)
            opinions.append({"stars": stars, "text": " ".join(parts)})
    promo = ""
    if rng.random() < 0.25:
        promo = rng.choice(PROMOS + [GROUP_PROMOS[kind]] * 3 if kind in GROUP_PROMOS else PROMOS)
    return {"rating": rating,
            "ratings_count": int(min(2500, max(12, rng.lognormvariate(5.6, 0.9)))),
            "opinions": opinions,
            "price": rng.randint(low, high),
            "promo": promo}


def download():
    for url in r.OVERPASS_URLS:
        print("Pobieranie:", url, flush=True)
        try:
            response = httpx.post(url, data={"data": QUERY}, headers=r.HEADERS, timeout=90)
            response.raise_for_status()
            body = response.json()
            if "remark" not in body and body["elements"]:
                return body["elements"]
        except (httpx.HTTPError, ValueError, KeyError) as error:
            print("  błąd:", error)
    sys.exit("Żaden serwer map nie odpowiedział. Spróbuj za kilka minut.")


def reverse(lat, lon):
    response = httpx.get(REVERSE_URL, headers=r.HEADERS, timeout=15, params={
        "format": "jsonv2", "lat": lat, "lon": lon, "zoom": 18, "addressdetails": 1, "accept-language": "pl"})
    response.raise_for_status()
    a = response.json().get("address", {})
    return {"street": a.get("road") or a.get("pedestrian") or a.get("square") or "",
            "number": a.get("house_number", "")}


def fill_addresses(elements):
    """Najwyżej jedno zapytanie na sekundę (zasady Nominatim). Postęp zostaje na dysku."""
    known = r._read_cache(ADDRESS_CACHE) or {}
    missing = [e for e in elements if not (e["tags"].get("addr:street") or e["tags"].get("addr:place"))]
    failures = 0
    for index, element in enumerate(missing, 1):
        key = f"{element['type']}/{element['id']}"
        if key not in known:
            try:
                known[key] = reverse(element["lat"], element["lon"])
                failures = 0
            except (httpx.HTTPError, ValueError) as error:
                failures += 1
                print("  adres niepobrany:", key, error)
                if failures == 5:
                    sys.exit("Wyszukiwarka adresów nie odpowiada. Uruchom skrypt ponownie później.")
            ADDRESS_CACHE.parent.mkdir(parents=True, exist_ok=True)
            ADDRESS_CACHE.write_text(json.dumps(known, ensure_ascii=False), "utf-8")
            time.sleep(1.1)
        if index % 25 == 0 or index == len(missing):
            print(f"Adresy: {index}/{len(missing)}", flush=True)
        found = known.get(key)
        if found and found["street"]:
            element["tags"]["addr:street"] = found["street"]
            element["tags"].pop("addr:housenumber", None)
            if found["number"]:
                element["tags"]["addr:housenumber"] = found["number"]
            element["approx_address"] = True


def main():
    if r.LUBLIN_FILE.exists() and "--force" not in sys.argv:
        sys.exit(f"{r.LUBLIN_FILE} już istnieje. Dodaj --force, żeby zbudować od nowa.")
    elements = []
    for raw in sorted(download(), key=lambda e: (e["type"], e["id"])):
        point = raw.get("center", raw)
        tags = {k: v for k, v in raw["tags"].items() if k in KEEP or k.startswith(("addr:", "diet:"))}
        elements.append({"type": raw["type"], "id": raw["id"], "lat": point["lat"], "lon": point["lon"],
                         "tags": tags})
    fill_addresses(elements)
    for element in elements:
        element["demo"] = demo(element)
    r.LUBLIN_FILE.parent.mkdir(parents=True, exist_ok=True)
    r.LUBLIN_FILE.write_text(json.dumps({
        "uwaga": "Oceny, opinie, ceny i promocje w polu demo są zmyślone na potrzeby pokazu.",
        "zrodlo": "© OpenStreetMap contributors (ODbL)", "pobrano": date.today().isoformat(),
        "elements": elements}, ensure_ascii=False, indent=1), "utf-8")
    print(f"Zapisano {len(elements)} lokali w {r.LUBLIN_FILE}")


if __name__ == "__main__":
    main()
