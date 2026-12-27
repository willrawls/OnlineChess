const $ = id => document.getElementById(id);
const files = "abcdefgh";
const names = {p:"pawn", r:"rook", b:"bishop", n:"knight", k:"king", q:"queen"};
const color = p => p === p.toUpperCase() ? "white" : "black";
const title = s => s[0].toUpperCase() + s.slice(1);
const image = p => "/" + color(p)[0] + p.toUpperCase() + ".svg";
const initial = ["RNBQKBNR","PPPPPPPP","","","","","pppppppp","rnbqkbnr"];
let state, selected, sending = false, syncing = false, disconnected = false;
const randomKey = () => Array.from(crypto.getRandomValues(new Uint8Array(32)),
  n=>n.toString(16).padStart(2,"0")).join("");
let key = localStorage.getItem("player");
if (!key) {
  key = randomKey();
  localStorage.setItem("player", key);
}

const options = () => state.legal.length ? state.legal : state.choices;
const submitMove = move => request(state.turn === state.side ? "move" : "premove", move);
const validID = /^[a-zA-Z0-9]{3,20}$/;
const ownerKey = id => "owner:"+id.toUpperCase();
for (const item of Object.keys(localStorage)) {
  if (!item.startsWith("saved:")) continue;
  const id = localStorage.getItem(item);
  if (!id || !validID.test(id) || !localStorage.getItem(ownerKey(id))) continue;
  const open = document.createElement("button");
  open.textContent = "Open "+id;
  open.onclick = ()=>request("join","",id);
  $("saved").append(open);
}

function board() {
  const squares = [];
  for (let index=0; index<64; index++) {
    const n = state?.side === "black" ? 63-index : index;
    const x = n%8, y = 7-Math.floor(n/8);
    const sq = files[x]+(y+1);
    const p = state ? (state.queue.length ? state.projected : state.pieces)[sq] : initial[y][x];
    const b = document.createElement("button");
    b.className = "square" + ((x+y)%2 ? "" : " dark");
    b.id = sq;
    b.setAttribute("aria-label",sq + (p ? " "+color(p)+" "+names[p.toLowerCase()] : ""));
    b.disabled = !state || !options().length;
    if (index%8 === 0) b.innerHTML = "<i>"+(y+1)+"</i>";
    if (index>=56) b.innerHTML += "<em>"+files[x]+"</em>";
    if (p) b.innerHTML += '<img draggable="false" alt="" src="'+image(p)+'">';
    if (state?.last[0]?.includes(sq)) b.classList.add("last");
    if (state?.queue.some(m=>m.includes(sq))) b.classList.add("queued");
    if (state?.check === sq) b.classList.add("check");
    if (selected === sq) b.classList.add("selected");
    if (selected && options().some(m=>m.startsWith(selected+sq))) {
      b.classList.add("target");
      if (p) b.classList.add("capture");
    }
    b.onclick = () => pick(sq);
    squares.push(b);
  }
  $("board").replaceChildren(...squares);
}

function pick(sq) {
  if (sending) return;
  const moves = options().filter(m=>m.startsWith(selected+sq));
  if (moves.length === 1) return submitMove(moves[0]);
  if (moves.length > 1) {
    $("choices").replaceChildren(...moves.map(move=>{
      const button = document.createElement("button");
      const p = move[4];
      button.innerHTML = '<img alt="'+names[p]+'" src="'+image(state.side==="white"?p.toUpperCase():p)+'">';
      button.onclick = () => { $("promotion").close(); submitMove(move); };
      return button;
    }));
    return $("promotion").showModal();
  }
  selected = selected !== sq && options().some(m=>m.startsWith(sq)) ? sq : null;
  board();
  $(sq).focus({preventScroll:true});
}

function playerName(s, color) {
  return s.players?.[color] || (s.side === color ? "You" : "Opponent");
}

function renderPlayers(s) {
  $("players").replaceChildren(...["white","black"].map(color=>{
    const row = document.createElement("div");
    row.append(title(color)+": ");
    const name = playerName(s, color);
    if (s.side === color) {
      const edit = document.createElement("button");
      edit.id = "editName";
      edit.textContent = name+" ✎";
      edit.title = "Edit your display name";
      edit.onclick = ()=>{
        const value = prompt("Your name for this session (visible to your opponent, 32 characters max)",s.players?.[color] || "");
        if (value === null) return;
        if ([...value].length > 32) {
          $("error").textContent = "Use at most 32 characters for your name.";
          return;
        }
        request("rename", "", s.id, undefined, undefined, value);
      };
      row.append(edit);
    } else row.append(name);
    return row;
  }));
}

