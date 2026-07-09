/* DropSafe sender status page (s.html?f=<id>&t=<token>). */

const $ = (id) => document.getElementById(id);
const params = new URLSearchParams(location.search);
const fileId = params.get("f");
const token = params.get("t");

function timeLeft(ts) {
  const s = ts - Date.now() / 1000;
  if (s <= 0) return "expired";
  if (s > 86400) return Math.round(s / 86400) + "d";
  if (s > 3600) return Math.round(s / 3600) + "h";
  return Math.max(1, Math.round(s / 60)) + "m";
}

async function init() {
  if (!fileId || !token) {
    $("msg").textContent = "This status link is incomplete.";
    return;
  }
  const resp = await fetch(`/api/status/${fileId}?token=${encodeURIComponent(token)}`);
  if (!resp.ok) {
    $("msg").textContent = "Status not found — the link may be wrong.";
    return;
  }
  const s = await resp.json();
  $("msg").hidden = true;
  $("content").hidden = false;
  $("fileName").textContent = s.name;
  $("dlCount").textContent = s.download_count;
  $("dlLeft").textContent =
    s.max_downloads == null ? "∞" : Math.max(0, s.max_downloads - s.download_count);
  $("expiresIn").textContent = s.available ? timeLeft(s.expires_at) : "gone";

  const log = $("log");
  log.innerHTML = "";
  if (!s.downloads.length) {
    const li = document.createElement("li");
    li.textContent = "No downloads yet — refresh to check again.";
    log.appendChild(li);
  }
  s.downloads.forEach((ts, i) => {
    const li = document.createElement("li");
    li.textContent = `#${i + 1} — ${new Date(ts * 1000).toLocaleString()}`;
    log.appendChild(li);
  });
}

$("deleteBtn").addEventListener("click", async () => {
  if (!confirm("Delete this file now? The share link stops working immediately.")) return;
  await fetch(`/api/file/${fileId}?token=${encodeURIComponent(token)}`, { method: "DELETE" });
  location.reload();
});

init();
