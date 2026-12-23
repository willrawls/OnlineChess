const $ = id => document.getElementById(id);
const files = "abcdefgh";
const names = {p:"pawn", r:"rook", b:"bishop", n:"knight", k:"king", q:"queen"};
const color = p => p === p.toUpperCase() ? "white" : "black";
const title = s => s[0].toUpperCase() + s.slice(1);
const image = p => "/" + color(p)[0] + p.toUpperCase() + ".svg";
const initial = ["RNBQKBNR","PPPPPPPP","","","","","pppppppp","rnbqkbnr"];
let state, selected, sending = false, syncing = false, disconnected = false;
let key = localStorage.getItem("player");
if (!key) {
  key = Array.from(crypto.getRandomValues(new Uint8Array(32)), n => n.toString(16).padStart(2,"0")).join("");
  localStorage.setItem("player", key);
}

function board() {
  const squares = [];
  for (let index=0; index<64; index++) {
    const n = state?.side === "black" ? 63-index : index;
    const x = n%8, y = 7-Math.floor(n/8);
    const sq = files[x]+(y+1);
    const p = state ? state.pieces[sq] : initial[y][x];
    const b = document.createElement("button");
    b.className = "square" + ((x+y)%2 ? "" : " dark");
    b.id = sq;
    b.setAttribute("aria-label",sq + (p ? " "+color(p)+" "+names[p.toLowerCase()] : ""));
    b.disabled = !state?.legal.length;
    if (index%8 === 0) b.innerHTML = "<i>"+(y+1)+"</i>";
    if (index>=56) b.innerHTML += "<em>"+files[x]+"</em>";
    if (p) b.innerHTML += '<img draggable="false" alt="" src="'+image(p)+'">';
    if (state?.last[0]?.includes(sq)) b.classList.add("last");
    if (state?.check === sq) b.classList.add("check");
    if (selected === sq) b.classList.add("selected");
    if (selected && state.legal.some(m=>m.startsWith(selected+sq))) {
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
  const moves = state.legal.filter(m=>m.startsWith(selected+sq));
  if (moves.length === 1) return request("move",moves[0]);
  if (moves.length > 1) {
    $("choices").replaceChildren(...moves.map(move=>{
      const button = document.createElement("button");
      const p = move[4];
      button.innerHTML = '<img alt="'+names[p]+'" src="'+image(state.side==="white"?p.toUpperCase():p)+'">';
      button.onclick = () => { $("promotion").close(); request("move",move); };
      return button;
    }));
    return $("promotion").showModal();
  }
  selected = selected !== sq && state.legal.some(m=>m.startsWith(sq)) ? sq : null;
  board();
  $(sq).focus({preventScroll:true});
}

function render(s) {
  state = s;
  selected = null;
  $("promotion").close();
  $("lobby").hidden = true;
  $("room").hidden = false;
  history.replaceState(null,"","/#"+s.id);
  localStorage.setItem("joined:"+s.id,"1");
  const other = s.side==="white"?"black":"white";
  const mine = s.turn === s.side;
  $("top").textContent = s.waiting ? "Open seat" : title(other);
  $("bottom").textContent = s.waiting ? "You" : title(s.side)+" · You";
  $("topPiece").hidden = $("bottomPiece").hidden = s.waiting;
  $("topPiece").src = "/"+other[0]+"K.svg";
  $("bottomPiece").src = "/"+s.side[0]+"K.svg";
  $("topStatus").textContent = !mine && !s.result ? "●  To move" : "";
  $("bottomStatus").textContent = mine && !s.waiting && !s.result ? "●  To move" : "";
  $("role").textContent = s.waiting ? "COLORS PENDING" : "YOU PLAY "+s.side.toUpperCase();
  $("status").textContent = s.result || (s.waiting ? "Waiting for a friend" :
    (mine ? "Your move" : title(other)+" to move") + (s.check ? " · Check" : ""));
  $("copy").textContent = s.id;
  $("copy").title = "Copy session ID";
  $("notice").textContent = s.waiting ? "Share the link or ID. White is chosen at random when your friend joins." :
    s.result ? "" : s.offer === other ? "Draw offered. Accept or move to decline." :
    s.offer ? "Draw offered." : mine ? "Select a piece to see legal moves." : "Waiting for your opponent.";
  $("actions").hidden = s.waiting;
  $("history").textContent = s.history.map((m,i)=> i%2 ? m+"\n" : String(i/2+1).padStart(3)+".  "+m.padEnd(10)).join("") || "No moves yet";
  $("history").scrollTop = $("history").scrollHeight;
  $("draw").hidden = !!s.result || s.offer === s.side || (!mine && !s.offer);
  $("draw").textContent = s.offer === other ? "Accept draw" : "Offer draw";
  $("resign").hidden = !!s.result;
  $("claim").hidden = !s.claim;
  $("new").title = s.result ? "Start a rematch with random colors" : "Start a new session";
  $("again").hidden = !s.result;
  $("expires").textContent = "Expires "+new Date(s.expires*1000).toLocaleString();
  board();
}

async function request(action, move="", id=state?.id) {
  const poll = action==="sync";
  if (sending || (poll && syncing)) return;
  if (poll) syncing = true;
  else { sending = true; $("error").textContent = ""; }
  try {
    const response = await fetch("/game", {
      method:"POST", headers:{"Content-Type":"application/json","X-Player":key},
      body:JSON.stringify({action,id,move,version:state?.version ?? -1}),
      signal:AbortSignal.timeout(10000)
    });
    const data = await response.json();
    if (poll && state?.id !== id) return;
    if (!response.ok) {
      if (poll && [403,404].includes(response.status)) {
        state = null;
        location.replace("/?expired");
      }
      $("error").textContent = typeof data.detail==="string" ? data.detail : "Check your session ID.";
      return;
    }
    if (disconnected) $("error").textContent = "";
    disconnected = false;
    if (action === "create" && state) history.pushState(null, "", "/");
    if (!data.unchanged && (!poll || data.version > state.version)) render(data);
  } catch {
    disconnected = true;
    $("error").textContent = state ? "Connection lost. Reconnecting…" : "Could not connect. Try again.";
  } finally {
    if (poll) syncing = false;
    else sending = false;
  }
}

$("new").onclick = $("create").onclick = $("again").onclick = ()=>{
  if (state?.result) return request("rematch");
  request("create");
};
$("help").onclick = ()=>$("guide").showModal();
$("resign").onclick = ()=>{ if(confirm("Resign this game?")) request("resign"); };
$("draw").onclick = ()=>request(state.offer ? "accept" : "offer");
$("claim").onclick = ()=>request("claim");
document.querySelector("form").onsubmit = e=>{
  e.preventDefault();
  request("join","",$("code").value.toUpperCase().replace(/[\s-]/g,""));
};
for (const id of ["copy","link"]) {
  $(id).onclick = async ()=>{
    const value = id==="link" ? location.href : state.id;
    try {
      await navigator.clipboard.writeText(value);
      $(id).textContent = "Copied!";
      setTimeout(()=>$(id).textContent = id==="link" ? "Copy link" : state.id,1400);
    } catch { prompt("Copy this",value); }
  };
}
board();
if (location.search==="?expired") $("error").textContent="Session expired or unavailable.";
const code = location.hash.slice(1).toUpperCase();
if (/^[A-Z2-9]{8}$/.test(code)) {
  $("code").value = code;
  if (localStorage.getItem("joined:"+code)) request("join","",code);
  else {
    $("join").className = "primary";
    $("join").textContent = "Join game →";
    $("join").focus();
  }
}
window.onhashchange = ()=>location.reload();
setInterval(()=>{ if (state) request("sync"); },1500);
