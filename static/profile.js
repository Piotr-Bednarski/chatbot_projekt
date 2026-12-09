"use strict";
// Wiedza o użytkowniku trzymana tylko w tej przeglądarce.
const PROFILE_KEY = "asystent-profil";
const FAVORITE_FIELDS = ["name", "cuisine", "address", "phone", "hours", "map_url"];

// Przepuszcza tylko poprawne wpisy, żeby zepsute dane nie wywróciły aplikacji.
function cleanProfile(data) {
  const clean = { favorites: [] };
  if (!data || typeof data !== "object") return clean;
  if (typeof data.name === "string") clean.name = data.name.slice(0, 40);
  const at = data.place;
  if (at && Math.abs(at.lat) <= 90 && Math.abs(at.lon) <= 180 && typeof at.lat === "number"
      && typeof at.lon === "number" && typeof at.label === "string") {
    clean.place = { lat: at.lat, lon: at.lon, label: at.label };
  }
  if (Array.isArray(data.favorites)) {
    clean.favorites = data.favorites.filter((f) => f
      && FAVORITE_FIELDS.every((key) => typeof f[key] === "string")
      && f.map_url.startsWith("https://www.openstreetmap.org/"));
  }
  return clean;
}

function loadProfile() {
  try {
    return cleanProfile(JSON.parse(localStorage.getItem(PROFILE_KEY)));
  } catch {
    return cleanProfile(null);
  }
}

// false, gdy przeglądarka blokuje zapis.
function saveProfile(data) {
  try {
    localStorage.setItem(PROFILE_KEY, JSON.stringify(data));
    return true;
  } catch {
    return false;
  }
}

function clearProfile() {
  try {
    localStorage.removeItem(PROFILE_KEY);
    return true;
  } catch {
    return false;
  }
}
