# Asystent Kulinarny (demo)

Chatbot polecający restauracje w okolicy. Na pytanie o lokal pokazuje do trzech lokali, zwykle dwa polecane i jeden słabszy, z podanym powodem.

Działa w przeglądarce na Twoim komputerze. Odpowiedzi pisze model AI w usłudze Groq, a lokale pochodzą wyłącznie z bazy demonstracyjnej Lublina.

## W skrócie

| | |
|---|---|
| **Platforma i model** | Groq (https://groq.com), model `openai/gpt-oss-120b`. Gdy nie odpowie (np. limit), aplikacja sama przechodzi na `openai/gpt-oss-20b`. |
| **Klucz API** | Plik `.env` **poza folderem projektu**: Windows `%LOCALAPPDATA%\asystent-kulinarny\.env`, macOS/Linux `~/asystent-kulinarny/.env`. Na Windowsie `start.bat` sam tworzy ten plik i otwiera go w Notatniku. Szczegóły: [Klucz API](#klucz-api). |
| **Baza danych** | `app/data/lublin.json`: 360 restauracji i barów z Lublina. Oceny, opinie, ceny i promocje są wymyślone. Szczegóły: [Baza danych](#baza-danych). |
| **Narzędzia** | Model ma dwa narzędzia, oba tylko do odczytu: **wyszukanie lokali** w bazie (`search_restaurants`) i oznaczenie pytania spoza tematu (`off_topic`). Nie rezerwuje, nie składa zamówień i nie wysyła maili. Szczegóły: [Narzędzia chatbota](#narzędzia-chatbota). |
| **Prompt systemowy** | `app/prompt.md` |

W repozytorium nie ma żadnego klucza. Wzór pliku z pustym miejscem na klucz to `.env.example`.

## Czego potrzebujesz

- **Python 3.10 lub nowszy**: https://www.python.org/downloads/
- **Klucz API Groq** (darmowy): załóż konto na https://console.groq.com/keys i kliknij „Create API Key”. Klucz zaczyna się od `gsk_`.
- **Internet**: model AI działa online.

## Uruchomienie na Windowsie

1. Zainstaluj Pythona. W instalatorze **zaznacz „Add python.exe to PATH”**.
2. Pobierz projekt: `git clone https://github.com/Piotr-Bednarski/chatbot_projekt.git` albo na GitHubie **Code → Download ZIP** i rozpakuj.
3. Otwórz folder projektu i kliknij dwukrotnie **`start.bat`**.
4. Przy pierwszym uruchomieniu skrypt:
   - utworzy środowisko i zainstaluje biblioteki z `requirements.txt` (minuta lub dwie),
   - skopiuje `.env.example` do `%LOCALAPPDATA%\asystent-kulinarny\.env` i otworzy ten plik w Notatniku.
5. W Notatniku wklej klucz zaraz po `GROQ_API_KEY=`, bez spacji i cudzysłowów:

   ```
   GROQ_API_KEY=gsk_twój_klucz
   ```

   Zapisz (Ctrl+S) i zamknij Notatnik. Skrypt ruszy dalej dopiero po zamknięciu Notatnika.
6. Po kilku sekundach przeglądarka sama otworzy http://localhost:8000.

Aby zatrzymać aplikację, zamknij czarne okno konsoli. Kolejne uruchomienia to znów dwuklik w `start.bat`. Klucza nie trzeba już wpisywać.

## Uruchomienie na macOS i Linuksie

`start.bat` działa tylko na Windowsie, więc tutaj wpisujesz kilka poleceń w Terminalu.

1. Zainstaluj Pythona (macOS: https://www.python.org/downloads/ lub `brew install python`). Sprawdź: `python3 --version`.
2. Przejdź do folderu projektu, np. `cd ~/Downloads/asystent-kulinarny`.
3. **Tylko za pierwszym razem** przygotuj środowisko i plik z kluczem:

   ```bash
   mkdir -p ~/asystent-kulinarny
   python3 -m venv ~/asystent-kulinarny/venv
   ~/asystent-kulinarny/venv/bin/pip install -r requirements.txt
   cp .env.example ~/asystent-kulinarny/.env
   open -e ~/asystent-kulinarny/.env      # na Linuksie np. nano ~/asystent-kulinarny/.env
   ```

   Wklej klucz po `GROQ_API_KEY=`, zapisz i zamknij edytor.

4. Uruchom aplikację (przy każdym uruchomieniu, będąc w folderze projektu):

   ```bash
   ~/asystent-kulinarny/venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
   ```

5. Otwórz w przeglądarce http://localhost:8000.

Aby zatrzymać aplikację, naciśnij Ctrl+C w Terminalu.

## Klucz API

Aplikacja czyta klucz z tego pliku (albo ze zmiennej środowiskowej `GROQ_API_KEY`, jeśli jest ustawiona w systemie):

| System | Plik z kluczem |
|---|---|
| Windows | `%LOCALAPPDATA%\asystent-kulinarny\.env` (zwykle `C:\Users\<nazwa>\AppData\Local\asystent-kulinarny\.env`) |
| macOS / Linux | `~/asystent-kulinarny/.env` |

Plik `.env` w folderze projektu **nie jest czytany**. Klucz leży poza projektem, żeby nie trafił przypadkiem do repozytorium ani do chmury (OneDrive, Dropbox), w której może leżeć folder projektu.

Zmiana klucza: otwórz ten plik, popraw linię `GROQ_API_KEY=...`, zapisz i uruchom aplikację ponownie. Na Windowsie najszybciej: Win+R, wpisz `notepad %LOCALAPPDATA%\asystent-kulinarny\.env`, Enter.

Opcjonalnie w tym samym pliku można zmienić listę modeli (`GROQ_MODELS`, opis w `.env.example`).

## Pierwsza rozmowa

1. Zaakceptuj ekran zgody. Możesz podać imię albo pominąć ten krok (imię zostaje w przeglądarce).
2. Ustaw lokalizację: wpisz adres albo kliknij „Użyj mojej lokalizacji”. **Żeby zobaczyć bazę demonstracyjną, podaj adres w Lublinie**, np. `Plac Litewski, Lublin`. Poza Lublinem chatbot odpowiada, że ma tylko bazę Lublina, i nie pokazuje lokali. W zakładce „Wiedza o użytkowniku” można zapisać do 5 lokalizacji (np. dom i praca). Przy kilku zapisanych chatbot przy pierwszym wyszukiwaniu w rozmowie pyta, od której szukać, i pamięta wybór do odświeżenia strony; zmienisz go przyciskiem z nazwą miejsca u góry ekranu.
3. Przykładowe pytania:
   - „Polecisz coś z kuchni gruzińskiej?”
   - „Gdzie zjem tanio, do 30 zł?”
   - „Szukam czegoś bezglutenowego”
   - „Jakie są promocje w okolicy?”
   - „Najlepsze restauracje przy alei Witosa w Lublinie” (szuka przy adresie z wiadomości, nie przy zapisanej lokalizacji)
   - „Chcę zarezerwować stolik” (stała odpowiedź, bez modelu)
   - „Jaka jutro pogoda?” (temat spoza zakresu)

## Narzędzia chatbota

Model ma dwa narzędzia (function calling), oba tylko do odczytu:

- **`search_restaurants`** wyszukuje lokale w bazie Lublina w pobliżu ustawionej lokalizacji albo adresu podanego w wiadomości. Parametry: kuchnia, nazwa lokalu, dieta, „otwarte teraz”, cena maksymalna, tylko promocje oraz miejsce podane w wiadomości (adres zamieniany na współrzędne przez Nominatim). Wynik to trzy karty lokali.
- **`off_topic`** oznacza pytanie spoza tematu restauracji. Aplikacja odpowiada wtedy stałym tekstem, innym przy kolejnych takich pytaniach pod rząd: najpierw mówi, do czego służy, potem przypomina to innymi słowami, a od trzeciego razu podaje adres kontaktowy (`pomoc@asystentkulinarny.pl`, adres przykładowy, ten sam co przy reklamacjach). Normalne pytanie zeruje licznik.

Chatbot **niczego nie zapisuje ani nie wysyła**: nie robi rezerwacji, nie składa zamówień, nie wysyła maili. Na krótkie prośby o rezerwację lub zamówienie oraz na reklamację, prośbę o kontakt z człowiekiem albo pytanie „czy jesteś botem” odpowiada stałym tekstem z `app/templates.py`, bez udziału modelu. Dłuższe wiadomości ocenia model.

## Baza danych

**Co zawiera:** `app/data/lublin.json` to 360 restauracji i barów szybkiej obsługi z Lublina. Oceny, liczby ocen, opinie, ceny i promocje są **wymyślone** (generator z ustalonym ziarnem w `tools/build_lublin.py`) i nie opisują tych firm. Oznaczenie „dania bezglutenowe” to również dane przykładowe, wpisane ręcznie w `app/data/lublin_reczne.json`. Nazwy, kuchnie, godziny otwarcia, telefony i linki pochodzą z OpenStreetMap, a brakujące adresy z Nominatim. Baza nie zawiera danych żadnych osób.

### Jak dopisać rekord testowy

Otwórz `app/data/lublin.json` i na końcu listy `"elements"` dopisz obiekt (po przecinku za poprzednim). Restart aplikacji nie jest potrzebny, plik jest czytany przy każdym wyszukiwaniu.

```json
{
  "type": "node",
  "id": 1,
  "lat": 51.2484,
  "lon": 22.5590,
  "tags": {
    "amenity": "restaurant",
    "name": "Testowa Gruzinka",
    "cuisine": "georgian",
    "addr:street": "Testowa",
    "addr:housenumber": "1",
    "opening_hours": "Mo-Su 00:00-24:00"
  },
  "demo": {
    "rating": 4.9,
    "ratings_count": 12,
    "price": 40,
    "promo": "Test -50%",
    "opinions": [{"stars": 5, "text": "Rekord testowy."}]
  }
}
```

- `id`: dowolna liczba, której nie ma jeszcze w pliku.
- `lat`, `lon`: punkt w Lublinie (szerokość 51,13–51,30, długość 22,45–22,68). Przykład wyżej leży przy Placu Litewskim.
- `tags.cuisine`: kuchnia po angielsku jak w OpenStreetMap, np. `pizza`, `sushi`, `polish`, `georgian`.
- `tags.opening_hours`: format OpenStreetMap; bez tego pola lokal ma nieznane godziny.
- `demo`: wszystkie pola opcjonalne. Można dodać `"gluten_free": true`, żeby lokal pojawiał się przy pytaniu o jedzenie bezglutenowe.

Sprawdzenie: ustaw lokalizację `Plac Litewski, Lublin` i zapytaj „Polecisz coś z kuchni gruzińskiej?”. Testowy lokal powinien być pierwszy.

Istniejące lokale można też poprawić bez ruszania głównego pliku: w `app/data/lublin_reczne.json`, np. `{"node/123": {"price": 45, "promo": ""}}`. Identyfikator lokalu jest na końcu linku „Pokaż na mapie”. Dostępne pola: `rating`, `ratings_count`, `price`, `promo`, `opinions`, `gluten_free`.

Przebudowa bazy od zera (kilka minut, nadpisuje `lublin.json`):

- Windows: `"%LOCALAPPDATA%\asystent-kulinarny\venv\Scripts\python.exe" tools\build_lublin.py --force`
- macOS/Linux: `~/asystent-kulinarny/venv/bin/python tools/build_lublin.py --force`

## Najczęstsze problemy

| Objaw | Co zrobić |
|---|---|
| „Brak klucza GROQ_API_KEY” | Klucz nie jest wpisany w plik z sekcji [Klucz API](#klucz-api) (nie w `.env` w folderze projektu). Wklej go po `GROQ_API_KEY=` bez spacji i cudzysłowów, uruchom ponownie. |
| „Klucz GROQ_API_KEY jest nieprawidłowy” | Skopiuj klucz jeszcze raz z https://console.groq.com/keys albo utwórz nowy. |
| „Darmowy limit zapytań został chwilowo wyczerpany” | Odczekaj minutę i spróbuj ponownie. |
| „Na razie baza obejmuje tylko lokale z Lublina” | Lokalizacja jest poza Lublinem. Ustaw adres w Lublinie, np. `Plac Litewski, Lublin`. |
| Windows: `'python' is not recognized…` | Zainstaluj Pythona ponownie z zaznaczonym „Add python.exe to PATH”. |
| Port 8000 jest zajęty | Zamknij inne okno z uruchomioną aplikacją. Na macOS/Linuksie możesz zmienić `--port 8000` na `--port 8001` i otworzyć http://localhost:8001. |

## Prywatność

Treść rozmowy (ostatnie wiadomości i dane pokazanych lokali, bez imienia i współrzędnych) trafia do Groq, który pisze odpowiedzi. Imię, zapisane lokalizacje (do 5) i ulubione lokale zapisują się w przeglądarce (`localStorage`). Widać je i można je usunąć w zakładce „Wiedza o użytkowniku”. Imię nie jest wysyłane do serwera ani do modelu. Nazwy zapisanych miejsc zostają w przeglądarce, a lokalny serwer dostaje tylko współrzędne wybranego miejsca. Do wyszukiwarki Nominatim trafia tylko adres wpisany na ekranie „Gdzie szukać?” albo podany w wiadomości.

## Jak wybierane są trzy lokale

Ranking uwzględnia kuchnię, godziny otwarcia, w Lublinie także ocenę (poniżej 4,0 lokal spada niżej), a na końcu odległość. Promocje nie wpływają na kolejność. „Słabszy” lokal ma podany powód na karcie.

## Testy

Testy automatyczne nie wywołują modelu AI, więc nie zużywają limitu Groq ani nie potrzebują klucza.

- Windows: `"%LOCALAPPDATA%\asystent-kulinarny\venv\Scripts\python.exe" -m pytest`
- macOS/Linux: `~/asystent-kulinarny/venv/bin/python -m pytest`

## Struktura kodu

- `app/main.py`: API (FastAPI)
- `app/llm.py`: połączenie z Groq, definicje narzędzi, przełączanie na zapasowy model
- `app/prompt.md`: prompt systemowy
- `app/restaurants.py`: baza Lublina i ranking (`LUBLIN_ONLY = False` włącza OpenStreetMap poza Lublinem)
- `app/templates.py`: stałe odpowiedzi (rezerwacje, zamówienia, reklamacje, kontakt z człowiekiem, „czy to bot”; po decyzji modelu także tematy spoza zakresu i brak danych o menu, dostawie i płatnościach)
- `app/config.py`: wczytanie klucza z pliku `.env`
- `app/data/`: baza demonstracyjna i ręczne poprawki
- `tools/build_lublin.py`: budowa bazy demonstracyjnej
- `static/`: interfejs (HTML, CSS, JS); czcionki Overpass i Doto na licencji SIL OFL
- `tests/test_core.py`: testy

## Dane

© OpenStreetMap contributors (ODbL).
