"use strict";
const $ = (id) => document.getElementById(id);
const HELLO = "Tu Asystent Kulinarny, program oparty na AI. Baza obejmuje lokale z Lublina: napisz, na co masz ochotę, a pojawią się trzy lokale w okolicy, z przykładowymi ocenami, cenami i promocjami. Rezerwacji, zamówień i reklamacji tu nie załatwisz, a menu jeszcze nie ma.";
const VIEWS = ["consent", "who", "locate", "chat", "profile"];
const history = [];
let profile = loadProfile();
// Wybrane miejsce z profile.places, tylko na tę rozmowę. Przy kilku zapisanych chatbot pyta, od którego szukać.
let place = startPlace();
// Do serwera idą tylko współrzędne, bez etykiety i imienia.
const coords = (p) => (p ? { lat: p.lat, lon: p.lon } : null);
let back = "chat";
let busy = false;
let shown = []; // lokale z ostatnich kart, żeby model znał je przy dopytaniach

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text) node.textContent = text;
  return node;
}

function add(node, follow = true) {
  $("log").append(node);
  if (follow) node.scrollIntoView({ block: "nearest" });
  return node;
}

// Jak w zwykłych czatach: początek odpowiedzi na górze okna, czyta się od pierwszego słowa.
function toTop(node) {
  const log = $("log");
  log.scrollTop += node.getBoundingClientRect().top - log.getBoundingClientRect().top - 12;
}

function show(id) {
  for (const view of VIEWS) $(view).hidden = view !== id;
  const intro = id === "consent" || id === "who";
  $("place").hidden = intro;
  $("tabs").hidden = intro;
  for (const tab of $("tabs").children) tab.setAttribute("aria-current", tab.dataset.view === id ? "page" : "false");
  if (id === "profile") renderProfile();
  if (id === "chat") {
    $("log").scrollTop = $("log").scrollHeight;
    $("text").focus();
  }
}

function startPlace() {
  return profile.places.length === 1 ? profile.places[0] : null;
}

function persist() {
  $("storage-warning").hidden = saveProfile(profile);
}

// Napis na tablicy kierunkowej; przewija się tylko, gdy miejsce faktycznie się zmienia.
function renderPlace() {
  const board = $("place");
  const label = place?.label ?? "";
  const changed = board.dataset.label !== undefined && board.dataset.label !== label;
  board.dataset.label = label;
  const empty = profile.places.length > 1 ? "Wybierz lokalizację" : "Ustaw lokalizację";
  const dest = el("span", changed ? "dest flip" : "dest", label || empty);
  board.replaceChildren(dest, ...(label ? [" ", el("span", "change", "zmień")] : []));
}

function paintHeart(button) {
  const on = profile.favorites.some((f) => f.map_url === button.dataset.fav);
  button.textContent = on ? "♥" : "♡";
  button.setAttribute("aria-pressed", on);
}

function renderFavorites() {
  $("no-favorites").hidden = profile.favorites.length > 0;
  $("favorites").replaceChildren(...profile.favorites.map(stop));
}

function refreshFavorites() {
  const focused = $("favorites").contains(document.activeElement);
  renderFavorites();
  document.querySelectorAll(".heart").forEach(paintHeart);
  if (focused) $("favorites-title").focus();
}

function toggleFavorite(r) {
  const index = profile.favorites.findIndex((f) => f.map_url === r.map_url);
  if (index >= 0) profile.favorites.splice(index, 1);
  else profile.favorites.push(Object.fromEntries(FAVORITE_FIELDS.map((key) => [key, r[key] ?? ""])));
  persist();
  refreshFavorites();
}

function renderProfile() {
  $("profile-name").value = profile.name ?? "";
  $("name-status").textContent = "";
  $("no-places").hidden = profile.places.length > 0;
  $("profile-places").replaceChildren(...profile.places.map((p) => {
    const li = el("li", "", p.label);
    const remove = el("button", "plain", "Usuń");
    remove.type = "button";
    remove.setAttribute("aria-label", `Usuń: ${p.label}`);
    remove.onclick = () => removePlace(p);
    li.append(" ", remove);
    return li;
  }));
  $("place-add").hidden = profile.places.length >= MAX_PLACES;
  renderFavorites();
}