function render(s) {
  chessAudio.update(state, s);
  if (state?.id !== s.id) {
    $("code").value = s.id;
  }
  state = s;
  selected = null;
  $("promotion").close();
  $("lobby").hidden = $("recovery").hidden = true;
  $("roomHeading").hidden = false;
  $("room").hidden = false;
  history.replaceState(null,"","/#"+s.id);
  updateAction();
  localStorage.setItem("joined:"+s.id.toUpperCase(),"1");
  $("backup").hidden = !s.owner;
  $("pending").hidden = !s.queue.length;
  $("queue").textContent = "Preview " + s.queue.join(" → ");
  const other = s.side==="white"?"black":"white";
  const mine = s.turn === s.side;
  $("top").textContent = s.waiting ? "Open seat" : s.players?.[other] || s.bot?.name || title(other);
  $("bottom").textContent = s.waiting ? "You" : title(s.side)+" · "+playerName(s,s.side);
  $("topPiece").hidden = $("bottomPiece").hidden = s.waiting;
  $("topPiece").src = "/"+other[0]+"K.svg";
  $("bottomPiece").src = "/"+s.side[0]+"K.svg";
  $("topStatus").textContent = !mine && !s.result ? "●  To move" : "";
  $("bottomStatus").textContent = mine && !s.waiting && !s.result ? "●  To move" : "";
  $("role").textContent = s.waiting ? "COLORS PENDING" : "YOU PLAY "+s.side.toUpperCase();
  if (s.bot) $("role").textContent += " · BOT ≈ "+s.bot.elo+" ELO";
  $("status").textContent = s.result || (s.waiting ? "Waiting for a friend" :
    (mine ? "Your move" : s.bot ? s.bot.name+" is thinking" : title(other)+" to move") + (s.check ? " · Check" : ""));
  $("notice").textContent = s.waiting ? "Share the link or ID. White is chosen at random when your friend joins." :
    s.result ? "" : s.cancelled ? "Premove cancelled. " + (mine ? "Your move." : "Waiting for your opponent.") : s.offer === other ? "Draw offered. Accept or move to decline." :
    s.offer ? "Draw offered." : mine ? "Select a piece to see legal moves." : s.queue.length === 2 ? "Both premoves queued." : "Queue up to two premoves while you wait.";
  $("actions").hidden = s.waiting;
  $("history").textContent = s.history.map((m,i)=> i%2 ? m+"\n" : String(i/2+1).padStart(3)+".  "+m.padEnd(10)).join("") || "No moves yet";
  renderPlayers(s);
  $("copyMoves").disabled = !s.history.length;
  $("copyMoves").textContent = "Copy moves";
  $("history").scrollTop = $("history").scrollHeight;
  $("draw").hidden = !!s.bot || !!s.result || s.offer === s.side || (!mine && !s.offer);
  $("draw").textContent = s.offer === other ? "Accept draw" : "Offer draw";
  $("resign").hidden = !!s.result;
  $("claim").hidden = !s.claim;
  $("again").hidden = !s.result;
  $("expires").textContent = "Expires "+new Date(s.expires*1000).toLocaleString();
  board();
}

async function request(action, move="", id=state?.id, restoredKey, elo, display) {
  const poll = action==="sync";
  const open = action==="open";
  const name = action==="named" ? id : "";
  if (name) action = "create";
  if (open) action = "join";
  if (name && !validID.test(name)) {
    $("error").textContent = "Use 3–20 letters or digits for your name.";
    return;
  }
  const target = action==="create" ? name : id;
  const pending = "pending:"+name.toUpperCase();
  const credential = restoredKey || (target && localStorage.getItem(ownerKey(target))) ||
    (name ? localStorage.getItem(pending) || randomKey() : key);
  // Reuse the same credential if the first creation response is lost.
  if (name) localStorage.setItem(pending, credential);
  if (sending || (poll && syncing)) return;
  if (poll) syncing = true;
  else { sending = true; $("error").textContent = ""; }
  try {
    const response = await fetch("/game", {
      method:"POST", headers:{"Content-Type":"application/json","X-Player":credential},
      body:JSON.stringify({action,id,elo,display,name:name||undefined,move,revision:state?.revision??0,version:state?.version ?? -1}),
      signal:AbortSignal.timeout(10000)
    });
    const data = await response.json();
    if (poll && state?.id !== id) return;
    if (open && response.status === 404) {
      sending = false;
      return await request("named","",id);
    }
    if (!response.ok) {
      if (response.status === 503) disconnected = true;
      if (name && response.status === 409) localStorage.removeItem(pending);
      if (poll && [403,404].includes(response.status)) {
        state = null;
        location.replace("/?expired");
      }
      $("error").textContent = typeof data.detail==="string" ? data.detail : "Check your session ID.";
      return;
    }
    if (restoredKey && !data.owner) {
      $("error").textContent = "This key does not own that name.";
      return;
    }
    if (data.owner) {
      localStorage.setItem(ownerKey(data.id), credential);
      localStorage.setItem("saved:"+data.id.toUpperCase(), data.id);
      localStorage.removeItem("pending:"+data.id.toUpperCase());
    }
    if (disconnected) $("error").textContent = "";
    disconnected = false;
    if (state && !data.unchanged && data.id !== state.id) history.pushState(null, "", "/");
    if (!data.unchanged && (!state || data.id !== state.id || data.version > state.version ||
        (data.version === state.version && data.revision >= state.revision))) render(data);
    return data;
  } catch {
    disconnected = true;
    $("error").textContent = state ? "Connection lost. Reconnecting…" : "Could not connect. Try again.";
  } finally {
    if (poll) syncing = false;
    else sending = false;
  }
}

