from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import llm, restaurants

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])


@app.middleware("http")
async def always_fresh(request, call_next):
    """Przeglądarka sprawdza przy każdym wejściu, czy pliki strony się zmieniły. Bez tego po
    aktualizacji potrafiła wziąć nowy app.js ze starym profile.js i strona przestawała działać."""
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-cache"
    return response


class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=2000)


class Location(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class Opinion(BaseModel):
    stars: int
    text: str = Field(max_length=1000)


class Shown(BaseModel):
    """Lokal z ostatnich kart. Pola spoza listy, m.in. linki, są pomijane."""
    name: str = Field(max_length=600)
    cuisine: str = Field("", max_length=600)
    distance_m: int | None = None
    hours: str = Field("", max_length=600)
    open: bool | None = None
    phone: str = Field("", max_length=600)
    address: str = Field("", max_length=600)
    approx_address: bool = False
    role: str = Field("", max_length=50)
    why: str = Field("", max_length=600)
    rating: float | None = None
    ratings_count: int | None = None
    price: int | None = None
    promo: str = Field("", max_length=1000)
    opinions: list[Opinion] = Field([], max_length=20)


class ChatRequest(BaseModel):
    messages: list[Message] = Field(min_length=1, max_length=20)
    location: Location | None = None
    shown: list[Shown] = Field([], max_length=3)
    choose_place: bool = False  # kilka zapisanych miejsc, żadne jeszcze nie wybrane


@app.post("/api/chat")
def chat(request: ChatRequest):
    place = (request.location.lat, request.location.lon) if request.location else None
    try:
        # exclude_unset: brak pola ma zostać brakiem, a nie pustą wartością.
        shown = [p.model_dump(exclude_unset=True) for p in request.shown]
        return llm.chat([m.model_dump() for m in request.messages], place, shown, request.choose_place)
    except (llm.LLMError, restaurants.SourceError) as error:
        raise HTTPException(503, str(error)) from error


@app.get("/api/geocode")
def geocode(q: Annotated[str, Query(min_length=2, max_length=200)]):
    try:
        found = restaurants.geocode(q)
    except restaurants.SourceError as error:
        raise HTTPException(503, str(error)) from error
    if not found:
        raise HTTPException(404, "Nie znaleziono takiego adresu. Dopisz miasto lub popraw ulicę.")
    return found


app.mount("/", StaticFiles(directory=Path(__file__).parent.parent / "static", html=True))