async function api(url, options) {
  let response;
  try {
    response = await fetch(url, options);
  } catch {
    throw new Error("Brak połączenia z aplikacją. Sprawdź, czy okno start.bat jest otwarte.");
  }
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(typeof body.detail === "string" ? body.detail : "Coś poszło nie tak. Spróbuj ponownie.");
  }
  return body;
}

const metres = (m) => (m < 1000 ? `${m} m` : `${(m / 1000).toFixed(1).replace(".", ",")} km`);

const DAYS = { Mo: "pn", Tu: "wt", We: "śr", Th: "czw", Fr: "pt", Sa: "sob", Su: "nd", PH: "święta", off: "zamknięte" };
const polishHours = (h) => h.replace(/\b(Mo|Tu|We|Th|Fr|Sa|Su|PH|off)\b/g, (d) => DAYS[d]);

function link(text, href) {
  const a = el("a", "", text);
  a.href = href;
  if (/^https?:/i.test(href)) {
    a.target = "_blank";
    a.rel = "noopener";
  }
  return a;
}

// Oceny, opinie, ceny i promocje to dane przykładowe z bazy Lublina.
function demoInfo(r) {
  const nodes = [];
  const facts = el("div", "facts");
  if (r.rating) {
    const rating = el("span", "rating", `★ ${r.rating.toFixed(1).replace(".", ",")} `);
    rating.append(el("span", "count", `(ocen: ${r.ratings_count})`));
    facts.append(rating);
  }
  if (r.price) facts.append(el("span", "price", `ok. ${r.price} zł/os.`));
  if (r.gluten_free) facts.append(el("span", "price", "dania bezglutenowe"));
  if (facts.hasChildNodes()) {
    facts.append(el("span", "sample", "przykład"));
    nodes.push(facts);
  }
  if (r.promo) nodes.push(el("div", "promo", `Promocja (przykład): ${r.promo}`));
  if (r.opinions?.length) {
    const box = el("details", "info");
    box.append(el("summary", "", "Przykładowe opinie"),
      ...r.opinions.map((o) => el("p", "", `★ ${o.stars}: ${o.text}`)));
    nodes.push(box);
  }
  return nodes;
}

function stop(r) {
  const li = el("li", r.role === "słabsza" ? "stop weaker" : "stop");
  const head = el("div", "head");
  head.append(el("h3", "", r.name));
  // Ulubione nie mają odległości ani stanu otwarcia, bo te się dezaktualizują.
  if ("distance_m" in r) head.append(el("span", "dist", metres(r.distance_m)));
  const heart = el("button", "heart");
  heart.type = "button";
  heart.dataset.fav = r.map_url;
  heart.setAttribute("aria-label", `Ulubione: ${r.name}`);
  heart.onclick = () => toggleFavorite(r);
  paintHeart(heart);
  head.append(heart);
  li.append(head);
  if (r.role) li.append(el("div", "badge", r.role === "słabsza" ? `Słabsza opcja: ${r.why}` : "Polecana"));
  const info = [r.cuisine, r.approx_address ? `okolice: ${r.address}` : r.address].filter(Boolean).join(", ");
  if (info) li.append(el("div", "info", info));
  const hours = el("div", "info");
  if ("open" in r) {
    const [cls, label] = r.open === true ? ["is-open", "Otwarte"]
      : r.open === false ? ["is-closed", "Zamknięte"] : ["", "Nie wiadomo, czy otwarte"];
    hours.append(el("span", cls, label), r.hours ? ` (${polishHours(r.hours)})` : "");
  } else if (r.hours) {
    hours.append(`Godziny: ${polishHours(r.hours)}`);
  }
  if (hours.hasChildNodes()) li.append(hours);
  li.append(...demoInfo(r));
  const links = el("div", "links");
  const phone = r.phone.split(";")[0].trim();
  if (phone) links.append(link(phone, `tel:${phone.replace(/[^\d+]/g, "")}`));
  links.append(link("Pokaż na mapie", r.map_url));
  if (r.google_url) links.append(link("Opinie w Google", r.google_url));
  if (r.website) links.append(link("Strona", r.website));
  if (r.facebook) links.append(link("Facebook", r.facebook));
  li.append(links);
  return li;
}

const still = matchMedia("(prefers-reduced-motion: reduce)");

