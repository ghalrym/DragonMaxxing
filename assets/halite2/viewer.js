// Authentic 2017 Halite II Replay Viewer (using official MIT-licensed Halite-II sprites).
// Renders at smooth 60 FPS with sub-frame ship interpolation, official space nebula backdrop,
// textured planets + rotating ownership rings, ship sprites + auras + exhaust plumes,
// animated mining tractor beams, battle lasers, and multi-frame ship/planet explosions.
// Works identically over file:// (via window.HALITE2_REPLAY_DATA) and http(s):// (via fetch).
(function () {
  // Resolve repo root from this script's own URL so replay assets load cleanly
  // both from root index.html and from nested model sites (e.g. runs/website/<slug>/index.html).
  const _viewerScript = document.currentScript;
  const _rootBase = _viewerScript ? new URL("../../", _viewerScript.src).href : "";
  const _resolveUrl = (u) => (_rootBase && !/^(?:[a-z]+:|\/)/i.test(u)) ? new URL(u, _rootBase).href : u;

  // Exact 2017 Two Sigma Halite II player & neutral planet palette (libhaliteviz/src/assets.js)
  const PLAYER_COLORS = ["#bd00db", "#63ceca", "#ffbe00", "#c5ec98"];
  const PLANET_NEUTRAL = "#b7b7b7";
  const WEAPON_RADIUS = 5.0;
  const MAX_SPEED = 7.0;
  const MAX_HP = 255.0;

  let spritesPromise = null;

  function loadImg(src) {
    return new Promise((resolve, reject) => {
      const im = new Image();
      im.onload = () => resolve(im);
      im.onerror = () => reject(new Error("Sprite load failed"));
      im.src = src;
    });
  }

  // Pixi-style multiplicative tint onto an offscreen canvas (preserves sprite shading & alpha)
  function tintImage(img, hexColor) {
    const c = document.createElement("canvas");
    c.width = img.width;
    c.height = img.height;
    const g = c.getContext("2d");
    g.drawImage(img, 0, 0);
    g.globalCompositeOperation = "multiply";
    g.fillStyle = hexColor;
    g.fillRect(0, 0, c.width, c.height);
    g.globalCompositeOperation = "destination-in";
    g.drawImage(img, 0, 0);
    return c;
  }

  function getSprites() {
    if (spritesPromise) return spritesPromise;
    spritesPromise = (async () => {
      const S = window.HALITE2_SPRITES;
      if (!S) return null;
      const [bg, planetCore, planetRing, ship, aura, trail, tractor, laser, shipExp, planetExp] = await Promise.all([
        loadImg(S.bg),
        loadImg(S.planetCore),
        loadImg(S.planetRing),
        loadImg(S.ship),
        loadImg(S.aura),
        loadImg(S.trail),
        loadImg(S.tractor.uri),
        loadImg(S.laser.uri),
        loadImg(S.shipExp.uri),
        loadImg(S.planetExp.uri),
      ]);

      const palette = [PLANET_NEUTRAL, ...PLAYER_COLORS];
      const tinted = {
        planetCore: {},
        planetRing: {},
        ship: {},
        aura: {},
      };
      for (const col of palette) {
        tinted.planetCore[col] = tintImage(planetCore, col);
        tinted.planetRing[col] = tintImage(planetRing, col);
      }
      for (const col of PLAYER_COLORS) {
        tinted.ship[col] = tintImage(ship, col);
        tinted.aura[col] = tintImage(aura, col);
      }
      return {
        bg,
        trail,
        tinted,
        tractor: { img: tractor, n: S.tractor.n, w: S.tractor.w, h: S.tractor.h },
        laser: { img: laser, n: S.laser.n, w: S.laser.w, h: S.laser.h },
        shipExp: { img: shipExp, n: S.shipExp.n, w: S.shipExp.w, h: S.shipExp.h },
        planetExp: { img: planetExp, n: S.planetExp.n, w: S.planetExp.w, h: S.planetExp.h },
      };
    })();
    return spritesPromise;
  }

  async function gunzipBytes(bytes) {
    if (typeof DecompressionStream === "undefined") {
      throw new Error("Browser lacks DecompressionStream('gzip')");
    }
    const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"));
    const text = await new Response(stream).text();
    return JSON.parse(text);
  }

  function loadScriptOnce(src) {
    return new Promise((resolve, reject) => {
      const s = document.createElement("script");
      s.src = src;
      s.onload = () => { s.remove(); resolve(); };
      s.onerror = () => { s.remove(); reject(new Error(`Failed to load ${src}`)); };
      document.head.appendChild(s);
    });
  }

  async function loadGzipJson(url) {
    window.HALITE2_REPLAY_DATA = window.HALITE2_REPLAY_DATA || {};
    if (!window.HALITE2_REPLAY_DATA[url]) {
      try {
        await loadScriptOnce(_resolveUrl(url + ".js"));
      } catch (_) {
        // Fallback to direct fetch (e.g. over HTTP without .js wrappers)
      }
    }
    const inlineMap = window.HALITE2_REPLAY_DATA;
    if (inlineMap && inlineMap[url]) {
      const bin = atob(inlineMap[url]);
      const bytes = new Uint8Array(bin.length);
      for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
      return gunzipBytes(bytes);
    }
    const res = await fetch(_resolveUrl(url));
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const bytes = new Uint8Array(await res.arrayBuffer());
    return gunzipBytes(bytes);
  }

  async function mountHaliteViewer(container, replayUrl) {
    container.innerHTML = `<div class="hlt-loading">Loading Halite II replay…</div>`;
    let data, sp;
    try {
      [data, sp] = await Promise.all([loadGzipJson(replayUrl), getSprites()]);
    } catch (e) {
      container.innerHTML = `<div class="hlt-loading">Failed to load replay (${e.message}).</div>`;
      return () => {};
    }

    const W = data.width;
    const H = data.height;
    const totalFrames = data.frames.length;
    const planetsBase = new Map();
    const planetRot = new Map();
    for (const p of data.planets) {
      planetsBase.set(p.id, p);
      // Deterministic core orientation per planet id (matches official visualizer)
      planetRot.set(p.id, ((p.id * 2654435761) % 360) * (Math.PI / 180));
    }

    container.innerHTML = `
      <div class="hlt-box" id="hlt-box">
        <div class="hlt-hud" id="hlt-hud"></div>
        <canvas class="hlt-canvas" id="hlt-canvas" width="960" height="640"></canvas>
        <div class="hlt-controls">
          <button type="button" class="hlt-btn" id="hlt-play">Pause</button>
          <input type="range" class="hlt-scrub" id="hlt-scrub" min="0" max="${Math.max(0, totalFrames - 1)}" value="0">
          <span class="hlt-turn" id="hlt-turn">0 / ${totalFrames - 1}</span>
          <button type="button" class="hlt-btn" id="hlt-speed">1×</button>
          <button type="button" class="hlt-btn" id="hlt-fs" title="Fullscreen">⛶</button>
        </div>
      </div>`;

    const boxEl = container.querySelector("#hlt-box");
    const canvas = container.querySelector("#hlt-canvas");
    const ctx = canvas.getContext("2d");
    const hudEl = container.querySelector("#hlt-hud");
    const playBtn = container.querySelector("#hlt-play");
    const scrub = container.querySelector("#hlt-scrub");
    const turnEl = container.querySelector("#hlt-turn");
    const speedBtn = container.querySelector("#hlt-speed");
    const fsBtn = container.querySelector("#hlt-fs");

    // Official Halite II runs ~4-6 turns/sec at 1x with smooth 60fps interpolation
    const speeds = [0.5, 1, 2, 4];
    let speedIdx = 1; // 1x = 5 turns/sec smoothly interpolated
    let playing = true;
    let simTime = 0.0; // continuous turn index (float in [0, totalFrames - 1])
    let lastNow = performance.now();
    let ringAngle = 0.0;
    let rafId = 0;
    let destroyed = false;

    const scale = Math.min(canvas.width / W, canvas.height / H);
    const offX = (canvas.width - W * scale) / 2;
    const offY = (canvas.height - H * scale) / 2;

    // Pre-index next-frame ship positions for butter-smooth interpolation
    const shipMaps = data.frames.map((fr) => {
      const m = new Map();
      for (const s of fr.s) m.set(s[1], s);
      return m;
    });

    function draw(tFloat, dtSec) {
      const fIdx = Math.min(totalFrames - 1, Math.floor(tFloat));
      const frac = fIdx < totalFrames - 1 ? tFloat - fIdx : 0.0;
      const fr = data.frames[fIdx];
      const nextMap = fIdx < totalFrames - 1 ? shipMaps[fIdx + 1] : null;
      if (!fr) return;

      ringAngle += dtSec * 0.45;

      // 1. Official deep-space nebula starfield background
      if (sp && sp.bg) {
        ctx.drawImage(sp.bg, 0, 0, canvas.width, canvas.height);
      } else {
        ctx.fillStyle = "#080912";
        ctx.fillRect(0, 0, canvas.width, canvas.height);
      }

      const shipCounts = new Array(data.num_players).fill(0);
      const planetCounts = new Array(data.num_players).fill(0);

      // 2. Official Planets (Core + rotating Ring tinted by owner)
      for (const [pid, owner, hp, docked] of fr.p) {
        if (hp <= 0) continue;
        const base = planetsBase.get(pid);
        if (!base) continue;
        const px = offX + base.x * scale;
        const py = offY + base.y * scale;
        const pr = base.r * scale;
        const col = owner >= 0 ? PLAYER_COLORS[owner % PLAYER_COLORS.length] : PLANET_NEUTRAL;
        if (owner >= 0) planetCounts[owner]++;

        if (sp) {
          // Core
          ctx.save();
          ctx.translate(px, py);
          ctx.rotate(planetRot.get(pid) || 0);
          ctx.globalAlpha = owner >= 0 ? 1.0 : 0.55;
          ctx.drawImage(sp.tinted.planetCore[col], -pr, -pr, pr * 2, pr * 2);
          ctx.restore();

          // Rotating Halo Ring (exact anchor & ratio from libhaliteviz/src/planet.js)
          ctx.save();
          ctx.translate(px, py);
          ctx.rotate(owner >= 0 ? ringAngle + pid : pid);
          ctx.globalAlpha = owner >= 0 ? 0.55 : 0.22;
          const rw = 1.4 * (207 / 167) * 2 * pr;
          const rh = rw;
          const ax = (54 / 104) * rw;
          const ay = (54 / 108) * rh;
          ctx.drawImage(sp.tinted.planetRing[col], -ax, -ay, rw, rh);
          ctx.restore();
        }
      }

      // 3. Interpolate ship positions & build lookup for attacks/tractor beams
      const interpShips = [];
      const shipPos = new Map();
      for (const s of fr.s) {
        const [owner, sid, x0, y0, hp, dstat, vx, vy, pidDock = -1] = s;
        shipCounts[owner] = (shipCounts[owner] || 0) + 1;

        let x = x0;
        let y = y0;
        let ang = (vx !== 0 || vy !== 0) ? Math.atan2(vy, vx) : 0;
        let speed = Math.hypot(vx, vy);

        if (nextMap && nextMap.has(sid)) {
          const ns = nextMap.get(sid);
          const dx = ns[2] - x0;
          const dy = ns[3] - y0;
          x = x0 + frac * dx;
          y = y0 + frac * dy;
          const d = Math.hypot(dx, dy);
          if (d > 0.05) {
            ang = Math.atan2(dy, dx);
            speed = Math.min(MAX_SPEED, d);
          }
        } else if (dstat === 0 && speed > 0.01) {
          x = x0 + frac * vx;
          y = y0 + frac * vy;
        }

        const sx = offX + x * scale;
        const sy = offY + y * scale;
        const rec = { owner, sid, sx, sy, hp, dstat, ang, speed, pidDock };
        interpShips.push(rec);
        shipPos.set(sid, rec);
      }

      // 4. Ship weapon auras + animated mining tractor beams + thruster exhaust plumes
      const rWeapon = WEAPON_RADIUS * scale;
      const shipSz = Math.max(7, 0.7 * rWeapon);

      for (const sh of interpShips) {
        const col = PLAYER_COLORS[sh.owner % PLAYER_COLORS.length];

        // Weapon radius aura (libhaliteviz: alpha = 0.1 + 0.2 * hp / 255)
        if (sp) {
          ctx.save();
          ctx.globalAlpha = 0.10 + 0.22 * (sh.hp / MAX_HP);
          ctx.drawImage(sp.tinted.aura[col], sh.sx - rWeapon, sh.sy - rWeapon, rWeapon * 2, rWeapon * 2);
          ctx.restore();
        }

        // Animated tractor beam when docked / docking / undocking
        if (sh.dstat !== 0 && sh.pidDock >= 0 && planetsBase.has(sh.pidDock)) {
          const pb = planetsBase.get(sh.pidDock);
          const px = offX + pb.x * scale;
          const py = offY + pb.y * scale;
          const dx = px - sh.sx;
          const dy = py - sh.sy;
          const dist = Math.hypot(dx, dy);
          const beamLen = Math.max(0, dist - pb.r * scale * 0.85);
          if (beamLen > 2) {
            ctx.save();
            ctx.translate(sh.sx, sh.sy);
            ctx.rotate(Math.atan2(dy, dx) - Math.PI / 2);
            if (sp) {
              const tIdx = Math.floor((tFloat * 8) % sp.tractor.n);
              ctx.globalAlpha = sh.dstat === 2 ? 0.85 : 0.45;
              ctx.drawImage(
                sp.tractor.img,
                tIdx * sp.tractor.w, 0, sp.tractor.w, sp.tractor.h,
                -3, 0, 6, beamLen
              );
            } else {
              ctx.strokeStyle = col;
              ctx.lineWidth = 2;
              ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(0, beamLen); ctx.stroke();
            }
            ctx.restore();
          }
        }

        // Thruster exhaust flame when flying
        if (sp && sh.dstat === 0 && sh.speed > 0.3) {
          const velFactor = Math.min(1, sh.speed / MAX_SPEED);
          const ew = Math.max(2.5, 0.28 * rWeapon);
          const eh = Math.max(6, 0.55 * velFactor * (120 / 11) * ew);
          ctx.save();
          ctx.translate(sh.sx, sh.sy);
          ctx.rotate(sh.ang + Math.PI / 2);
          ctx.globalAlpha = 0.55 * velFactor;
          ctx.drawImage(sp.trail, -ew / 2, 0, ew, eh);
          ctx.restore();
        }
      }

      // 5. Ship sprites
      for (const sh of interpShips) {
        const col = PLAYER_COLORS[sh.owner % PLAYER_COLORS.length];
        ctx.save();
        ctx.translate(sh.sx, sh.sy);
        ctx.rotate(sh.ang + Math.PI / 2);
        if (sp) {
          const sw = shipSz;
          const shh = shipSz * (16 / 26);
          ctx.drawImage(sp.tinted.ship[col], -sw / 2, -shh / 2, sw, shh);
        }
        ctx.restore();
      }

      // 6. Battle laser attacks (animated ship-battle.png + glowing laser core)
      for (const ev of fr.e) {
        if (ev[0] === "a") {
          const [, owner, sid, tgts] = ev;
          const src = shipPos.get(sid);
          if (!src) continue;
          const col = PLAYER_COLORS[owner % PLAYER_COLORS.length];
          for (const tid of tgts) {
            const dst = shipPos.get(tid);
            if (!dst) continue;
            const dx = dst.sx - src.sx;
            const dy = dst.sy - src.sy;
            const dist = Math.hypot(dx, dy);
            if (dist < 1) continue;
            ctx.save();
            ctx.translate(src.sx, src.sy);
            ctx.rotate(Math.atan2(dy, dx));
            if (sp) {
              const lIdx = Math.min(sp.laser.n - 1, Math.floor(frac * sp.laser.n));
              const bh = Math.max(7, dist * 0.28);
              ctx.globalCompositeOperation = "lighter";
              ctx.drawImage(
                sp.laser.img,
                lIdx * sp.laser.w, 0, sp.laser.w, sp.laser.h,
                0, -bh / 2, dist, bh
              );
            }
            ctx.strokeStyle = col;
            ctx.globalAlpha = 0.75;
            ctx.lineWidth = 1.4;
            ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(dist, 0); ctx.stroke();
            ctx.restore();
          }
        }
      }

      // 7. Animated multi-frame explosions (both current frame & trailing glow from previous frame)
      const drawExplosions = (frameEvents, progress) => {
        if (!sp || progress < 0 || progress >= 1) return;
        for (const ev of frameEvents) {
          if (ev[0] !== "sx" && ev[0] !== "px" && ev[0] !== "x") continue;
          const [kind, ex, ey, er] = ev;
          const cx = offX + ex * scale;
          const cy = offY + ey * scale;
          const isPlanet = kind === "px" || er > 2.0;
          const atlas = isPlanet ? sp.planetExp : sp.shipExp;
          const fi = Math.min(atlas.n - 1, Math.floor(progress * atlas.n));
          const sz = isPlanet ? Math.max(48, er * scale * 4.5) : Math.max(24, rWeapon * 2.2);
          ctx.save();
          ctx.globalCompositeOperation = "lighter";
          ctx.drawImage(atlas.img, fi * atlas.w, 0, atlas.w, atlas.h, cx - sz / 2, cy - sz / 2, sz, sz);
          ctx.restore();
        }
      };
      drawExplosions(fr.e, frac * 0.65);
      if (fIdx > 0) drawExplosions(data.frames[fIdx - 1].e, 0.55 + frac * 0.45);

      // 8. HUD update
      hudEl.innerHTML = data.player_names.map((name, i) => {
        const col = PLAYER_COLORS[i % PLAYER_COLORS.length];
        return `<span class="hlt-p"><i style="background:${col}"></i><b>${name}</b><span>${shipCounts[i]} ships · ${planetCounts[i]}p</span></span>`;
      }).join("");
      scrub.value = String(fIdx);
      turnEl.textContent = `${fIdx} / ${totalFrames - 1}`;
    }

    function loop(now) {
      if (destroyed) return;
      const dt = Math.min(0.1, (now - lastNow) / 1000);
      lastNow = now;
      if (playing && totalFrames > 1) {
        const turnsPerSec = 5.0 * speeds[speedIdx];
        simTime += dt * turnsPerSec;
        if (simTime >= totalFrames - 1) simTime = 0.0;
      }
      draw(simTime, dt);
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
      simTime = Number(scrub.value);
      draw(simTime, 0);
    });
    fsBtn.addEventListener("click", () => {
      if (document.fullscreenElement === boxEl) document.exitFullscreen().catch(() => {});
      else if (boxEl.requestFullscreen) boxEl.requestFullscreen().catch(() => {});
    });

    draw(0, 0);
    rafId = requestAnimationFrame(loop);

    return () => {
      destroyed = true;
      cancelAnimationFrame(rafId);
    };
  }

  window.mountHaliteViewer = mountHaliteViewer;
})();
