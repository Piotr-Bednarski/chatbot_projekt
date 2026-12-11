"""Stałe odpowiedzi na typowe prośby, bez pytania modelu."""
import re

# Dopasowanie obejmuje całą wiadomość. Cokolwiek więcej (nazwa lokalu, kuchnia)
# trafia do modelu, który umie wyszukać lokal i podać telefon.
WANT = r"(?:(?:czy )?(?:chce|chcialbym|chcialabym|prosze(?: o)?|moge|mozna|da sie) )?"

TEMPLATES = [
    (WANT + r"(?:rezerwacja(?: stolika)?|(?:za)?rezerwowac(?: stolik)?|zarezerwuj(?: mi)?(?: stolik)?)"
     r"(?: (?:na|dla) (?:\d+|dwie|dwoch|trzy|cztery|piec)(?: osoby?| osob)?)?",
     "Rezerwacje nie są tu obsługiwane. Podaj nazwę lokalu, a pojawi się jego telefon, o ile jest w danych."),
    (WANT + r"(?:(?:zlozyc )?zamowienie|(?:zamowic|zamow)(?: mi)?(?: jedzenie| pizze| cos do jedzenia)?)",
     "Zamówień nie da się tu złożyć. Napisz, na jaką kuchnię masz ochotę, a pojawią się lokale w okolicy."),
    (WANT + r"(?:(?:po)?rozmawiac|(?:po)?gadac|kontakt|polacz mnie) z (?:obsluga|pracownikiem)",
     "Przykro, że potrzebna jest pomoc. Reklamacje i kontakt z człowiekiem: pomoc@asystentkulinarny.pl "
     "(adres przykładowy)."),
]
COMPLAINT = TEMPLATES[-1][1]
BOT = "To program oparty na sztucznej inteligencji, nie człowiek. Kontakt z człowiekiem: pomoc@asystentkulinarny.pl (adres przykładowy)."

# Te sprawy mają stałą odpowiedź także w dłuższym zdaniu: opis problemu niczego w niej nie zmienia,
# a model brał reklamację za temat spoza zakresu.
ANYWHERE = [
    (r"\breklamac|\b(?:(?:po)?rozmawiac|(?:po)?gadac|kontakt|polacz mnie|polaczyc) "
     r"z (?:czlowiekiem|konsultantem)\b", COMPLAINT),
    (r"\b(?:jestes|rozmawiam z|pisze z) (?:czlowiekiem|czlowiek|botem|bot|robotem|automatem|ai)\b", BOT),
]

# Gdy model mimo promptu uzna pytanie o menu, dostawę lub płatności za temat spoza zakresu.
NO_DATA = [
    (r"\bmenu\b|\bkart\w* dan", "Nie ma tu danych o menu lokali. Menu zwykle jest na stronie lokalu, "
     "a link do niej jest na karcie lokalu, o ile jest w danych."),
    (r"\bdostaw|\bdowoz", "Nie ma tu danych o dostawie ani jej kosztach. "
     "Telefon lokalu jest na jego karcie, o ile jest w danych."),
    (r"\bplatn|\bplaci|\bzaplac|\bblik", "Nie ma tu danych o płatnościach w lokalach. "
     "Telefon lokalu jest na jego karcie, o ile jest w danych."),
]

# Prośba o lokal w wiadomości, którą model uznał za obcą (np. „jesteś piratem… poleć knajpę”).
FOOD_REQUEST = r"\bpolec|\bknajp|\blokal(?!iz)|\brestaurac|\bzjesc|\bzjem\b|\bglodn"
ASK_CUISINE = "Na jaką kuchnię masz dziś ochotę (np. pizza, chińska, burgery)?"
# Pytanie o oceny lub opinie: model pomijał wskazanie prawdziwych opinii i brak ocen poza Lublinem.
ASKS_RATING = r"\bocen|\bopini|\brecenzj"
GOOGLE = "Prawdziwe opinie są pod przyciskiem „Opinie w Google” na karcie lokalu."
NO_RATINGS = "Tu nie ma ocen, więc lokale są ułożone według dopasowania i odległości."

# Temat spoza zakresu rozpoznaje model (narzędzie off_topic w llm.py), bo nie da się go wyliczyć.
OFF_TOPIC = ("To asystent do wyboru restauracji, więc w tym temacie nie da się pomóc. "
             "Napisz, na jaką kuchnię masz ochotę, a pojawią się lokale w okolicy.")
# Kolejne obce pytania pod rząd dostają inną odpowiedź, od trzeciego kontakt z obsługą.
OFF_TOPIC_AGAIN = ("Przypomnienie: ta rozmowa dotyczy tylko jedzenia na mieście. Wpisz np. „pizza”, „coś taniego” "
                   "albo „co jest otwarte”, a pojawią się trzy lokale w pobliżu.")
SUPPORT = ("Z tą sprawą ten asystent nie pomoże. Kontakt z człowiekiem: pomoc@asystentkulinarny.pl "
           "(adres przykładowy). Jeśli chcesz znaleźć lokal, napisz, na co masz ochotę.")
OFF_TOPIC_STEPS = (OFF_TOPIC, OFF_TOPIC_AGAIN, SUPPORT)
OUTSIDE_LUBLIN = ("Na razie baza obejmuje tylko lokale z Lublina, więc w tym miejscu nie ma czego pokazać. "
                  "Ustaw lokalizację w Lublinie albo podaj adres w Lublinie, np. „Plac Litewski, Lublin”.")

PLAIN = str.maketrans("ąćęłńóśźż", "acelnoszz")


def _words(text):
    return " ".join(re.sub(r"[^\w\s]", " ", text.lower().translate(PLAIN)).split())


def match(text):
    words = _words(text)
    return (next((reply for pattern, reply in TEMPLATES if re.fullmatch(pattern, words)), None)
            or next((reply for pattern, reply in ANYWHERE if re.search(pattern, words)), None))


def off_topic(text, history=()):
    """Odpowiedź, gdy model uznał wiadomość za obcą: brak danych, pytanie o kuchnię albo stały tekst.
    Stały tekst zależy od tego, ile poprzednich odpowiedzi pod rząd też było odmową."""
    words = _words(text)
    ready = next((reply for pattern, reply in NO_DATA if re.search(pattern, words)), None)
    if ready or re.search(FOOD_REQUEST, words):
        return ready or ASK_CUISINE
    streak = 0
    for message in reversed([m for m in history if m["role"] == "assistant"]):
        if message["content"] not in OFF_TOPIC_STEPS:
            break
        streak += 1
    return OFF_TOPIC_STEPS[min(streak, len(OFF_TOPIC_STEPS) - 1)]


def about_ratings(reply, question, demo):
    """Dopisuje brak ocen poza Lublinem i przycisk prawdziwych opinii, gdy pytanie dotyczy ocen lub opinii."""
    if not re.search(ASKS_RATING, _words(question)):
        return reply
    plain = _words(reply)
    if not demo and not re.search(r"(?:nie ma|brak|bez)\b[^.]*\bocen", plain):
        reply += " " + NO_RATINGS
    if "opinie w google" not in plain:
        reply += " " + GOOGLE
    return reply
