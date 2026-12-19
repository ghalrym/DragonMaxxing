// Live in-browser image generator playground powered by ONNX Runtime Web.
// Supports instant preset prompts (pre-computed fp16 CLIP embeddings) AND
// arbitrary custom prompts (lazy-loaded CLIP-ViT-B/32 text encoder, cached in browser).

const ORT_CDN = "https://cdn.jsdelivr.net/npm/onnxruntime-web@1.21.0/dist/";
const TFJS_CDN = "https://cdn.jsdelivr.net/npm/@huggingface/transformers@3.5.1";
const CLIP_TEXT_ONNX_URL = "https://huggingface.co/xplato/clip-vit-base-patch32-text-onnx/resolve/main/model.onnx";
const CACHE_NAME = "dragonmaxing-ai-gen-v1";

let ortPromise = null;
const modelCache = new Map(); // configUrl -> { config, session, provider, presets }
let clipEncoderPromise = null;

async function getOrt() {
  if (!ortPromise) {
    ortPromise = import(ORT_CDN + "ort.webgpu.min.mjs").then((mod) => {
      const ort = mod.default || mod;
      if (ort.env && ort.env.wasm) {
        ort.env.wasm.wasmPaths = ORT_CDN;
        ort.env.wasm.numThreads = 1; // avoids SharedArrayBuffer COOP/COEP requirement on GitHub Pages
      }
      return ort;
    });
  }
  return ortPromise;
}

async function fetchCachedBytes(url, onProgress) {
  let cache = null;
  try {
    if ("caches" in window) cache = await caches.open(CACHE_NAME);
  } catch (_) {}

  if (cache) {
    const hit = await cache.match(url);
    if (hit && hit.ok) {
      return new Uint8Array(await hit.arrayBuffer());
    }
  }

  const res = await fetch(url);
  if (!res.ok) throw new Error(`Failed to fetch ${url} (${res.status})`);
  const total = Number(res.headers.get("content-length") || 0);

  let bytes;
  if (res.body && onProgress) {
    const reader = res.body.getReader();
    const chunks = [];
    let loaded = 0;
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      chunks.push(value);
      loaded += value.byteLength;
      onProgress(loaded, total);
    }
    bytes = new Uint8Array(loaded);
    let offset = 0;
    for (const c of chunks) {
      bytes.set(c, offset);
      offset += c.byteLength;
    }
  } else {
    bytes = new Uint8Array(await res.arrayBuffer());
  }

  if (cache) {
    try {
      await cache.put(url, new Response(bytes, { headers: { "Content-Type": "application/octet-stream" } }));
    } catch (_) {}
  }
  return bytes;
}

function f16ToF32(h) {
  const s = (h & 0x8000) >> 15;
  const e = (h & 0x7c00) >> 10;
  const f = h & 0x03ff;
  if (e === 0) return (s ? -1 : 1) * Math.pow(2, -14) * (f / 1024);
  if (e === 31) return f ? NaN : (s ? -Infinity : Infinity);
  return (s ? -1 : 1) * Math.pow(2, e - 15) * (1 + f / 1024);
}

function decodePresetsBin(bytes, count, seqLen, hiddenSize) {
  const u16 = new Uint16Array(bytes.buffer, bytes.byteOffset, bytes.byteLength / 2);
  const stride = seqLen * hiddenSize;
  const out = [];
  for (let i = 0; i < count; i++) {
    const arr = new Float32Array(stride);
    const base = i * stride;
    for (let j = 0; j < stride; j++) arr[j] = f16ToF32(u16[base + j]);
    out.push(arr);
  }
  return out;
}

