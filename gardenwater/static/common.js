"use strict";
const $ = (id) => document.getElementById(id);
let token = localStorage.getItem("gw_token") || "";

async function api(path, method = "GET", body = null) {
  const h = token ? { "X-Token": token } : {};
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

function setConn(ok) {
  $("conn").textContent = ok ? "verbunden" : "keine Verbindung";
  $("conn").className = ok ? "conn" : "conn bad";
}

if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js");