// Dopisuje odpowiedź po literce. Czytnik ekranu dostaje od razu całość z .sr.
function type(text) {
  const node = el("div", "msg bot");
  if (still.matches) {
    node.textContent = text;
    add(node, false);
    toTop(node);
    return Promise.resolve(node);
  }
  const shown = el("span");
  shown.setAttribute("aria-hidden", "true");
  node.append(el("span", "sr", text), shown);
  add(node, false);
  toTop(node);
  const chars = Array.from(text);
  const ms = Math.min(20, 3000 / chars.length);
  return new Promise((done) => {
    const start = performance.now();
    let skip = false;
    node.onclick = () => { skip = true; };
    const log = $("log");
    let last = log.scrollTop;
    const step = (now) => {
      const count = skip ? chars.length : Math.min(chars.length, Math.ceil((now - start) / ms));
      shown.textContent = chars.slice(0, Math.max(0, count)).join("");
      // Zjeżdża razem z tekstem, aż początek odpowiedzi dojdzie do góry. Przewinięcie ręką w górę wyłącza to.
      if (log.scrollTop >= last - 2) {
        toTop(node);
        last = log.scrollTop;
      } else {
        node.dataset.free = ""; // użytkownik przewinął sam, więc karty już go nie przesuną
      }
      if (count < chars.length) requestAnimationFrame(step);
      else done(node);
    };
    requestAnimationFrame(step);
  });
}

async function say(text) {
  if (busy) return;
  add(el("div", "msg me", text));
  history.push({ role: "user", content: text });
  await ask(text);
}

// Wysyła rozmowę z ostatnim pytaniem już w history; przy wielu miejscach może wrócić z pytaniem „od którego?”.
async function ask(text) {
  busy = true;
  $("send").disabled = true;
  for (const b of $("quick").children) b.disabled = true;
  const typing = add(el("div", "msg bot typing", "Chatbot pisze…"));
  const at = place;
  try {
    const data = await api("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        messages: history.slice(-6), location: coords(at), shown,
        choose_place: !at && profile.places.length > 1,
      }),
    });
    // Wyniki dla miejsca zmienionego w trakcie czekania są już nieaktualne.
    if (data.restaurants.length && at === place) shown = data.restaurants;
    history.push({ role: "assistant", content: data.reply.slice(0, 2000) });
    typing.remove();
    const reply = await type(data.reply);
    if (data.backup_model) {
      add(el("div", "msg model-note", `Tę odpowiedź napisał model zapasowy (${data.backup_model}), bo główny model był chwilowo niedostępny.`), false);
    }
    if (data.near) add(el("div", "msg model-note", `Szukano w okolicy: ${data.near}.`), false);
    if (data.restaurants.length) {
      const list = el("ol", "route");
      list.append(...data.restaurants.map(stop));
      add(list, false);
    }
    if (data.choose_place) add(placeChooser(text), false);
    if (!("free" in reply.dataset)) toTop(reply); // pokazuje też karty pod krótką odpowiedzią, ale bez ucinania jej początku
  } catch (error) {
    history.pop();
    if (!$("text").value) $("text").value = text;
    add(el("div", "msg error", error.message));
  } finally {
    typing.remove();
    busy = false;
    $("send").disabled = false;
    for (const b of $("quick").children) b.disabled = false;
  }
}

// Przyciski z zapisanymi miejscami pod pytaniem „od której lokalizacji?”.
function placeChooser(text) {
  const row = el("div", "quick choose");
  for (const p of profile.places) {
    const button = el("button", "", p.label);
    button.type = "button";
    button.onclick = () => {
      if (busy || !profile.places.includes(p)) return;
      row.remove();
      pickPlace(p);
      add(el("div", "msg me", p.label));
      history.pop(); // pytanie „od której?” nie jest potrzebne modelowi
      ask(text);
    };
    row.append(button);
  }
  return row;
}

function pickPlace(p) {
  if (p !== place) shown = []; // odległości liczone od poprzedniego miejsca
  place = p;
  renderPlace();
}

function removePlace(p) {
  profile.places = profile.places.filter((x) => x !== p);
  if (place === p) {
    place = null;
    shown = [];
  }
  if (!place) place = startPlace();
  persist();
  renderPlace();
  renderProfile();
}

function renderSavedPlaces() {
  $("saved-places").hidden = profile.places.length === 0;
  $("saved-list").replaceChildren(...profile.places.map((p) => {
    const button = el("button", "", p.label);
    button.type = "button";
    button.setAttribute("aria-pressed", p === place);
    button.onclick = () => {
      pickPlace(p);
      show(back);
    };
    return button;
  }));
}

function openLocate(from) {
  back = from;
  $("locate-status").textContent = "";
  renderSavedPlaces();
  show("locate");
}

