"use strict";
const $ = (id) => document.getElementById(id);
const HELLO = "Tu Asystent Kulinarny, program oparty na AI. Napisz, na co masz ochotę, a pojawią się trzy lokale w okolicy. Dla Lublina są też przykładowe oceny, ceny i promocje. Rezerwacji, zamówień i reklamacji tu nie załatwisz, a menu jeszcze nie ma.";
const VIEWS = ["consent", "who", "locate", "chat", "profile"];
const history = [];
let profile = loadProfile();
// Do serwera idą tylko współrzędne, bez etykiety i imienia.
let place = profile.place ? { lat: profile.place.lat, lon: profile.place.lon } : null;
let back = "chat";
let busy = false;
let shown = []; // lokale z ostatnich kart, żeby model znał je przy dopytaniach

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text) node.textContent = text;
  return node;
}

function add(node) {
  $("log").append(node);
  node.scrollIntoView({ block: "nearest" });
  return node;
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

function persist() {
  $("storage-warning").hidden = saveProfile(profile);
}

// Napis na tablicy kierunkowej; przewija się tylko, gdy miejsce faktycznie się zmienia.
function renderPlace() {
  const board = $("place");
  const label = profile.place?.label ?? "";
  const changed = board.dataset.label !== undefined && board.dataset.label !== label;
  board.dataset.label = label;
  const dest = el("span", changed ? "dest flip" : "dest", label || "Ustaw lokalizację");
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
  $("profile-place").textContent = profile.place ? profile.place.label : "Nie ustawiono.";
  $("place-remove").hidden = !profile.place;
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
    add(node);
    return Promise.resolve();
  }
  const shown = el("span");
  shown.setAttribute("aria-hidden", "true");
  node.append(el("span", "sr", text), shown);
  add(node);
  const chars = Array.from(text);
  const ms = Math.min(20, 3000 / chars.length);
  return new Promise((done) => {
    const start = performance.now();
    let skip = false;
    node.onclick = () => { skip = true; };
    const step = (now) => {
      const count = skip ? chars.length : Math.min(chars.length, Math.ceil((now - start) / ms));
      const log = $("log");
      const atEnd = log.scrollHeight - log.scrollTop - log.clientHeight < 40;
      shown.textContent = chars.slice(0, Math.max(0, count)).join("");
      if (atEnd) log.scrollTop = log.scrollHeight;
      if (count < chars.length) requestAnimationFrame(step);
      else done();
    };
    requestAnimationFrame(step);
  });
}

async function say(text) {
  if (busy) return;
  busy = true;
  $("send").disabled = true;
  for (const b of $("quick").children) b.disabled = true;
  add(el("div", "msg me", text));
  history.push({ role: "user", content: text });
  const typing = add(el("div", "msg bot typing", "Chatbot pisze…"));
  const at = place;
  try {
    const data = await api("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ messages: history.slice(-6), location: at, shown }),
    });
    // Wyniki dla miejsca zmienionego w trakcie czekania są już nieaktualne.
    if (data.restaurants.length && at === place) shown = data.restaurants;
    history.push({ role: "assistant", content: data.reply.slice(0, 2000) });
    typing.remove();
    await type(data.reply);
    if (data.backup_model) {
      add(el("div", "msg model-note", `Tę odpowiedź napisał model zapasowy (${data.backup_model}), bo główny model był chwilowo niedostępny.`));
    }
    if (data.restaurants.length) {
      const list = el("ol", "route");
      list.append(...data.restaurants.map(stop));
      add(list);
    }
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

function openLocate(from) {
  back = from;
  $("locate-status").textContent = "";
  show("locate");
}

function setPlace(lat, lon, label) {
  const round = (n) => Math.round(n * 1e4) / 1e4; // ok. 10 m
  place = { lat: round(lat), lon: round(lon) };
  shown = []; // odległości liczone od poprzedniego miejsca
  profile.place = { ...place, label };
  persist();
  renderPlace();
  $("locate-status").textContent = "";
  show(back);
}

function enter() {
  add(el("div", "msg bot", `Cześć${profile.name ? `, ${profile.name}` : ""}! ${HELLO}`));
  if (place) show("chat");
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
$("place-change").onclick = () => openLocate("profile");
$("place-remove").onclick = () => {
  delete profile.place;
  place = null;
  shown = [];
  persist();
  renderPlace();
  renderProfile();
};
$("forget").onclick = () => {
  if (!confirm("Usunąć imię, lokalizację i ulubione lokale?")) return;
  if (clearProfile()) location.reload();
  else $("storage-warning").hidden = false;
};
$("place").onclick = () => openLocate($("locate").hidden ? ($("profile").hidden ? "chat" : "profile") : back);
$("skip").onclick = () => show(back);
window.onstorage = (event) => {
  if (event.key !== PROFILE_KEY && event.key !== null) return;
  profile = loadProfile();
  const next = profile.place ? { lat: profile.place.lat, lon: profile.place.lon } : null;
  // Zmiana ulubionych w drugiej karcie nie rusza miejsca ani pokazanych lokali.
  if (next?.lat !== place?.lat || next?.lon !== place?.lon) {
    place = next;
    shown = [];
  }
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
