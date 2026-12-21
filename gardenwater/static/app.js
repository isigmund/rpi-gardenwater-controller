"use strict";
let testMode = false, pressBusy = false;

async function refresh() {
  try {
    const s = await api("/api/state");
    ["ac_in1", "ac_in2", "ac_in4", "rel2_card2", "rel1_card1"].forEach((k) => setPill(k, s[k]));
    const rem = s.timer_remaining_s, tot = s.timer_total_s;
    $("bar").style.width = rem > 0 ? (100 * rem / tot) + "%" : "0";
    $("timertext").textContent = rem > 0 ? "Restzeit " + fmt(rem) : "Timer inaktiv";
    testMode = s.test_mode;
    $("banner").hidden = !testMode;
    $("testleft").textContent = fmt(s.test_remaining_s);
    $("press").disabled = testMode || pressBusy;
    $("press").textContent = rem > 0 && !(s.ac_in1 || s.ac_in2) ? "Timer abbrechen (AC_IN4)" : "AC_IN4 auslösen";
    setConn(true);
  } catch (e) {
    setConn(false);
  }
}

$("press").addEventListener("click", async () => {
  const b = $("press");
  pressBusy = true;
  b.disabled = true;
  try {
    await api("/api/ac_in4", "POST");
    $("msg").textContent = "AC_IN4 ausgelöst (wirkt nach ca. 1 s; ignoriert, solange AC_IN1/AC_IN2 aktiv ist).";
  } catch (e) {
    $("msg").textContent = "Fehler beim Auslösen.";
  }
  setTimeout(() => { pressBusy = false; b.disabled = testMode; $("msg").textContent = ""; refresh(); }, 2000);
});

refresh();
setInterval(refresh, 1000);