function setPlace(lat, lon, label) {
  const round = (n) => Math.round(n * 1e4) / 1e4; // ok. 10 m
  const at = { lat: round(lat), lon: round(lon), label };
  // To samo miejsce (ok. 20 m) zastępuje stary wpis zamiast dublować go na liście.
  const index = profile.places.findIndex((p) => Math.abs(p.lat - at.lat) < 2e-4 && Math.abs(p.lon - at.lon) < 2e-4);
  if (index < 0 && profile.places.length >= MAX_PLACES) {
    $("locate-status").textContent = `Można zapisać najwyżej ${MAX_PLACES} lokalizacji. Usuń którąś w zakładce „Wiedza o użytkowniku”.`;
    return;
  }
  if (index >= 0) profile.places[index] = at;
  else profile.places.push(at);
  persist();
  pickPlace(at);
  $("locate-status").textContent = "";
  show(back);
}

function enter() {
  add(el("div", "msg bot", `Cześć${profile.name ? `, ${profile.name}` : ""}! ${HELLO}`));
  if (place || profile.places.length > 1) show("chat");
  else openLocate("chat");
}

function setName(name) {
  profile.name = name.trim();
  persist();
}

$("agree").onclick = () => {
  if (profile.name === undefined) show("who");
  else enter();
};
$("who-form").onsubmit = (event) => {
  event.preventDefault();
  setName($("who-name").value);
  enter();
};
$("who-skip").onclick = () => {
  setName("");
  enter();
};
$("tabs").onclick = (event) => {
  const view = event.target.dataset.view;
  if (view) show(view);
};
$("name-form").onsubmit = (event) => {
  event.preventDefault();
  setName($("profile-name").value);
  $("profile-name").value = profile.name;
  $("name-status").textContent = "Zapisano.";
};
$("place-add").onclick = () => openLocate("profile");
$("forget").onclick = () => {
  if (!confirm("Usunąć imię, zapisane lokalizacje i ulubione lokale?")) return;
  if (clearProfile()) location.reload();
  else $("storage-warning").hidden = false;
};
$("place").onclick = () => openLocate($("locate").hidden ? ($("profile").hidden ? "chat" : "profile") : back);
$("skip").onclick = () => show(back);
window.onstorage = (event) => {
  if (event.key !== PROFILE_KEY && event.key !== null) return;
  profile = loadProfile();
  // Zmiana ulubionych w drugiej karcie nie rusza miejsca ani pokazanych lokali.
  const next = profile.places.find((p) => p.lat === place?.lat && p.lon === place?.lon) ?? startPlace();
  if (next?.lat !== place?.lat || next?.lon !== place?.lon) shown = [];
  place = next;
  renderPlace();
  refreshFavorites();
  if (!$("profile").hidden) renderProfile();
};
renderPlace();

$("gps").onclick = () => {
  const status = $("locate-status");
  if (!navigator.geolocation) {
    status.textContent = "Ta przeglądarka nie udostępnia lokalizacji. Wpisz adres powyżej.";
    return;
  }
  status.textContent = "Ustalanie lokalizacji…";
  navigator.geolocation.getCurrentPosition(
    ({ coords }) => {
      setPlace(coords.latitude, coords.longitude, "Moja lokalizacja");
      if (coords.accuracy > 1000) {
        add(el("div", "msg bot", `Lokalizacja jest niedokładna (do ${metres(Math.round(coords.accuracy))}). Dla lepszych wyników wpisz adres u góry ekranu.`));
      }
    },
    () => { status.textContent = "Nie udało się ustalić lokalizacji. Wpisz adres powyżej."; },
    { enableHighAccuracy: true, timeout: 10000, maximumAge: 300000 },
  );
};

$("address").onsubmit = async (event) => {
  event.preventDefault();
  $("locate-status").textContent = "Szukanie adresu…";
  try {
    const found = await api(`/api/geocode?q=${encodeURIComponent($("q").value.trim())}`);
    setPlace(found.lat, found.lon, found.label);
  } catch (error) {
    $("locate-status").textContent = error.message;
  }
};

$("form").onsubmit = (event) => {
  event.preventDefault();
  const text = $("text").value.trim();
  if (!text || busy) return;
  $("text").value = "";
  say(text);
};
$("quick").onclick = (event) => {
  const text = event.target.dataset.say;
  if (text) say(text);
};
