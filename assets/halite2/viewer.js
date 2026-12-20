// Zero-dependency HTML5 Canvas Halite II Replay Viewer for DragonMaxxing.
// Decodes compact .json.gz replays using native browser DecompressionStream('gzip').

const PLAYER_COLORS = ["#ff4a1c", "#38bdf8", "#a855f7", "#22c55e"];

async function loadGzipJson(url) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  if (typeof DecompressionStream === "undefined") {
    throw new Error("Browser lacks DecompressionStream('gzip')");
  }
  const ds = new DecompressionStream("gzip");
  const decompressed = res.body.pipeThrough(ds);
  const text = await new Response(decompressed).text();
  return JSON.parse(text);
}

export async function mountHaliteViewer(container, replayUrl, label = "") {
  container.innerHTML = `<div class="hlt-loading">Loading replay…</div>`;
  let data;
  try {
    data = await loadGzipJson(replayUrl);
  } catch (e) {
    container.innerHTML = `<div class="hlt-loading">Failed to load replay (${e.message}).</div>`;
    return () => {};
  }

  const W = data.width;
  const H = data.height;
  const planetsBase = new Map();
  for (const p of data.planets) planetsBase.set(p.id, p);

  container.innerHTML = `
    <div class="hlt-box">
      <div class="hlt-hud" id="hlt-hud"></div>
      <canvas class="hlt-canvas" id="hlt-canvas" width="720" height="480"></canvas>
      <div class="hlt-controls">
        <button type="button" class="hlt-btn" id="hlt-play">Pause</button>
        <input type="range" class="hlt-scrub" id="hlt-scrub" min="0" max="${Math.max(0, data.frames.length - 1)}" value="0">
        <span class="hlt-turn" id="hlt-turn">0 / ${data.frames.length - 1}</span>
        <button type="button" class="hlt-btn" id="hlt-speed">2×</button>
      </div>
    </div>`;

  const canvas = container.querySelector("#hlt-canvas");
  const ctx = canvas.getContext("2d");
  const hudEl = container.querySelector("#hlt-hud");
  const playBtn = container.querySelector("#hlt-play");
  const scrub = container.querySelector("#hlt-scrub");
  const turnEl = container.querySelector("#hlt-turn");
  const speedBtn = container.querySelector("#hlt-speed");

  const speeds = [1, 2, 4, 8];
  let speedIdx = 1; // default 2x (12 fps)
  let playing = true;
  let frameIdx = 0;
  let lastTick = performance.now();
  let rafId = 0;
  let destroyed = false;

  const scaleX = canvas.width / W;
  const scaleY = canvas.height / H;
  const scale = Math.min(scaleX, scaleY);
  const offX = (canvas.width - W * scale) / 2;
  const offY = (canvas.height - H * scale) / 2;

  function drawFrame(idx) {
    const fr = data.frames[idx];
    if (!fr) return;

    // Background space grid
    ctx.fillStyle = "#0b0c11";
    ctx.fillRect(0, 0, canvas.width, canvas.height);

    ctx.strokeStyle = "rgba(255,255,255,0.035)";
    ctx.lineWidth = 1;
    const step = 40 * scale;
    for (let x = offX; x <= offX + W * scale; x += step) {
      ctx.beginPath(); ctx.moveTo(x, offY); ctx.lineTo(x, offY + H * scale); ctx.stroke();
    }
    for (let y = offY; y <= offY + H * scale; y += step) {
      ctx.beginPath(); ctx.moveTo(offX, y); ctx.lineTo(offX + W * scale, y); ctx.stroke();
    }

    const shipCounts = new Array(data.num_players).fill(0);
    const planetCounts = new Array(data.num_players).fill(0);

    // Draw planets
    for (const [pid, owner, hp, docked] of fr.p) {
      const base = planetsBase.get(pid);
      if (!base) continue;
      const px = offX + base.x * scale;
      const py = offY + base.y * scale;
      const pr = Math.max(3, base.r * scale);
      const col = owner >= 0 ? PLAYER_COLORS[owner % PLAYER_COLORS.length] : "#52525b";
      if (owner >= 0) planetCounts[owner]++;

      // Subtle glow for owned planets
      if (owner >= 0) {
        ctx.beginPath();
        ctx.arc(px, py, pr + 4, 0, Math.PI * 2);
        ctx.fillStyle = col + "26";
        ctx.fill();
      }

      ctx.beginPath();
      ctx.arc(px, py, pr, 0, Math.PI * 2);
      ctx.fillStyle = owner >= 0 ? col + "44" : "#22232c";
      ctx.fill();
      ctx.lineWidth = owner >= 0 ? 1.6 : 1;
      ctx.strokeStyle = col;
      ctx.stroke();

      if (docked > 0) {
        ctx.fillStyle = "#f3f1ec";
        ctx.font = "600 10px ui-monospace, monospace";
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText(String(docked), px, py);
      }
    }

    // Build ship lookup for attack lines
    const shipPos = new Map();
    for (const s of fr.s) {
      const [owner, sid, x, y] = s;
      shipCounts[owner] = (shipCounts[owner] || 0) + 1;
      shipPos.set(sid, [offX + x * scale, offY + y * scale, owner]);
    }

    // Draw attacks (lasers) & explosions
    for (const ev of fr.e) {
      if (ev[0] === "a") {
        const [, owner, sid, tgts] = ev;
        const src = shipPos.get(sid);
        if (!src) continue;
        ctx.strokeStyle = PLAYER_COLORS[owner % PLAYER_COLORS.length] + "cc";
        ctx.lineWidth = 1.2;
        for (const tid of tgts) {
          const dst = shipPos.get(tid);
          if (!dst) continue;
          ctx.beginPath();
          ctx.moveTo(src[0], src[1]);
          ctx.lineTo(dst[0], dst[1]);
          ctx.stroke();
        }
      } else if (ev[0] === "x") {
        const [, ex, ey, er, owner] = ev;
        const cx = offX + ex * scale;
        const cy = offY + ey * scale;
        const rr = Math.max(5, er * scale * 2.5);
        const col = owner >= 0 ? PLAYER_COLORS[owner % PLAYER_COLORS.length] : "#f59e0b";
        ctx.beginPath();
        ctx.arc(cx, cy, rr, 0, Math.PI * 2);
        ctx.fillStyle = col + "55";
        ctx.fill();
        ctx.strokeStyle = "#ffffffaa";
        ctx.lineWidth = 1;
        ctx.stroke();
      }
    }

    // Draw ships
    for (const [owner, sid, x, y, hp, dstat, vx, vy] of fr.s) {
      const sx = offX + x * scale;
      const sy = offY + y * scale;
      const col = PLAYER_COLORS[owner % PLAYER_COLORS.length];
      const ang = (vx !== 0 || vy !== 0) ? Math.atan2(vy, vx) : 0;
      const r = Math.max(2.6, 0.75 * scale);

      ctx.save();
      ctx.translate(sx, sy);
      ctx.rotate(ang);
      ctx.beginPath();
      if (dstat === 2) {
        // Docked ship: diamond
        ctx.arc(0, 0, r * 0.85, 0, Math.PI * 2);
      } else {
        // Flying ship: directional chevron
        ctx.moveTo(r * 1.4, 0);
        ctx.lineTo(-r, -r * 0.9);
        ctx.lineTo(-r * 0.5, 0);
        ctx.lineTo(-r, r * 0.9);
        ctx.closePath();
      }
      ctx.fillStyle = col;
      ctx.fill();
      ctx.restore();
    }

    // HUD
    hudEl.innerHTML = data.player_names.map((name, i) => {
      const col = PLAYER_COLORS[i % PLAYER_COLORS.length];
      return `<span class="hlt-p"><i style="background:${col}"></i><b>${name}</b><span>${shipCounts[i]} ships · ${planetCounts[i]}p</span></span>`;
    }).join("");
    scrub.value = String(idx);
    turnEl.textContent = `${idx} / ${data.frames.length - 1}`;
  }

  function loop(now) {
    if (destroyed) return;
    const fps = 6 * speeds[speedIdx];
    if (playing && now - lastTick >= 1000 / fps) {
      lastTick = now;
      frameIdx = (frameIdx + 1) % data.frames.length;
      drawFrame(frameIdx);
    }
    rafId = requestAnimationFrame(loop);
  }

  playBtn.addEventListener("click", () => {
    playing = !playing;
    playBtn.textContent = playing ? "Pause" : "Play";
  });
  speedBtn.addEventListener("click", () => {
    speedIdx = (speedIdx + 1) % speeds.length;
    speedBtn.textContent = `${speeds[speedIdx]}×`;
  });
  scrub.addEventListener("input", () => {
    frameIdx = Number(scrub.value);
    drawFrame(frameIdx);
  });

  drawFrame(0);
  rafId = requestAnimationFrame(loop);

  return () => {
    destroyed = true;
    cancelAnimationFrame(rafId);
  };
}
