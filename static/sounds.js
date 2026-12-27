const chessAudio = (() => {
  const button = document.getElementById("sound");
  const names = ["move", "castle", "capture", "fork", "check", "mate"];
  const buffers = new Map();
  const playing = new Set();
  let enabled = localStorage.getItem("sound") !== "off";
  let context, next = 0, generation = 0;
  let pending = Promise.resolve();

  function label() {
    button.textContent = enabled ? "Sound on" : "Sound off";
    button.setAttribute("aria-pressed", String(enabled));
  }

  function unlock() {
    if (!enabled || !window.AudioContext) return;
    try {
      context ??= new AudioContext();
      if (context.state !== "running") context.resume().catch(()=>{});
      for (const name of names) {
        if (buffers.has(name)) continue;
        buffers.set(name, fetch("/sounds/"+name+".wav")
          .then(response=>response.arrayBuffer())
          .then(data=>context.decodeAudioData(data))
          .catch(()=>{ buffers.delete(name); return null; }));
      }
    } catch { /* Audio support must never block the game. */ }
  }

  function stop() {
    generation++;
    for (const source of playing) source.stop();
    playing.clear();
    next = 0;
  }

  label();
  for (const event of ["pointerdown", "keydown", "click"]) {
    document.addEventListener(event, unlock, {capture:true, passive:true});
  }
  button.onclick = ()=>{
    enabled = !enabled;
    localStorage.setItem("sound", enabled ? "on" : "off");
    if (enabled) unlock();
    else stop();
    label();
  };

  function update(previous, current) {
    if (!previous || previous.id !== current.id || previous.round !== current.round) {
      stop();
      return;
    }
    if (!enabled || !context || !current.sounds) return;
    const fresh = current.sounds.slice(previous.history.length);
    if (!fresh.length) return;
    const token = generation;
    // A single update can contain the opponent's move and an immediate premove.
    pending = pending.then(async ()=>{
      for (const cues of fresh) {
        for (const cue of cues) {
          const buffer = await buffers.get(cue);
          if (token !== generation || context.state !== "running") return;
          if (!buffer) continue;
          const source = context.createBufferSource();
          source.buffer = buffer;
          source.connect(context.destination);
          source.onended = ()=>playing.delete(source);
          playing.add(source);
          next = Math.max(next, context.currentTime);
          source.start(next);
          next += 0.135;
        }
        next += 0.085;
      }
    }).catch(()=>{});
  }
  return {update};
})();
