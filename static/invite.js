// Start the clipboard operation on the click, before the server returns an ID.
async function copyInvitation(link) {
  try {
    if (navigator.clipboard?.write && window.ClipboardItem) {
      const content = link.then(url => {
        if (!url) throw new Error("No session");
        return new Blob([url], {type:"text/plain"});
      });
      // Some browsers reject the write before requesting the content.
      content.catch(()=>{});
      await navigator.clipboard.write([new ClipboardItem({"text/plain": content})]);
      return true;
    }
  } catch { /* Try the text-only API below. */ }
  const url = await link;
  if (!url) return false;
  try {
    await navigator.clipboard.writeText(url);
    return true;
  } catch { return false; }
}

async function invitePlayer(session) {
  const link = session.then(game => game && new URL("/#"+game.id, location.origin).href);
  const copied = copyInvitation(link);
  const url = await link;
  if (!url) return;
  const card = document.getElementById("invite");
  const el = id => card.querySelector("#"+id);
  const message = "Play chess with me!";
  const body = encodeURIComponent(message+" "+url);
  const ios = /iPhone|iPad|iPod/.test(navigator.userAgent) ||
    (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
  el("address").href = el("address").textContent = url;
  el("sms").href = (ios ? "sms:&body=" : "sms:?body=")+body;
  el("email").href = "mailto:?subject=OnlineChess%20invitation&body="+body;
  el("whatsapp").href = "https://wa.me/?text="+body;
  el("telegram").href = "https://t.me/share/url?url="+encodeURIComponent(url)+"&text="+encodeURIComponent(message);
  const payload = {title:"OnlineChess", text:message, url};
  const native = !!navigator.share && (!navigator.canShare || navigator.canShare(payload));
  el("more").hidden = !native;
  const shareToDiscord = native && (ios || /Android|Mobile/.test(navigator.userAgent));
  el("shareHint").textContent = shareToDiscord
    ? "For Discord, choose it in the share menu. If missing, paste the link in your chat."
    : "Discord opens your direct messages. Paste the link into a chat.";
  async function share() {
    try { await navigator.share(payload); }
    catch (error) {
      if (error.name !== "AbortError") el("shareHint").textContent = "Sharing unavailable. Copy the link and paste it in your chat.";
    }
  }
  el("more").onclick = share;
  el("discord").onclick = event => {
    if (shareToDiscord) {
      event.preventDefault();
      share();
    } else {
      report(copyInvitation(Promise.resolve(url)));
    }
  };
  async function report(result) {
    const ok = await result;
    if (el("address").href !== url) return;
    el("copyStatus").textContent = ok ? "Link copied to clipboard." : "Select the link above and copy it manually.";
    if (!ok && card.open) window.getSelection().selectAllChildren(el("address"));
  }
  el("copyInvite").onclick = ()=>report(copyInvitation(Promise.resolve(url)));
  el("copyStatus").textContent = "Copying link…";
  card.showModal();
  report(copied);
}
