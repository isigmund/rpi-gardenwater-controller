"use strict";
let testMode = false;

async function refresh() {
  try {
    const s = await api("/api/state");
    testMode = s.test_mode;
    ["ac_in1", "ac_in2", "ac_in3", "ac_in4", "dc_in1", "dc_in2", "dc_in3", "dc_in4"].forEach((k) => {
      setPill("raw_" + k, s["raw_" + k]);
      setPill(k, s[k]);
    });
    ["rel1_card1", "rel2_card1", "rel1_card2", "rel2_card2"].forEach((k) => setPill(k, s[k]));
    document.body.classList.toggle("test", testMode);
    $("banner").hidden = !testMode;
    $("testleft").textContent = fmt(s.test_remaining_s);
    $("relhint").textContent = testMode ? "– zum Schalten antippen" : "– nur im Testmodus schaltbar";
    $("testtoggle").textContent = testMode ? "Testmodus beenden" : "Testmodus starten";
    $("testtoggle").classList.toggle("secondary", testMode);
    setConn(true);
  } catch (e) {
    setConn(false);
  }
}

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
setInterval(refresh, 500);
