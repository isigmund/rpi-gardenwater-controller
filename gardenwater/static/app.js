"use strict";
const $ = (id) => document.getElementById(id);
let token = localStorage.getItem("gw_token") || "";

function headers() { return token ? { "X-Token": token } : {}; }

async function api(path, method = "GET") {
  const r = await fetch(path, { method, headers: headers(), cache: "no-store" });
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
  b.disabled = true;
  try {
    await api("/api/ac4", "POST");
    $("msg").textContent = "AC4 ausgelöst (wirkt nach ca. 1 s; ignoriert, solange AC1/AC2 aktiv ist).";
  } catch (e) {
    $("msg").textContent = "Fehler beim Auslösen.";
  }
  setTimeout(() => { b.disabled = false; $("msg").textContent = ""; refresh(); }, 2000);
});

refresh();
setInterval(refresh, 1000);
if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js");
