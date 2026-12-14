"use strict";
const $ = (id) => document.getElementById(id);
let testMode = false, pressBusy = false;
let token = localStorage.getItem("gw_token") || "";

function headers() { return token ? { "X-Token": token } : {}; }

async function api(path, method = "GET", body = null) {
  const h = headers();
  if (body) h["Content-Type"] = "application/json";
  const r = await fetch(path, { method, headers: h, cache: "no-store", body: body ? JSON.stringify(body) : undefined });
  if (r.status === 401) {
    token = prompt("Zugriffstoken:") || "";
    localStorage.setItem("gw_token", token);
    throw new Error("unauthorized");
  }
  if (!r.ok) throw new Error(r.status);
  return r.json();
}

function setPill(id, on) {
  const el = $(id);
  el.classList.toggle("on", on);
  el.querySelector(".pill").textContent = on ? "AN" : "AUS";
}

function fmt(s) {
  s = Math.ceil(s);
  return String(Math.floor(s / 60)).padStart(2, "0") + ":" + String(s % 60).padStart(2, "0");
}

async function refresh() {
  try {
    const s = await api("/api/state");
    ["ac1", "ac2", "ac4", "rel1", "rel4"].forEach((k) => setPill(k, s[k]));
    const rem = s.timer_remaining_s, tot = s.timer_total_s;
    $("bar").style.width = rem > 0 ? (100 * rem / tot) + "%" : "0";
    $("timertext").textContent = rem > 0 ? "Restzeit " + fmt(rem) : "Timer inaktiv";
    testMode = s.test_mode;
    document.body.classList.toggle("test", testMode);
    $("banner").hidden = !testMode;
    $("testleft").textContent = fmt(s.test_remaining_s);
    $("relhint").textContent = testMode ? "– zum Schalten antippen" : "";
    $("press").disabled = testMode || pressBusy;
    $("testtoggle").textContent = testMode ? "Testmodus beenden" : "Testmodus starten";
    $("press").textContent = rem > 0 && !(s.ac1 || s.ac2) ? "Timer abbrechen (AC4)" : "AC4 auslösen";
    $("conn").textContent = "verbunden";
    $("conn").className = "conn";
  } catch (e) {
    $("conn").textContent = "keine Verbindung";
    $("conn").className = "conn bad";
  }
}

$("press").addEventListener("click", async () => {
  const b = $("press");
  pressBusy = true;
  b.disabled = true;
  try {
    await api("/api/ac4", "POST");
    $("msg").textContent = "AC4 ausgelöst (wirkt nach ca. 1 s; ignoriert, solange AC1/AC2 aktiv ist).";
  } catch (e) {
    $("msg").textContent = "Fehler beim Auslösen.";
  }
  setTimeout(() => { pressBusy = false; b.disabled = testMode; $("msg").textContent = ""; refresh(); }, 2000);
});

$("testtoggle").addEventListener("click", async () => {
  if (!testMode && !confirm("Testmodus starten? Die Steuerlogik wird umgangen, beide Relais gehen aus.")) return;
  try { await api("/api/test", "POST", { enabled: !testMode }); } catch (e) { $("msg").textContent = "Fehler beim Umschalten."; }
  refresh();
});

document.querySelectorAll("[data-relay]").forEach((el) => el.addEventListener("click", async () => {
  if (!testMode) return;
  try { await api("/api/relay", "POST", { relay: el.dataset.relay, on: !el.classList.contains("on") }); } catch (e) { $("msg").textContent = "Fehler beim Schalten."; }
  refresh();
}));

refresh();
setInterval(refresh, 1000);
if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js");