function mulberry32(seed) {
  let a = seed >>> 0;
  return function () {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function randnArray(n, seed) {
  const rng = mulberry32(seed);
  const out = new Float32Array(n);
  for (let i = 0; i < n; i += 2) {
    const u1 = Math.max(1e-7, rng());
    const u2 = rng();
    const r = Math.sqrt(-2.0 * Math.log(u1));
    const th = 2.0 * Math.PI * u2;
    out[i] = r * Math.cos(th);
    if (i + 1 < n) out[i + 1] = r * Math.sin(th);
  }
  return out;
}

function computeAbar(T = 1000) {
  const abar = new Float64Array(T);
  let prod = 1.0;
  for (let k = 0; k < T; k++) {
    const beta = 1e-4 + ((0.02 - 1e-4) * k) / (T - 1);
    prod *= 1.0 - beta;
    abar[k] = prod;
  }
  return abar;
}

function renderChwToCanvas(chw, canvas) {
  const W = canvas.width;
  const H = canvas.height;
  const ctx = canvas.getContext("2d");
  const img = ctx.createImageData(W, H);
  const d = img.data;
  const plane = W * H;
  for (let p = 0; p < plane; p++) {
    const r = Math.max(-1, Math.min(1, chw[p]));
    const g = Math.max(-1, Math.min(1, chw[plane + p]));
    const b = Math.max(-1, Math.min(1, chw[2 * plane + p]));
    const o = p * 4;
    d[o] = Math.round((r * 0.5 + 0.5) * 255);
    d[o + 1] = Math.round((g * 0.5 + 0.5) * 255);
    d[o + 2] = Math.round((b * 0.5 + 0.5) * 255);
    d[o + 3] = 255;
  }
  ctx.putImageData(img, 0, 0);
}

async function createSessionAuto(ort, bytes) {
  if (typeof navigator !== "undefined" && navigator.gpu) {
    try {
      const s = await ort.InferenceSession.create(bytes, { executionProviders: ["webgpu"] });
      return { session: s, provider: "WebGPU" };
    } catch (e) {
      console.warn("WebGPU session failed, falling back to WASM:", e);
    }
  }
  const s = await ort.InferenceSession.create(bytes, { executionProviders: ["wasm"] });
  return { session: s, provider: "WASM" };
}

async function loadGenerator(configUrl, onStatus) {
  if (modelCache.has(configUrl)) return modelCache.get(configUrl);

  onStatus("Loading config & runtime…");
  const [config, ort] = await Promise.all([
    fetch(configUrl).then((r) => {
      if (!r.ok) throw new Error(`Config fetch failed (${r.status})`);
      return r.json();
    }),
    getOrt(),
  ]);

  onStatus("Downloading preset embeddings…");
  const presetBytes = await fetchCachedBytes(config.presetsBin);
  const presetVecs = decodePresetsBin(presetBytes, config.presets.length, config.seqLen, config.hiddenSize);

  onStatus("Downloading generator (8.9 MB)…");
  const onnxBytes = await fetchCachedBytes(config.onnx, (loaded, total) => {
    const mb = (loaded / 1e6).toFixed(1);
    const tot = total ? ` / ${(total / 1e6).toFixed(1)} MB` : " MB";
    onStatus(`Downloading generator… ${mb}${tot}`);
  });

  onStatus("Initializing ONNX Runtime…");
  const { session, provider } = await createSessionAuto(ort, onnxBytes);
  const bundle = { config, ort, session, provider, presetVecs };
  modelCache.set(configUrl, bundle);
  return bundle;
}

async function loadClipEncoder(onStatus) {
  if (clipEncoderPromise) return clipEncoderPromise;
  clipEncoderPromise = (async () => {
    onStatus("Loading CLIP tokenizer…");
    const [tf, ort] = await Promise.all([import(TFJS_CDN), getOrt()]);
    const tokenizer = await tf.AutoTokenizer.from_pretrained("Xenova/clip-vit-base-patch32");

    onStatus("Downloading CLIP text encoder (cached once)…");
    const bytes = await fetchCachedBytes(CLIP_TEXT_ONNX_URL, (loaded, total) => {
      const mb = (loaded / 1e6).toFixed(1);
      const tot = total ? ` / ${(total / 1e6).toFixed(0)} MB` : " MB";
      onStatus(`Downloading CLIP text encoder… ${mb}${tot}`);
    });

    onStatus("Initializing CLIP text encoder…");
    const session = await ort.InferenceSession.create(bytes, { executionProviders: ["wasm"] });
    return { tokenizer, session, ort };
  })().catch((err) => {
    clipEncoderPromise = null;
    throw err;
  });
  return clipEncoderPromise;
}

async function encodeCustomPrompt(prompt, seqLen, onStatus) {
  const { tokenizer, session, ort } = await loadClipEncoder(onStatus);
  onStatus("Encoding custom prompt…");
  const encoded = tokenizer(prompt, { padding: "max_length", max_length: seqLen, truncation: true });

  // Ensure exact length 77 with CLIP EOS pad id (49407)
  const ids = new BigInt64Array(seqLen);
  const mask = new BigInt64Array(seqLen);
  const rawIds = encoded.input_ids.data;
  const rawMask = encoded.attention_mask ? encoded.attention_mask.data : null;
  for (let i = 0; i < seqLen; i++) {
    if (i < rawIds.length) {
      ids[i] = BigInt(rawIds[i]);
      mask[i] = rawMask ? BigInt(rawMask[i]) : 1n;
    } else {
      ids[i] = 49407n;
      mask[i] = 0n;
    }
  }

  const feeds = {
    input_ids: new ort.Tensor("int64", ids, [1, seqLen]),
  };
  if (session.inputNames.includes("attention_mask")) {
    feeds.attention_mask = new ort.Tensor("int64", mask, [1, seqLen]);
  }
  const out = await session.run(feeds);
  const hidden = out.last_hidden_state || out[session.outputNames[0]];
  return new Float32Array(hidden.data);
}

export async function mountPlayground(container, configUrl) {
  container.innerHTML = `<div class="pg-loading">Loading playground configuration…</div>`;
  let config;
  try {
    const r = await fetch(configUrl);
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    config = await r.json();
  } catch (e) {
    container.innerHTML = `<div class="pg-loading">Live playground unavailable (${e.message}).</div>`;
    return;
  }

  const userPresets = config.presets.slice(1); // index 0 is null ("")
  const [C, H, W] = config.shape;
  const defaultPrompt = userPresets[0]?.prompt || "";

  container.innerHTML = `
    <div class="pg-head">
      <div>
        <h3 class="pg-title">Try in Browser</h3>
        <p class="pg-sub">Runs this model's exported ONNX weights locally on your device via ONNX Runtime Web — no server needed.</p>
      </div>
      <span class="pg-badge" id="pg-backend">8.9 MB ONNX · WebGPU / WASM</span>
    </div>
    <div class="pg-body">
      <div class="pg-stage">
        <canvas class="pg-canvas" id="pg-canvas" width="${W}" height="${H}"></canvas>
        <div class="pg-progress"><i id="pg-bar"></i></div>
        <div class="pg-status-row">
          <span class="pg-status" id="pg-status">Pick a preset or type any prompt, then click Generate.</span>
          <a class="pg-dl" id="pg-dl" hidden download="${config.model}.png">Save PNG</a>
        </div>
      </div>
      <div class="pg-controls">
        <div class="pg-presets" id="pg-presets">
          ${userPresets.map((p, idx) => `<button type="button" class="pg-chip${idx === 0 ? " on" : ""}" data-preset="${idx + 1}">${p.name}</button>`).join("")}
        </div>
        <label class="pg-field">
          <span class="pg-label">Prompt <em id="pg-mode-tag">Instant preset · 0 MB extra</em></span>
          <textarea id="pg-prompt" rows="3">${defaultPrompt}</textarea>
        </label>
        <div class="pg-grid">
          <label class="pg-field">
            <span class="pg-label">Seed</span>
            <span class="pg-seed-wrap">
              <input type="number" id="pg-seed" value="42" min="0" max="2147483647">
              <button type="button" id="pg-rand" title="Random seed">🎲</button>
            </span>
          </label>
          <label class="pg-field">
            <span class="pg-label">Steps <b id="pg-steps-v">${config.defaultSteps}</b></span>
            <input type="range" id="pg-steps" min="8" max="40" step="1" value="${config.defaultSteps}">
          </label>
          <label class="pg-field">
            <span class="pg-label">CFG <b id="pg-cfg-v">${config.defaultGuidance.toFixed(1)}</b></span>
            <input type="range" id="pg-cfg" min="1.0" max="7.0" step="0.5" value="${config.defaultGuidance}">
          </label>
        </div>
        <div class="pg-actions">
          <button type="button" class="pg-run" id="pg-run">Generate</button>
        </div>
      </div>
    </div>`;

  const canvas = container.querySelector("#pg-canvas");
  const barEl = container.querySelector("#pg-bar");
  const statusEl = container.querySelector("#pg-status");
  const backendEl = container.querySelector("#pg-backend");
  const dlEl = container.querySelector("#pg-dl");
  const promptEl = container.querySelector("#pg-prompt");
  const modeTagEl = container.querySelector("#pg-mode-tag");
  const seedEl = container.querySelector("#pg-seed");
  const randBtn = container.querySelector("#pg-rand");
  const stepsEl = container.querySelector("#pg-steps");
  const stepsValEl = container.querySelector("#pg-steps-v");
  const cfgEl = container.querySelector("#pg-cfg");
  const cfgValEl = container.querySelector("#pg-cfg-v");
  const runBtn = container.querySelector("#pg-run");
  const chips = [...container.querySelectorAll(".pg-chip")];

  // Fill initial dark checkerboard / blank canvas
  const c2d = canvas.getContext("2d");
  c2d.fillStyle = "#0e0e12";
  c2d.fillRect(0, 0, W, H);

  function matchPresetIndex(text) {
    const trimmed = text.trim();
    for (let i = 1; i < config.presets.length; i++) {
      if (config.presets[i].prompt === trimmed) return i;
    }
    return -1;
  }

  function updatePromptMode() {
    const idx = matchPresetIndex(promptEl.value);
    chips.forEach((c) => c.classList.toggle("on", Number(c.dataset.preset) === idx));
    if (idx > 0) {
      modeTagEl.textContent = "Instant preset · 0 MB extra";
      modeTagEl.classList.remove("custom");
    } else {
      modeTagEl.textContent = "Custom prompt · loads CLIP encoder once (cached)";
      modeTagEl.classList.add("custom");
    }
  }

  chips.forEach((chip) => {
    chip.addEventListener("click", () => {
      const idx = Number(chip.dataset.preset);
      promptEl.value = config.presets[idx].prompt;
      updatePromptMode();
    });
  });
  promptEl.addEventListener("input", updatePromptMode);
  randBtn.addEventListener("click", () => {
    seedEl.value = String(Math.floor(Math.random() * 100000));
  });
  stepsEl.addEventListener("input", () => { stepsValEl.textContent = stepsEl.value; });
  cfgEl.addEventListener("input", () => { cfgValEl.textContent = Number(cfgEl.value).toFixed(1); });

  let abortFlag = false;
  let running = false;

  const abar = computeAbar(1000);

  runBtn.addEventListener("click", async () => {
    if (running) {
      abortFlag = true;
      runBtn.disabled = true;
      statusEl.textContent = "Stopping…";
      return;
    }

    running = true;
    abortFlag = false;
    runBtn.textContent = "Stop";
    runBtn.classList.add("stop");
    dlEl.hidden = true;
    barEl.style.width = "4%";

    const setStatus = (msg) => { statusEl.textContent = msg; };

    try {
      const bundle = await loadGenerator(configUrl, setStatus);
      backendEl.textContent = `8.9 MB ONNX · ${bundle.provider}`;

      const promptText = promptEl.value.trim();
      const presetIdx = matchPresetIndex(promptText);
      const nullCtx = bundle.presetVecs[0];
      let condCtx;
      if (presetIdx > 0) {
        condCtx = bundle.presetVecs[presetIdx];
      } else {
        condCtx = await encodeCustomPrompt(promptText, config.seqLen, setStatus);
      }

      if (abortFlag) throw new Error("Stopped");

      const steps = Math.max(4, Math.min(60, Number(stepsEl.value) || config.defaultSteps));
      const guidance = Number(cfgEl.value) || config.defaultGuidance;
      const seed = Number(seedEl.value) || 0;
      const N = C * H * W;
      const strideCtx = config.seqLen * config.hiddenSize;

      // Build batched ctx [cond, null] once
      const ctx2Data = new Float32Array(2 * strideCtx);
      ctx2Data.set(condCtx, 0);
      ctx2Data.set(nullCtx, strideCtx);
      const ctx2Tensor = new bundle.ort.Tensor("float32", ctx2Data, [2, config.seqLen, config.hiddenSize]);

      // Timesteps: flip(round(linspace(0, 999, steps + 1)))
      const timesteps = [];
      for (let i = 0; i <= steps; i++) {
        timesteps.push(Math.round((999.0 * (steps - i)) / steps));
      }

      const x = randnArray(N, seed);
      const x0 = new Float32Array(N);
      const x2Data = new Float32Array(2 * N);
      const t2Data = new Float32Array(2);

      const tStart = performance.now();
      for (let i = 0; i < steps; i++) {
        if (abortFlag) throw new Error("Stopped");
        const tVal = timesteps[i];
        t2Data[0] = tVal;
        t2Data[1] = tVal;
        x2Data.set(x, 0);
        x2Data.set(x, N);

        const feeds = {
          x: new bundle.ort.Tensor("float32", x2Data, [2, C, H, W]),
          t: new bundle.ort.Tensor("float32", t2Data, [2]),
          ctx: ctx2Tensor,
        };
        const out = await bundle.session.run(feeds);
        const v = out.v.data;

        const a_t = abar[tVal];
        const sqrtA = Math.sqrt(a_t);
        const sqrt1mA = Math.sqrt(1.0 - a_t);
        const isLast = i === steps - 1;
        const a_next = isLast ? 1.0 : abar[timesteps[i + 1]];
        const sqrtANext = Math.sqrt(a_next);
        const sqrt1mANext = Math.sqrt(1.0 - a_next);

        for (let k = 0; k < N; k++) {
          const v_c = v[k];
          const v_u = v[N + k];
          const v_cfg = v_u + guidance * (v_c - v_u);
          const x0k = sqrtA * x[k] - sqrt1mA * v_cfg;
          x0[k] = x0k;
          if (isLast) {
            x[k] = Math.max(-1.0, Math.min(1.0, x0k));
          } else {
            const eps = sqrt1mA * x[k] + sqrtA * v_cfg;
            x[k] = sqrtANext * x0k + sqrt1mANext * eps;
          }
        }

        renderChwToCanvas(isLast ? x : x0, canvas);
        const pct = Math.round(((i + 1) / steps) * 100);
        barEl.style.width = `${pct}%`;
        const elapsed = ((performance.now() - tStart) / 1000).toFixed(1);
        setStatus(`Step ${i + 1} / ${steps} · ${elapsed}s (${bundle.provider})`);
        await new Promise((r) => requestAnimationFrame(r));
      }

      const totalSec = ((performance.now() - tStart) / 1000).toFixed(2);
      setStatus(`Generated in ${totalSec}s (${steps} DDIM steps · ${bundle.provider})`);
      dlEl.href = canvas.toDataURL("image/png");
      dlEl.download = `${config.model}_seed${seed}.png`;
      dlEl.hidden = false;
    } catch (err) {
      if (err && err.message === "Stopped") {
        setStatus("Generation stopped.");
      } else {
        console.error(err);
        setStatus(`Error: ${err?.message || err}`);
      }
      barEl.style.width = "0%";
    } finally {
      running = false;
      abortFlag = false;
      runBtn.disabled = false;
      runBtn.textContent = "Generate";
      runBtn.classList.remove("stop");
    }
  });
}