function rating(input) {
  const value = input.value.trim();
  return /^[1-9][0-9]{2,3}$/.test(value) && +value >= 300 && +value <= 3000 ? +value : undefined;
}

function updateAction() {
  $("link").textContent = rating($("code")) && location.hash.slice(1) !== $("code").value.trim() ? "Begin" : "New/Join Game";
}
$("code").oninput = updateAction;
$("sessionForm").onsubmit = e=>{
  e.preventDefault();
  if (sending) return;
  const value = $("code").value.trim();
  const elo = rating($("code"));
  if (elo && location.hash.slice(1) !== value) return request("create","",undefined,undefined,elo);
  if (!value) return invitePlayer(request("create"));
  const shared = value.includes("#");
  const id = shared ? value.slice(value.lastIndexOf("#")+1) : value;
  if (!validID.test(id)) {
    $("error").textContent = "Enter a 3–20 character ID using letters and digits, a game link, or an Elo rating.";
    return;
  }
  if (state?.id.toUpperCase() === id.toUpperCase()) {
    $("code").value = state.id;
    updateAction();
    $("error").textContent = "";
    if (!state.bot) invitePlayer(Promise.resolve(state));
    else $("error").textContent = "Already playing this game. Enter a rating to start another.";
    return;
  }
  if (shared || location.hash.slice(1).toUpperCase() === id.toUpperCase()) return request("join","",id);
  invitePlayer(request("open","",id).then(game=>game?.waiting ? game : null));
};
$("again").onclick = ()=>request("rematch");
$("cancel").onclick = ()=>request("cancel");
$("backup").onclick = ()=>{
  const data = {id:state.id, key:localStorage.getItem(ownerKey(state.id))};
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([JSON.stringify(data)],{type:"application/json"}));
  a.download = state.id+"-private.json";
  a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),1000);
};
$("restore").onclick = ()=>$("file").click();
$("file").onchange = async e=>{
  const file = e.target.files[0];
  if (!file) return;
  e.target.value = "";
  try {
    if (file.size>1024) throw Error();
    const {id,key} = JSON.parse(await file.text());
    if (typeof id!=="string" || !validID.test(id) || typeof key!=="string" || !/^[a-f0-9]{64}$/.test(key)) throw Error();
    request("restore","",id,key);
  } catch {
    $("error").textContent = "Choose a valid private name key file.";
  }
};
$("help").onclick = ()=>$("guide").showModal();
$("resign").onclick = ()=>{ if(confirm("Resign this game?")) request("resign"); };
$("draw").onclick = ()=>request(state.offer ? "accept" : "offer");
$("claim").onclick = ()=>request("claim");
function asciiMoves(text) {
  // Some pasted names contain URL escapes, nonbreaking spaces or encoded line breaks.
  return text.replace(/(?:%[a-f\d]{2})+/gi, encoded=>{
    try { return decodeURIComponent(encoded); }
    catch { return encoded.replace(/%([a-f\d]{2})/gi, (_,hex)=>String.fromCharCode(parseInt(hex,16))); }
  }).replace(/&(?:nbsp|#160|#xA0);/gi," ")
    .replace(/&(?:#10|#x0?A);|<br\s*\/?>/gi,"\n")
    .replace(/&amp;/gi,"&").replace(/&quot;/gi,'"').replace(/&#39;|&apos;/gi,"'")
    .replace(/&lt;/gi,"<").replace(/&gt;/gi,">")
    .replace(/\r\n?|\u00a0/g,"\n")
    .replace(/[’‘]/g,"'").replace(/[“”]/g,'"').replace(/[–—]/g,"-")
    .normalize("NFKD").replace(/\p{M}/gu,"").replace(/[^\x20-\x7e\n]/gu,"?");
}
let copyMovesTimer;
$("copyMoves").onclick = async ()=>{
  const button = $("copyMoves");
  const names = ["white","black"].map(color=>title(color)+": "+playerName(state,color));
  const text = asciiMoves(names.join("\n")+"\n\n"+state.history.map((move, i) =>
    i % 2 ? " "+move : (i ? "\n" : "")+(i/2+1)+". "+move
  ).join(""));
  clearTimeout(copyMovesTimer);
  try {
    await navigator.clipboard.writeText(text);
    button.textContent = "Copied!";
  } catch {
    $("moveText").value = text;
    $("manualMoves").showModal();
    $("moveText").select();
  }
  copyMovesTimer = setTimeout(()=>button.textContent = "Copy moves", 2500);
};
board();
if (location.search==="?expired") $("error").textContent="Session expired or unavailable.";
const code = location.hash.slice(1).toUpperCase();
if (validID.test(code)) {
  $("code").value = code;
  if (localStorage.getItem("joined:"+code) || localStorage.getItem(ownerKey(code))) request("join","",code);
  else $("link").focus();
}
window.onhashchange = ()=>location.reload();
setInterval(()=>{ if (state) request("sync"); },1500);
