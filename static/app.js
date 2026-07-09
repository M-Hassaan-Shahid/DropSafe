/* DropSafe upload page. */

const $ = (id) => document.getElementById(id);
let file = null;

const drop = $("drop");
drop.addEventListener("click", () => $("fileInput").click());
$("fileInput").addEventListener("change", (e) => pick(e.target.files[0]));
["dragover", "dragenter"].forEach((ev) =>
  drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.add("dragover"); })
);
["dragleave", "drop"].forEach((ev) =>
  drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.remove("dragover"); })
);
drop.addEventListener("drop", (e) => pick(e.dataTransfer.files[0]));

function fmtSize(b) {
  if (b > 1 << 30) return (b / (1 << 30)).toFixed(2) + " GB";
  if (b > 1 << 20) return (b / (1 << 20)).toFixed(1) + " MB";
  return Math.max(1, Math.round(b / 1024)) + " KB";
}

function pick(f) {
  if (!f) return;
  file = f;
  $("fileChip").hidden = false;
  $("fileChip").textContent = `${f.name} · ${fmtSize(f.size)}`;
  $("sendBtn").disabled = false;
}

$("sendBtn").addEventListener("click", () => {
  if (!file) return;
  const msg = $("statusMsg");
  msg.hidden = true;
  $("sendBtn").disabled = true;
  $("progress").hidden = false;

  const form = new FormData();
  form.append("file", file);
  form.append("expires_hours", $("expires").value);
  if ($("maxDownloads").value) form.append("max_downloads", $("maxDownloads").value);
  if ($("password").value) form.append("password", $("password").value);

  // XMLHttpRequest for real upload progress.
  const xhr = new XMLHttpRequest();
  xhr.open("POST", "/api/upload");
  xhr.upload.onprogress = (e) => {
    if (e.lengthComputable) {
      $("progressFill").style.width = `${(e.loaded / e.total) * 100}%`;
    }
  };
  xhr.onload = () => {
    $("progress").hidden = true;
    $("sendBtn").disabled = false;
    if (xhr.status !== 200) {
      let detail = "Upload failed.";
      try { detail = JSON.parse(xhr.responseText).detail || detail; } catch {}
      msg.hidden = false;
      msg.className = "status-msg error";
      msg.textContent = detail;
      return;
    }
    showTicket(JSON.parse(xhr.responseText));
  };
  xhr.onerror = () => {
    $("progress").hidden = true;
    $("sendBtn").disabled = false;
    msg.hidden = false;
    msg.className = "status-msg error";
    msg.textContent = "Network error — try again.";
  };
  xhr.send(form);
});

function showTicket(body) {
  $("uploadPanel").hidden = true;
  $("ticket").hidden = false;
  $("shareUrl").value = body.share_url;
  $("statusUrl").value = body.status_url;
  $("qrImg").src = `/api/qr/${body.id}.png`;

  const expires = new Date(body.expires_at * 1000);
  const limit = body.max_downloads ? ` · ${body.max_downloads} download limit` : "";
  const pw = body.password_protected ? " · password protected" : "";
  $("ticketMeta").textContent =
    `${fmtSize(body.size_bytes)} · expires ${expires.toLocaleString()}${limit}${pw}`;
}

document.querySelectorAll(".copy-btn").forEach((btn) =>
  btn.addEventListener("click", async () => {
    const input = $(btn.dataset.copy);
    await navigator.clipboard.writeText(input.value);
    const old = btn.textContent;
    btn.textContent = "COPIED";
    setTimeout(() => (btn.textContent = old), 1200);
  })
);

$("anotherBtn").addEventListener("click", () => location.reload());
