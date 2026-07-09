/* DropSafe download page (d.html?f=<id>). */

const $ = (id) => document.getElementById(id);
const fileId = new URLSearchParams(location.search).get("f");

function fmtSize(b) {
  if (b > 1 << 30) return (b / (1 << 30)).toFixed(2) + " GB";
  if (b > 1 << 20) return (b / (1 << 20)).toFixed(1) + " MB";
  return Math.max(1, Math.round(b / 1024)) + " KB";
}

async function init() {
  if (!fileId) {
    $("msg").textContent = "This link is incomplete.";
    return;
  }
  const resp = await fetch(`/api/info/${fileId}`);
  if (!resp.ok) {
    const body = await resp.json().catch(() => ({}));
    $("msg").textContent = body.detail || "This link has expired.";
    return;
  }
  const info = await resp.json();
  $("msg").hidden = true;
  $("fileInfo").hidden = false;
  $("fileName").textContent = info.name;

  const expires = new Date(info.expires_at * 1000).toLocaleString();
  const left = info.downloads_left != null ? ` · ${info.downloads_left} download(s) left` : "";
  $("fileMeta").textContent = `${fmtSize(info.size_bytes)} · available until ${expires}${left}`;
  $("pwRow").hidden = !info.password_protected;
}

$("dlBtn").addEventListener("click", async () => {
  $("err").hidden = true;
  $("dlBtn").disabled = true;
  try {
    const form = new FormData();
    const pw = $("pw") && !$("pwRow").hidden ? $("pw").value : "";
    if (pw) form.append("password", pw);
    const resp = await fetch(`/api/download/${fileId}`, { method: "POST", body: form });
    if (!resp.ok) {
      const body = await resp.json().catch(() => ({}));
      throw new Error(body.detail || "Download failed.");
    }
    const blob = await resp.blob();
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = $("fileName").textContent || "file";
    a.click();
    URL.revokeObjectURL(a.href);
  } catch (err) {
    $("err").hidden = false;
    $("err").textContent = err.message;
  } finally {
    $("dlBtn").disabled = false;
  }
});

init();
