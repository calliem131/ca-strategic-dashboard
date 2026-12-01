/*
 * Shared loader for every page on the site.
 *
 * data/dashboard.js (written by scripts/build_data.py) sets window.DASHBOARD_ENC:
 * the workbook's data, encrypted with the board passphrase. This file asks for
 * the passphrase, decrypts the data in the browser, and hands it to the page.
 * Every page reads the same data file, so replacing that one file updates the site.
 */
(function () {
  "use strict";

  var SESSION_KEY = "ccuDashboardPass";
  var STATUS_CLASS = {
    "Improving": "improving",
    "Stable": "stable",
    "Requires Attention": "attention"
  };

  function b64ToBytes(b64) {
    var bin = atob(b64);
    var out = new Uint8Array(bin.length);
    for (var i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
    return out;
  }

  async function decrypt(passphrase) {
    var enc = window.DASHBOARD_ENC;
    if (!enc || !enc.ct) throw new Error("nodata");
    var baseKey = await crypto.subtle.importKey(
      "raw", new TextEncoder().encode(passphrase), "PBKDF2", false, ["deriveKey"]);
    var key = await crypto.subtle.deriveKey(
      { name: "PBKDF2", salt: b64ToBytes(enc.salt), iterations: enc.iter, hash: "SHA-256" },
      baseKey, { name: "AES-GCM", length: 256 }, false, ["decrypt"]);
    var plain = await crypto.subtle.decrypt(
      { name: "AES-GCM", iv: b64ToBytes(enc.iv) }, key, b64ToBytes(enc.ct));
    return JSON.parse(new TextDecoder().decode(plain));
  }

  function sessionGet() {
    try { return sessionStorage.getItem(SESSION_KEY); } catch (e) { return null; }
  }
  function sessionSet(v) {
    try { sessionStorage.setItem(SESSION_KEY, v); } catch (e) { /* storage blocked: ask each page */ }
  }
  function sessionClear() {
    try { sessionStorage.removeItem(SESSION_KEY); } catch (e) { /* nothing stored */ }
  }

  function esc(str) {
    var d = document.createElement("div");
    d.textContent = (str === undefined || str === null) ? "" : String(str);
    return d.innerHTML;
  }

  function statusKey(status) { return STATUS_CLASS[status] || "stable"; }

  function formatDate(iso) {
    if (!iso) return "";
    var parts = String(iso).slice(0, 10).split("-");
    if (parts.length !== 3) return String(iso);
    var d = new Date(Number(parts[0]), Number(parts[1]) - 1, Number(parts[2]));
    return d.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
  }

  function showContent(data, onReady) {
    document.getElementById("lockArea").hidden = true;
    document.getElementById("content").hidden = false;
    var signout = document.getElementById("signoutBtn");
    if (signout) {
      signout.hidden = false;
      signout.addEventListener("click", function () {
        sessionClear();
        window.location.reload();
      });
    }
    var statusEl = document.getElementById("publishedStatus");
    if (statusEl && data.publishedAt) {
      statusEl.textContent = "Data published " + new Date(data.publishedAt).toLocaleString();
    }
    onReady(data);
  }

  function init(onReady) {
    var lockArea = document.getElementById("lockArea");
    var form = document.getElementById("lockForm");
    var input = document.getElementById("passInput");
    var btn = document.getElementById("unlockBtn");
    var err = document.getElementById("lockError");

    if (!window.DASHBOARD_ENC) {
      lockArea.innerHTML = '<div class="lock"><h2>No data published</h2>' +
        '<p>The dashboard data file is missing. Please contact the dashboard administrator.</p></div>';
      return;
    }

    var saved = sessionGet();
    if (saved) {
      decrypt(saved).then(function (data) { showContent(data, onReady); })
        .catch(function () { sessionClear(); lockArea.hidden = false; input.focus(); });
    } else {
      lockArea.hidden = false;
      input.focus();
    }

    form.addEventListener("submit", function (e) {
      e.preventDefault();
      var pass = input.value;
      if (!pass) return;
      btn.disabled = true;
      err.textContent = "";
      decrypt(pass).then(function (data) {
        sessionSet(pass);
        showContent(data, onReady);
      }).catch(function () {
        err.textContent = "That passphrase didn't work. Check it and try again.";
        input.select();
      }).then(function () { btn.disabled = false; });
    });
  }

  window.Dashboard = {
    init: init,
    esc: esc,
    statusKey: statusKey,
    formatDate: formatDate
  };
})();
