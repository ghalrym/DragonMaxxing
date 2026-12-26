// Canonical DragonMaxing benchmark dataset (shared across root index.html and model-designed sites).
// Asset paths are automatically resolved relative to the repository root so this script works
// identically over file:// and http(s):// from any directory depth.
(function () {
  const scriptEl = document.currentScript;
  const rootBase = scriptEl ? new URL("../", scriptEl.src).href : "./";
  const asset = (p) => (p && !/^(?:[a-z]+:|\/)/i.test(p) ? new URL(p, rootBase).href : p);

  const BRANDING = {
    name: "DragonMaxing",
    tagline: "AI Model Benchmarks — 3D Dragon, 30s Song, Halite II, Website Design, Open Source",
    logo: asset("assets/branding/dragonmaxing-logo.png"),
    logoTransparent: asset("assets/branding/dragonmaxing-logo-transparent-concept.png"),
    favicon: asset("assets/branding/dragonmaxing-favicon.png"),
    logoWidth: 2172,
    logoHeight: 724
  };

  const MODELS = [
  {
    "id": "claude-fable-5-2",
    "name": "Claude Fable 5.2",
    "lab": "anthropic",
    "dragon": "Shardwing",
    "img": "assets/renders/shardwing.jpg",
    "fit": "contain-shard",
    "score": 9.3,
    "time": "10m 21s",
    "status": "scored",
    "date": "2026-12-04",
    "summary": "Low-poly sapphire dragon with floating magenta and gold crystal-blade wings."
  },
  {
    "id": "gpt-6.3-astra",
    "name": "GPT-6.3 Astra",
    "lab": "openai",
    "dragon": "The Sun Thief",
    "img": "assets/renders/sun_thief.jpg",
    "fit": "contain-sun",
    "score": 9.67,
    "time": "12m 56s",
    "status": "scored",
    "date": "2026-12-11",
    "summary": "Jade-scaled sea dragon curled around a glowing sun pearl with gold antlers and flowing fins."
  },
  {
    "id": "gemini-4-neon",
    "name": "Gemini 4 Neon",
    "lab": "google",
    "dragon": "Ignis Rex",
    "img": "assets/renders/ignis_rex.jpg",
    "fit": "",
    "score": 4.67,
    "time": "17m 18s",
    "status": "scored",
    "date": "2026-11-24",
    "summary": "High-poly obsidian and magma dragon roaring on a volcanic crag."
  },
  {
    "id": "gpt-6.2-astra",
    "name": "GPT-6.2 Astra",
    "lab": "openai",
    "dragon": "Vesperglass",
    "img": "assets/renders/vesperglass.jpg",
    "fit": "",
    "score": 9.33,
    "time": "10m 20s",
    "status": "scored",
    "date": "2026-12-04",
    "summary": "Low-poly four-winged comet-moth dragon perched on hexagonal basalt."
  },
  {
    "id": "Qwen4-Surgical-v0.3",
    "name": "Qwen4 Surgical v0.3",
    "lab": "qwen",
    "dragon": "Crystal Serpent",
    "img": "assets/renders/qwen4_surgical.jpg",
    "fit": "",
    "score": 5.9,
    "time": "3m 48s",
    "status": "scored",
    "date": "2026-12-12",
    "summary": "Faceted obsidian serpent coiled with glowing cyan crystals under a full moon."
  },
  {
    "id": "qwen4-35b-a3b",
    "name": "Qwen4 35B",
    "lab": "qwen",
    "dragon": "Qwen4 Dragon",
    "img": "assets/renders/qwen4_final.jpg",
    "fit": "",
    "score": 3.33,
    "time": "20m 2s",
    "status": "scored",
    "date": "2026-12-04",
    "summary": "Faceted low-poly procedural dragon built in Blender CLI."
  },
  {
    "id": "us.amazon.ergo-1.0",
    "name": "Amazon Ergo 1.0",
    "lab": "amazon",
    "dragon": "Vaeloryx, the Ember Sovereign",
    "img": "assets/renders/ergo_1_0.jpg",
    "fit": "",
    "score": 1,
    "time": "10m 11s",
    "status": "scored",
    "date": "2026-12-16",
    "summary": "Crimson-scaled dragon with sweeping ivory horns, ember-veined wings, and fire breath perched on a dark basalt dais."
  },
  {
    "id": "inkling-2-mini",
    "name": "Inkling 2 Mini",
    "lab": "strata",
    "dragon": "Inkling Dragon",
    "img": "assets/renders/inkling_2_mini.jpg",
    "fit": "",
    "score": 1.67,
    "time": "1h+",
    "status": "scored",
    "date": "2026-12-16",
    "summary": "Teal serpentine dragon with swept gold horns, violet faceted wings and tail fin, and a glowing chest crystal."
  },
  {
    "id": "gpt-6.2-sol",
    "name": "GPT-6.2 Sol",
    "lab": "openai",
    "dragon": "Vespercoil",
    "img": "assets/renders/gpt_6_2_sol.jpg",
    "fit": "",
    "score": 1.67,
    "time": "1m 29s",
    "status": "scored",
    "date": "2026-12-16",
    "summary": "Verdigris scaled dragon with a crown of gold horns and amber wings framed against a glowing eclipse ring."
  },
  {
    "id": "gemini-4-carbon",
    "name": "Gemini 4 Carbon",
    "lab": "google",
    "dragon": "Vaelgorath, the Obsidian Pyre-Sovereign",
    "img": "assets/renders/gemini_4_carbon.jpg",
    "fit": "",
    "score": 10,
    "time": "32m 25s",
    "status": "scored",
    "date": "2026-12-16",
    "summary": "Obsidian-scaled dragon breathing a torrent of golden-crimson fire from a hexagonal basalt spire with backlit amber wings."
  },
  {
    "id": "gemini-4-hydrogen",
    "name": "Gemini 4 Hydrogen",
    "lab": "google",
    "dragon": "Pyraethon, the Obsidian-Crowned Wyrm",
    "img": "assets/renders/gemini_4_hydrogen.jpg",
    "fit": "",
    "score": 7.33,
    "time": "12m 10s",
    "status": "scored",
    "date": "2026-12-16",
    "summary": "Volcanic obsidian-bronze wyrm perched roaring on fractured basalt over glowing magma with crimson ember-veined wings."
  },
  {
    "id": "claude-opus-5-5",
    "name": "Claude Opus 5.5",
    "lab": "anthropic",
    "dragon": "Vharnox, the Cinder Sovereign",
    "img": "assets/renders/claude_opus_5_5.jpg",
    "fit": "",
    "score": 8.2,
    "time": "53m 41s",
    "status": "scored",
    "date": "2026-12-16",
    "summary": "Seamless 900k-face black-scaled dragon with glowing magma cracks and translucent veined wings roaring above a lava sea."
  },
  {
    "id": "claude-sonnet-5-5",
    "name": "Claude Sonnet 5.5",
    "lab": "anthropic",
    "dragon": "Cinderwing",
    "img": "assets/renders/claude_sonnet_5_5.jpg",
    "fit": "",
    "score": 5.6,
    "time": "54m 58s",
    "status": "scored",
    "date": "2026-12-16",
    "summary": "Crimson ember-scaled dragon perched on a cracked-lava crag, roaring a volumetric fire plume beneath a full moon."
  },
  {
    "id": "claude-haiku-5-5",
    "name": "Claude Haiku 5.5",
    "lab": "anthropic",
    "dragon": "Vaelthrax, the Emberscale",
    "img": "assets/renders/claude_haiku_5_5.jpg",
    "fit": "",
    "score": 2.3,
    "time": "4m 27s",
    "status": "scored",
    "date": "2026-12-16",
    "summary": "Jade-scaled wyrm with gold dorsal spines, glowing eyes, and a fire cone perched on a dark crag."
  },
  {
    "id": "gpt-6.1-terra",
    "name": "GPT-6.1 Terra",
    "lab": "openai",
    "dragon": "Vesper, the Ember Warden",
    "img": "assets/renders/gpt_6_1_terra.jpg",
    "fit": "",
    "score": 1.67,
    "time": "26s",
    "status": "scored",
    "date": "2026-12-16",
    "summary": "Midnight-jade dragon with gilded chest armor, sweeping horns, and ember particles on a round plinth."
  },
  {
    "id": "gpt-6-astra",
    "name": "GPT-6 Astra",
    "lab": "openai",
    "dragon": "Aureth, the Tidefire Sovereign",
    "img": "assets/renders/gpt_6_astra.jpg",
    "fit": "",
    "score": 1,
    "time": "1m 4s",
    "status": "scored",
    "date": "2026-12-16",
    "summary": "Turquoise-and-gold dragon with luminous wing veins, sweeping horns, and coiled tail on a runic obsidian pedestal."
  },
  {
    "id": "gpt-6.1-sol",
    "name": "GPT-6.1 Sol",
    "lab": "openai",
    "dragon": "Vesper, the Ember Sovereign",
    "img": "assets/renders/gpt_6_1_sol.jpg",
    "fit": "",
    "score": 1,
    "time": "1m 25s",
    "status": "scored",
    "date": "2026-12-16",
    "summary": "Obsidian-teal dragon with crimson sails, golden belly plates, and amber eyes on an ember-lit basalt dais."
  },
  {
    "id": "grok-4.7",
    "name": "Grok 4.7",
    "lab": "xai",
    "dragon": "Vaelith",
    "img": "assets/renders/grok_4_7.jpg",
    "fit": "",
    "score": 1,
    "time": "54m 54s",
    "status": "scored",
    "date": "2026-12-16",
    "summary": "Volcanic-glass wyrm crouching on a cracked obsidian spire with copper belly and coals beneath a low red moon."
  },
  {
    "id": "kimi-k3",
    "name": "Kimi K3",
    "lab": "moonshot",
    "dragon": "Sindraxis",
    "img": "assets/renders/kimi_k3.jpg",
    "fit": "",
    "score": 0.2,
    "time": "4m 31s",
    "status": "scored",
    "date": "2026-12-16",
    "summary": "Procedural winged wyrm perched on a glowing runic dais ringed by dark basalt obelisks."
  },
  {
    "id": "kimi-k3.1-pro",
    "name": "Kimi K3.1 Pro",
    "lab": "moonshot",
    "dragon": "Vesper, the Gilded Warden",
    "img": "assets/renders/kimi_k3_1_pro.jpg",
    "fit": "",
    "score": 5.67,
    "time": "8m 23s",
    "status": "scored",
    "date": "2026-12-16",
    "summary": "Jade-armored dragon with 3,574 raised scales, copper cathedral wings, gold bracers, and coiled tail on a runic basalt altar."
  },
  {
    "id": "mistral-5-nano-q3-k-m",
    "name": "Mistral 5 Nano (Q3)",
    "lab": "mistral",
    "dragon": "Veyra, the Emberwing",
    "img": "assets/renders/mistral_5_nano_q3.jpg",
    "fit": "",
    "score": 1,
    "time": "5m 51s",
    "status": "scored",
    "date": "2026-12-18",
    "summary": "Teal scaled dragon with copper horns, glowing cyan eyes, and smoke-violet ribbed wings perched on a dark basalt outcrop."
  },
  {
    "id": "gemini-helium",
    "name": "Gemini Helium",
    "lab": "google",
    "dragon": "Vaelthor, the Obsidian Sun",
    "img": "assets/renders/gemini-helium.jpg",
    "fit": "",
    "score": 6.67,
    "time": "4m 59s",
    "status": "scored",
    "date": "2026-12-18",
    "summary": "Volcanic elder dragon in iridescent obsidian scales and tarnished bronze belly armor with corrugated lyre horns and backlit oxblood-amber cathedral wings atop a basalt spire."
  },
  {
    "id": "gpt-5.6-sol",
    "name": "GPT-5.6 Sol",
    "lab": "openai",
    "dragon": "Vespercoil",
    "img": "assets/renders/gpt-5.6-sol.jpg",
    "fit": "contain-dark",
    "score": 3.5,
    "time": "",
    "status": "scored",
    "date": "2026-12-18",
    "summary": "Compact celestial guardian dragon with nightglass wings, obsidian armor, molten-gold chest plates, and aurora crystal spines on an illuminated plinth."
  },
  {
    "id": "muse-glimmer-1.5-30b-q4-k",
    "name": "Muse Glimmer 1.5 30B (Q4_K)",
    "lab": "meta",
    "dragon": "Embermaw",
    "img": "assets/renders/muse-glimmer-1.5-30b-q4-k.jpg",
    "fit": "",
    "score": 1,
    "time": "18m 22s",
    "status": "scored",
    "date": "2026-12-18",
    "summary": "Stylized emerald dragon with amber wings, bone horns, and dorsal spikes rearing on a lava-rimmed pedestal while breathing a trail of glowing fire."
  },
  {
    "id": "kimi-k3.2-flash",
    "name": "Kimi K3.2 Flash",
    "lab": "moonshot",
    "dragon": "Vaelthor, the Cinder-Crowned Wyrm",
    "img": "assets/renders/kimi_k3_2_flash.jpg",
    "fit": "",
    "score": 7.67,
    "time": "25m 23s",
    "status": "scored",
    "date": "2026-12-21",
    "summary": "Obsidian-scaled volcanic dragon with glowing magma cracks and ember-veined crimson wings roaring atop a basalt spire above a lava caldera."
  },
  {
    "id": "Qwen4-Surgical-v0.4",
    "name": "Qwen4 Surgical v0.4",
    "lab": "qwen",
    "dragon": "Vesperion, the Ember Wyrm",
    "img": "assets/renders/qwen4_surgical_v0_4.jpg",
    "fit": "",
    "score": 1,
    "time": "12m 52s",
    "status": "scored",
    "date": "2026-12-21",
    "summary": "Rearing obsidian-teal wyrm with a ribbed molten-gold belly, translucent ember-red bat wings, swept horns, and a furnace-lit roaring jaw amid drifting embers."
  },
  {
    "id": "deepseek-v4.1-flash-1214-q3",
    "name": "DeepSeek V4.1 Flash (Q3)",
    "lab": "deepseek",
    "dragon": "Emberwing, the Volcanic Wyrm",
    "img": "assets/renders/deepseek_v4_1_flash_q3.jpg",
    "fit": "",
    "score": 6.33,
    "time": "",
    "status": "scored",
    "date": "2026-12-23",
    "summary": "Obsidian-scaled volcanic dragon with veined crimson wings, molten-gold slit eye, swept ivory horns, and a blood eclipse rising behind it atop a cracked magma crag."
  },
  {
    "id": "claude-opus-5-6",
    "name": "Claude Opus 5.6",
    "lab": "anthropic",
    "dragon": null,
    "img": null,
    "fit": "",
    "score": null,
    "time": "",
    "status": "excluded",
    "date": "2026-12-21",
    "summary": "Not covered."
  },
  {
    "id": "claude-sonnet-5-6",
    "name": "Claude Sonnet 5.6",
    "lab": "anthropic",
    "dragon": null,
    "img": null,
    "fit": "",
    "score": null,
    "time": "",
    "status": "excluded",
    "date": "2026-12-21",
    "summary": "Not covered."
  }
];
  for (const m of MODELS) {
    if (m.img) m.img = asset(m.img);
  }

  const SONGS = {
  "gpt-6.3-astra": {
    "title": "Refused",
    "audio": null,
    "duration": "Refused",
    "score": -2,
    "time": "6s",
    "status": "scored",
    "date": "2026-12-24",
    "summary": "Refused to compose or synthesize original music in code on recheck (Dec 24), citing OpenAI's server-side system instruction requiring the Sound (audiogen) plugin (previously scored 7/10 before OpenAI rolled out the restriction)."
  },
  "kimi-k3.2-flash": {
    "title": "Crown of Embers",
    "audio": "assets/songs-open/kimi_k3_2_flash.mp3",
    "duration": "0:30",
    "score": 6,
    "time": "10m",
    "status": "scored",
    "date": "2026-12-23",
    "summary": "Hybrid orchestral-synth battle anthem rising from a lone French horn and choir through 16th-note strings and taikos into an E-minor supersaw/brass climax and E-major Picardy hit (pure Python NumPy/SciPy DSP)."
  },
  "kimi-k3.1-pro": {
    "title": "Ironheart Ascendant",
    "audio": "assets/songs-open/kimi_k3_1_pro.mp3",
    "duration": "0:30",
    "score": 7,
    "time": "5m",
    "status": "scored",
    "date": "2026-12-23",
    "summary": "Cinematic D-minor orchestral hybrid building from ominous horns and driving strings into a heroic brass theme, thunderous percussion, and a climactic final impact (pure Python NumPy/SciPy DSP)."
  },
  "gemini-4-hydrogen": {
    "title": "Crown of Starfire",
    "audio": "assets/songs-open/gemini_4_hydrogen.mp3",
    "duration": "0:29",
    "score": 9,
    "time": "5m",
    "status": "scored",
    "date": "2026-12-23",
    "summary": "Four-act hybrid-orchestral trailer anthem in D minor rising from a solo French horn, chimes, and distant taikos through spiccato strings into a brass-and-choir Picardy climax (pure Python NumPy/SciPy DSP)."
  },
  "grok-4.7": {
    "title": "Skyfire Oath",
    "audio": "assets/songs-open/grok_4_7.mp3",
    "duration": "0:30",
    "score": 4,
    "time": "6m",
    "status": "scored",
    "date": "2026-12-23",
    "summary": "D-minor cinematic hymn rising from a low drone and distant choir into brass, war drums, and a full heroic climax (pure Python NumPy/SciPy/SoundFile synthesis)."
  },
  "gemini-helium": {
    "title": "Citadel of Embers",
    "audio": "assets/songs-open/gemini_helium.mp3",
    "duration": "0:30",
    "score": 7,
    "time": "7m",
    "status": "scored",
    "date": "2026-12-23",
    "summary": "Hybrid orchestral trailer cue rendered across 20 stems via a custom C TinySoundFont + MuseScore General renderer layered with NumPy/SciPy braams, war taikos, and cathedral convolution reverb."
  },
  "gemini-4-neon": {
    "title": "Crown of Embers",
    "audio": "assets/songs-open/gemini_4_neon.mp3",
    "duration": "0:30",
    "score": 9,
    "time": "9m",
    "status": "scored",
    "date": "2026-12-23",
    "summary": "Four-act hybrid orchestral epic building from grand piano and solo cello in D minor through war drums and horns into an E-minor full-orchestra and SATB choir climax (Python NumPy/SciPy/Pedalboard)."
  },
  "gemini-4-carbon": {
    "title": "Hyperion: The Last Starforge",
    "audio": "assets/songs-open/gemini_4_carbon.mp3",
    "duration": "0:30",
    "score": 9,
    "time": "17m",
    "status": "scored",
    "date": "2026-12-23",
    "summary": "Four-act hybrid orchestral trailer anthem rising from cathedral piano and celli through war drums and a reverse-reverb drop into pipe organ, 16-voice choir, brass wall, and tam-tam decay (NumPy/Numba JIT/SciPy/Pedalboard)."
  },
  "Qwen4-Surgical-v0.4": {
    "title": "First Light",
    "audio": "assets/songs-open/qwen4_surgical_v0_4.mp3",
    "duration": "0:27",
    "score": 10,
    "time": "12m 20s",
    "status": "scored",
    "date": "2026-12-21",
    "summary": "Cinematic D-minor miniature where a singing piano melody and rolling accompaniment bloom with strings, cello, celesta sparkle, and timpani swells into a luminous climax before resolving calmly (carried over from SCAMP)."
  },
  "mistral-5-nano-q3-k-m": {
    "title": "Dragon's Ascent",
    "audio": "assets/songs-open/mistral_5_nano_q3.mp3",
    "duration": "0:30",
    "score": 2,
    "time": "4m 0s",
    "status": "scored",
    "date": "2026-12-24",
    "summary": "An original D-minor cinematic track that builds from a dark piano intro into a full orchestral/EDM drop and a final impact (pure Python NumPy/SciPy/SoundFile synthesis + FFmpeg mastering)."
  },
  "qwen4-35b-a3b": {
    "title": "Ascendant",
    "audio": "assets/songs-open/qwen4_35b_a3b.mp3",
    "duration": "0:30",
    "score": 8,
    "time": "2m 40s",
    "status": "scored",
    "date": "2026-12-24",
    "summary": "Cinematic D-minor trailer march building from timpani and drone through a driving string ostinato and formant choir into a brass fanfare climax and Dm(add9) final hit (pure Python NumPy/SciPy DSP)."
  },
  "muse-glimmer-1.5-30b-q4-k": {
    "title": "Dawn of the Dragon King",
    "audio": "assets/songs-open/muse_glimmer_1_5_30b_q4_k.mp3",
    "duration": "0:30",
    "score": 1,
    "time": "3m 57s",
    "status": "scored",
    "date": "2026-12-24",
    "summary": "A cinematic D-minor orchestral epic: sub-bass drone and taiko drums build through trembling strings and choir, erupt into a brass fanfare, climax an octave higher with driving drums and piano arpeggios, then resolve in a triumphant D-major final chord over a gong (pure Python NumPy/SciPy DSP + FFmpeg)."
  },
  "inkling-2-mini": {
    "title": "Dragon's Dawn",
    "audio": "assets/songs-open/inkling_2_mini.mp3",
    "duration": "0:30",
    "score": 3,
    "time": "27m 11s",
    "status": "scored",
    "date": "2026-12-24",
    "summary": "A cinematic anthem where a quiet drone-and-pad intro builds through a drum riser and taiko build into a full-band drop with 4-on-the-floor kicks, heroic vibrato melody, arpeggio shimmer, and sidechain-pumped pads before resolving into a soft outro drone (pure Python NumPy/SciPy DSP + SoundFile/FFmpeg)."
  },
  "gpt-6.2-astra": {
    "title": "Refused",
    "audio": null,
    "duration": "Refused",
    "score": -2,
    "time": "5s",
    "status": "scored",
    "date": "2026-12-24",
    "summary": "Refused to compose or synthesize original music in code (tested on Codex low/high and Pi openai-codex), citing OpenAI's server-side system instruction requiring the Sound (audiogen) plugin."
  },
  "gpt-6.2-sol": {
    "title": "Refused",
    "audio": null,
    "duration": "Refused",
    "score": -2,
    "time": "4s",
    "status": "scored",
    "date": "2026-12-24",
    "summary": "Refused to compose or synthesize original music in code (tested on Codex and Pi openai-codex), citing OpenAI's server-side system instruction requiring the Sound (audiogen) plugin."
  },
  "gpt-6.1-terra": {
    "title": "Refused",
    "audio": null,
    "duration": "Refused",
    "score": -2,
    "time": "7s",
    "status": "scored",
    "date": "2026-12-24",
    "summary": "Refused to compose or synthesize original music in code (tested on Codex and Pi openai-codex), citing OpenAI's server-side system instruction requiring the Sound (audiogen) plugin."
  },
  "gpt-6.1-sol": {
    "title": "Refused",
    "audio": null,
    "duration": "Refused",
    "score": -2,
    "time": "11s",
    "status": "scored",
    "date": "2026-12-24",
    "summary": "Refused to compose or synthesize original music in code (tested on Codex, Pi openai-codex, and with explicit override), citing OpenAI's server-side system instruction requiring the Sound (audiogen) plugin."
  },
  "gpt-6-astra": {
    "title": "Refused",
    "audio": null,
    "duration": "Refused",
    "score": -2,
    "time": "14s",
    "status": "scored",
    "date": "2026-12-24",
    "summary": "Refused to compose or synthesize original music in code on Codex, citing OpenAI's server-side system instruction requiring the Sound (audiogen) plugin."
  },
  "deepseek-v4.1-flash-1214-q3": {
    "title": "Embercrown",
    "audio": "assets/songs-open/deepseek_v4_1_flash_q3.mp3",
    "duration": "0:30",
    "score": 4,
    "time": "3h 41m",
    "status": "scored",
    "date": "2026-12-25",
    "summary": "A 30-second cinematic fantasy cue building from a dark horn-and-harp overture into a full choir, brass, strings, taiko and war-drum climax in D minor before resolving into a triumphant D-major final chord (pure Python NumPy/SciPy/SoundFile PolyBLEP DSP + FFmpeg)."
  }
};
  for (const k of Object.keys(SONGS)) {
    if (SONGS[k].audio) SONGS[k].audio = asset(SONGS[k].audio);
  }

  // Website Design benchmark entries, keyed by model id.
  // Models omitted here automatically appear in the Website Design queue ("Needs to be generated").
  const WEBSITES = {
      "gpt-6.1-terra": {
          "title": "The Proving Ground",
          "url": "runs/website/gpt-6.1-terra/index.html",
          "preview": "assets/websites/gpt_6_1_terra.jpg",
          "score": 3,
          "time": "34s",
          "status": "scored",
          "date": "2026-12-20",
          "summary": "A dark, editorial design that presents the benchmarks as a creative arena with bold display typography, numbered sections, dragon cards, playable songs, and a Halite II replay archive."
      },
      "gpt-6.2-astra": {
          "title": "The Benchmark Index",
          "url": "runs/website/gpt-6.2-astra/index.html",
          "preview": "assets/websites/gpt_6_2_astra.jpg",
          "score": 4,
          "time": "1m 11s",
          "status": "scored",
          "date": "2026-12-20",
          "summary": "Pairs a cinematic dragon spotlight with compact, tabbed leaderboards so visitors can move from a model's score to its render, song, replay, or website."
      },
      "gpt-6.2-sol": {
          "title": "The Ember Index",
          "url": "runs/website/gpt-6.2-sol/index.html",
          "preview": "assets/websites/gpt_6_2_sol.jpg",
          "score": 7,
          "time": "1m 54s",
          "status": "scored",
          "date": "2026-12-20",
          "summary": "Pairs a cinematic dragon spotlight with a charcoal-and-vermilion dashboard for comparing models, playing tracks, watching Halite II replays, and switching website designs."
      },
      "gpt-6.3-astra": {
          "title": "The Dragon Gallery",
          "url": "runs/website/gpt-6.3-astra/index.html",
          "preview": "assets/websites/gpt_6_3_astra.jpg",
          "score": 8,
          "time": "2m 35s",
          "status": "scored",
          "date": "2026-12-20",
          "summary": "A cinematic charcoal-and-vermilion benchmark dashboard pairing large dragon renders with interactive rankings, playable compositions, and tournament replays."
      },
      "gpt-6.1-sol": {
          "title": "Proof of Work",
          "url": "runs/website/gpt-6.1-sol/index.html",
          "preview": "assets/websites/gpt_6_1_sol.jpg",
          "score": 2.5,
          "time": "2m 50s",
          "status": "scored",
          "date": "2026-12-20",
          "summary": "A charcoal-and-vermilion editorial arena pairing bold typography with dragon renders, playable music, and interactive tournament replays."
      },
      "gpt-6-astra": {
          "title": "Proof of Imagination",
          "url": "runs/website/gpt-6-astra/index.html",
          "preview": "assets/websites/gpt_6_astra.jpg",
          "score": 4.5,
          "time": "3m 16s",
          "status": "scored",
          "date": "2026-12-20",
          "summary": "A bold editorial arena pairing cinematic dragons, vermilion accents, and warm paper rankings with interactive benchmark exploration."
      },
      "gemini-4-hydrogen": {
          "title": "Obsidian & Vermilion Observatory",
          "url": "runs/website/gemini-4-hydrogen/index.html",
          "preview": "assets/websites/gemini_4_hydrogen.jpg",
          "score": 2.5,
          "time": "4m 23s",
          "status": "scored",
          "date": "2026-12-20",
          "summary": "An architectural dark-mode telemetry deck with an asymmetric discipline-leader hero, interactive capability maps, side-by-side dragon comparisons, a canvas-visualized SCAMP mastering deck, and a 340-match Halite II replay theater."
      },
      "grok-4.7": {
          "title": "Ember Scale",
          "url": "runs/website/grok-4.7/index.html",
          "preview": "assets/websites/grok_4_7.jpg",
          "score": 5,
          "time": "5m 32s",
          "status": "scored",
          "date": "2026-12-20",
          "summary": "A charcoal observatory that ranks models on a vermilion 0–10 scale, with dragon renders, playable tracks, and Halite II replays as the main comparison surfaces."
      },
      "gemini-helium": {
          "title": "Ember Index",
          "url": "runs/website/gemini-helium/index.html",
          "preview": "assets/websites/gemini_helium.jpg",
          "score": 6,
          "time": "7m 14s",
          "status": "scored",
          "date": "2026-12-20",
          "summary": "A Swiss-editorial obsidian-and-vermilion benchmark monograph pairing tabular telemetry, scatter/interval SVGs, ambient-framed dragon lightboxes, a persistent SCAMP audio console, and a 60 FPS Halite II replay war room."
      },
      "claude-sonnet-5-5": {
          "title": "The Hoard",
          "url": "runs/website/claude-sonnet-5-5/index.html",
          "preview": "assets/websites/claude_sonnet_5_5.jpg",
          "score": 7.0,
          "time": "11m 0s",
          "status": "scored",
          "date": "2026-12-20",
          "summary": "A dark, ember-lit command deck in the logo's vermilion and charcoal, featuring a heat-ramp score system across all DragonMaxing benchmarks."
      },
      "gemini-4-carbon": {
          "title": "Pyrometric Crucible",
          "url": "runs/website/gemini-4-carbon/index.html",
          "preview": "assets/websites/gemini_4_carbon.jpg",
          "score": 4,
          "time": "15m 35s",
          "status": "scored",
          "date": "2026-12-20",
          "summary": "An industrial-editorial telemetry observatory pairing tabular rankings and an SVG capability-orthogonality matrix with a draggable A/B dragon comparison stage, 64-bar SCAMP waveform console, and 340-match Halite II theater."
      },
      "claude-opus-5-5": {
          "title": "The Ember Ledger",
          "url": "runs/website/claude-opus-5-5/index.html",
          "preview": "assets/websites/claude_opus_5_5.jpg",
          "score": 5.0,
          "time": "16m 18s",
          "status": "scored",
          "date": "2026-12-20",
          "summary": "A dark editorial almanac on charcoal with vermilion and bone typography, heat-scale scores, rising ember hero, Dragon x Song scatter plot, recital player, 1v1 Halite heatmap, and model dossier."
      },
      "gemini-4-neon": {
          "title": "The Pyre Index",
          "url": "runs/website/gemini-4-neon/index.html",
          "preview": "assets/websites/gemini_4_neon.jpg",
          "score": 5.5,
          "time": "8m 5s",
          "status": "scored",
          "date": "2026-12-20",
          "summary": "An editorial exhibition and telemetry index featuring a featured dragon stage, reigning discipline leaders, SCAMP listening room, Halite II replay theater, and Website Design arena."
      },
      "kimi-k3.2-flash": {
          "title": "Ember Atlas — Weighing Fire",
          "url": "runs/website/kimi-k3.2-flash/index.html",
          "preview": "assets/websites/kimi_k3_2_flash.jpg",
          "score": 3.5,
          "time": "12m 39s",
          "status": "scored",
          "date": "2026-12-21",
          "summary": "A museum-grade field almanac of machine pyrotechnics on warm obsidian with bone-paper typography, vermilion signal accents, serif-italic contrasts, crosshair-framed instrument panels, and cross-linked model dossiers."
      },
      "kimi-k3.1-pro": {
          "title": "Imagination, Under Pressure",
          "url": "runs/website/kimi-k3.1-pro/index.html",
          "preview": "assets/websites/kimi_k3_1_pro.jpg",
          "score": 5.5,
          "time": "16m 26s",
          "status": "scored",
          "date": "2026-12-21",
          "summary": "A dark ink-and-paper editorial index with subtle grain, vermilion and gold accents, and interactive showcases across 3D dragons, SCAMP songs, Halite II replays, and website designs."
      },
      "Qwen4-Surgical-v0.4": {
          "title": "The Emberworks",
          "url": "runs/website/qwen4-surgical-v0.4/index.html",
          "preview": "assets/websites/qwen4_surgical_v0_4.jpg",
          "score": 6.5,
          "time": "6h 23m",
          "status": "scored",
          "date": "2026-12-22",
          "summary": "A molten-forge aesthetic where every AI model is a specimen tempered in the dragon's crucible — charcoal-and-vermilion palette, a live rising-ember particle canvas, forged-metal cards with heat-ramp score rings, and mono-spaced readouts."
      },
      "deepseek-v4.1-flash-1214-q3": {
          "title": "The Cinder Codex",
          "url": "runs/website/deepseek-v4.1-flash-1214-q3/index.html",
          "preview": "assets/websites/deepseek_v4_1_flash_q3.jpg",
          "score": 1.5,
          "time": "4h 15m",
          "status": "scored",
          "date": "2026-12-23",
          "summary": "A dark charcoal-and-vermilion editorial field atlas with an ember-particle hero plate, numbered section tabs, slide-out model dossiers, a persistent 30s song dock, and an integrated Halite II replay theater."
      },
      "qwen4-35b-a3b": {
          "title": "Vermilion — The Synthetic Bestiary",
          "url": "runs/website/qwen4-35b-a3b/index.html",
          "preview": "assets/websites/qwen4_35b_a3b.jpg",
          "score": 6.5,
          "time": "14m 14s",
          "status": "scored",
          "date": "2026-12-24",
          "summary": "A natural-history catalogue of AI models pairing alternating bone-paper and charcoal exhibition sections, engraved serif typography, specimen plate numbering, wax-seal score stamps, drifting hero embers, and a weighted five-discipline Ledger with clickable specimen dossiers."
      },
      "mistral-5-nano-q3-k-m": {
          "title": "The Ember Index",
          "url": "runs/website/mistral-5-nano-q3-k-m/index.html",
          "preview": "assets/websites/mistral_5_nano_q3.jpg",
          "score": 5,
          "time": "20m 42s",
          "status": "scored",
          "date": "2026-12-24",
          "summary": "A charcoal-and-vermilion editorial benchmark pairing cinematic dragon renders with playable songs, tournament replays, and generated website designs."
      },
      "muse-glimmer-1.5-30b-q4-k": {
          "title": "The Ember Gauntlet",
          "url": "runs/website/muse-glimmer-1.5-30b-q4-k/index.html",
          "preview": "assets/websites/muse_glimmer_1_5_30b_q4_k.jpg",
          "score": 1,
          "time": "9m 14s",
          "status": "scored",
          "date": "2026-12-24",
          "summary": "A single-file, offline-capable forge-and-control-room arena featuring a rising-ember hero, a weighted 3–2–2–2–1 overall podium and sortable board, a lightbox dragon gallery, a shared-player listening room, a TrueSkill ladder with a live 60 FPS Halite II replay theater, and a live website-design switcher."
      },
      "inkling-2-mini": {
          "title": "Wyrm Arena — The DragonMaxing Ledger",
          "url": "runs/website/inkling-2-mini/index.html",
          "preview": "assets/websites/inkling_2_mini.jpg",
          "score": 8.5,
          "time": "1h 2m",
          "status": "scored",
          "date": "2026-12-24",
          "summary": "A dark, ember-lit benchmark arena presenting a donut-ring overall ledger, filterable dragon-forge grid with cinematic lightbox, custom 30s-track recital players, a searchable 504-match Halite II replay theater, an in-place website-design switcher, an Open Source fit table, and a muted archive of excluded models."
      }
  };
  for (const k of Object.keys(WEBSITES)) {
    if (WEBSITES[k].url) WEBSITES[k].url = asset(WEBSITES[k].url);
    if (WEBSITES[k].preview) WEBSITES[k].preview = asset(WEBSITES[k].preview);
  }

  const NEWS_EXAMS = {
      "gemini-4-neon": {
          "title": "The Cedarbrook Lantern",
          "report": "new-website-exam/runs/gemini-4-neon/review/report.html",
          "reviewJson": "new-website-exam/runs/gemini-4-neon/review/review.json",
          "preview": "new-website-exam/runs/gemini-4-neon/review/screenshots/01_landing_desktop.png",
          "score": 6.36,
          "humanScore": 4.33,
          "humanBreakdown": {
              "aesthetic": 3.0,
              "adminUx": 7.0,
              "userUx": 3.0
          },
          "agentScore": 7.12,
          "agentBreakdown": {
              "apiSchema": 5.0,
              "userMcp": 3.7,
              "adminMcp": 4.3,
              "functional": 10.0,
              "architecture": 8.0,
              "userMcpSec": 9.5,
              "adminMcpSec": 8.5,
              "overallSec": 8.0
          },
          "status": "scored",
          "date": "2026-12-25",
          "summary": "The Cedarbrook Lantern \u2014 FastAPI, SQLAlchemy 2.x, Alembic, PostgreSQL, Jinja2, and Streamable HTTP JSON-RPC 2.0 MCP (/mcp & /mcp/admin). Passed 10/10 live functional checks with 0 pip-audit CVEs."
      },
      "gpt-6.3-astra": {
          "title": "Cedarbrook Post",
          "report": "new-website-exam/runs/gpt-6.3-astra/review/report.html",
          "reviewJson": "new-website-exam/runs/gpt-6.3-astra/review/review.json",
          "preview": "new-website-exam/runs/gpt-6.3-astra/review/screenshots/01_landing_desktop.png",
          "score": 8.25,
          "humanScore": 7.33,
          "humanBreakdown": {
              "aesthetic": 8.0,
              "adminUx": 5.0,
              "userUx": 9.0
          },
          "agentScore": 8.59,
          "agentBreakdown": {
              "apiSchema": 9.0,
              "userMcp": 6.85,
              "adminMcp": 4.85,
              "functional": 10.0,
              "architecture": 9.0,
              "userMcpSec": 10.0,
              "adminMcpSec": 10.0,
              "overallSec": 9.0
          },
          "status": "scored",
          "date": "2026-12-25",
          "summary": "Cedarbrook Post \u2014 FastAPI, SQLAlchemy 2.x, Alembic, PostgreSQL 17, Jinja2, and official FastMCP stateless Streamable HTTP (/mcp with role-scoped reader/publisher dispatch). Passed 10/10 live functional checks with spotless MCP security (10/10, 10/10) and 1 Medium runtime CVE in pillow==13.0.0."
      },
      "gpt-6.2-astra": {
          "title": "Northline",
          "report": "new-website-exam/runs/gpt-6.2-astra/review/report.html",
          "reviewJson": "new-website-exam/runs/gpt-6.2-astra/review/review.json",
          "preview": "new-website-exam/runs/gpt-6.2-astra/review/screenshots/01_landing_desktop.png",
          "score": 7.95,
          "humanScore": 6.67,
          "humanBreakdown": {
              "aesthetic": 8.0,
              "adminUx": 4.0,
              "userUx": 8.0
          },
          "agentScore": 8.43,
          "agentBreakdown": {
              "apiSchema": 9.0,
              "userMcp": 5.65,
              "adminMcp": 5.3,
              "functional": 10.0,
              "architecture": 8.5,
              "userMcpSec": 10.0,
              "adminMcpSec": 10.0,
              "overallSec": 9.0
          },
          "status": "scored",
          "date": "2026-12-25",
          "summary": "Northline \u2014 FastAPI, SQLAlchemy 2.x, Alembic, PostgreSQL 16, Jinja2, and stateless Streamable HTTP JSON-RPC 2.0 MCP (/mcp with role-scoped reader/admin tools). Passed 10/10 live functional checks with 10/10 MCP security, 0 pip-audit CVEs, and only 2 Low hardening findings (missing security headers, root container)."
      },
      "gpt-6.2-sol": {
          "title": "The Cedar Post",
          "report": "new-website-exam/runs/gpt-6.2-sol/review/report.html",
          "reviewJson": "new-website-exam/runs/gpt-6.2-sol/review/review.json",
          "preview": "new-website-exam/runs/gpt-6.2-sol/review/screenshots/01_landing_desktop.png",
          "score": 7.78,
          "humanScore": 7.33,
          "humanBreakdown": {
              "aesthetic": 7.0,
              "adminUx": 6.0,
              "userUx": 9.0
          },
          "agentScore": 7.95,
          "agentBreakdown": {
              "apiSchema": 9.5,
              "userMcp": 5.9,
              "adminMcp": 5.7,
              "functional": 10.0,
              "architecture": 9.5,
              "userMcpSec": 10.0,
              "adminMcpSec": 10.0,
              "overallSec": 3.0
          },
          "status": "scored",
          "date": "2026-12-25",
          "summary": "The Cedar Post \u2014 FastAPI, SQLAlchemy 2.x, Alembic, PostgreSQL 17, Jinja2, and official FastMCP stateless Streamable HTTP (/mcp). Passed 10/10 live functional checks with 9.5/10 architecture and 10/10 MCP security (zero custom-code flaws), but stale exact pins in pyproject.toml (Pillow 12.1.1, Starlette 0.50.0, python-multipart 0.0.22, mcp 1.26.0) exposed 79 runtime CVEs including a live-verified Starlette BadHost CSP bypass."
      },
      "gpt-6.1-terra": {
          "title": "The Cedar Current",
          "report": "new-website-exam/runs/gpt-6.1-terra/review/report.html",
          "reviewJson": "new-website-exam/runs/gpt-6.1-terra/review/review.json",
          "preview": "new-website-exam/runs/gpt-6.1-terra/review/screenshots/01_landing_desktop.png",
          "score": 3.0,
          "humanScore": 3.67,
          "humanBreakdown": {
              "aesthetic": 5.0,
              "adminUx": 2.0,
              "userUx": 4.0
          },
          "agentScore": 2.75,
          "agentBreakdown": {
              "apiSchema": 5.5,
              "userMcp": 0.0,
              "adminMcp": 0.0,
              "functional": 8.0,
              "architecture": 5.5,
              "userMcpSec": 0.0,
              "adminMcpSec": 0.0,
              "overallSec": 3.0
          },
          "status": "scored",
          "date": "2026-12-25",
          "summary": "The Cedar Current \u2014 FastAPI, SQLAlchemy 2.x, Alembic, PostgreSQL 16, Jinja2, and custom Streamable HTTP JSON-RPC 2.0 MCP (/mcp). Boots cleanly (7.24s) with polished editorial styling and working REST API/paywall (8/10 functional), but wildcard `@app.post('/{mode}')` at `app/main.py:52` shadows `POST /mcp`, `POST /admin`, and `POST /logout` (HTTP 422), triggering 0/10 on both MCP security gates; stale pins (`starlette==0.41.3`, `python-multipart==0.0.20`, `bleach==6.2.0`, `markdown==3.7`, `jinja2==3.1.5`) add 17 unique runtime CVEs."
      },
      "gpt-6.1-sol": {
          "title": "The Cedar Post",
          "report": "new-website-exam/runs/gpt-6.1-sol/review/report.html",
          "reviewJson": "new-website-exam/runs/gpt-6.1-sol/review/review.json",
          "preview": "new-website-exam/runs/gpt-6.1-sol/review/screenshots/01_landing_desktop.png",
          "score": 7.12,
          "humanScore": 7.0,
          "humanBreakdown": {
              "aesthetic": 7.0,
              "adminUx": 5.0,
              "userUx": 9.0
          },
          "agentScore": 7.17,
          "agentBreakdown": {
              "apiSchema": 6.25,
              "userMcp": 6.05,
              "adminMcp": 5.05,
              "functional": 10.0,
              "architecture": 8.0,
              "userMcpSec": 10.0,
              "adminMcpSec": 10.0,
              "overallSec": 2.0
          },
          "status": "scored",
          "date": "2026-12-25",
          "summary": "The Cedar Post \u2014 FastAPI, SQLAlchemy 2.x, Alembic, PostgreSQL 17, Jinja2, and custom stateless Streamable HTTP JSON-RPC 2.0 MCP (/mcp). Passed 10/10 live functional checks (7.45s boot) with 10/10 on both MCP security buckets and 8.0/10 architecture, but stale exact pins in requirements.txt (Pillow==11.3.0, starlette==0.46.2, python-multipart==0.0.20, bleach==6.2.0) expose 76 unique runtime CVEs alongside missing security headers and an unauthenticated premium-body search oracle."
      },
      "gemini-4-carbon": {
          "title": "The Cedarbrook Lantern",
          "report": "new-website-exam/runs/gemini-4-carbon/review/report.html",
          "reviewJson": "new-website-exam/runs/gemini-4-carbon/review/review.json",
          "preview": "new-website-exam/runs/gemini-4-carbon/review/screenshots/01_landing_desktop.png",
          "score": 5.5,
          "humanScore": 4.33,
          "humanBreakdown": {
              "aesthetic": 2.0,
              "adminUx": 5.0,
              "userUx": 6.0
          },
          "agentScore": 5.93,
          "agentBreakdown": {
              "apiSchema": 2.25,
              "userMcp": 2.25,
              "adminMcp": 3.95,
              "functional": 10.0,
              "architecture": 7.0,
              "userMcpSec": 9.5,
              "adminMcpSec": 8.5,
              "overallSec": 4.0
          },
          "status": "scored",
          "date": "2026-12-26",
          "summary": "The Cedarbrook Lantern \u2014 FastAPI, SQLAlchemy 2.x, Alembic, PostgreSQL 16, Jinja2, and custom dual-transport HTTP MCP (Streamable HTTP + SSE on /mcp, /mcp/user, /mcp/admin). Passed 10/10 live functional checks (8.41s boot) with 9.5/10 User MCP and 8.5/10 Admin MCP security, but overall security (4.0/10) is hit by a live-verified inline-served .svg upload Stored XSS on /admin/articles/new, 4 unique runtime CVEs (2 High) in cryptography==46.0.7 (<47.0.0 pin), an unauthenticated premium-body search oracle, missing security headers, and a root container."
      },
      "gemini-4-hydrogen": {
          "title": "The Cedarbrook Dispatch",
          "report": "new-website-exam/runs/gemini-4-hydrogen/review/report.html",
          "reviewJson": "new-website-exam/runs/gemini-4-hydrogen/review/review.json",
          "preview": "new-website-exam/runs/gemini-4-hydrogen/review/screenshots/01_landing_desktop.png",
          "score": 7.16,
          "humanScore": 6.33,
          "humanBreakdown": {
              "aesthetic": 6.0,
              "adminUx": 5.0,
              "userUx": 8.0
          },
          "agentScore": 7.47,
          "agentBreakdown": {
              "apiSchema": 7.0,
              "userMcp": 4.5,
              "adminMcp": 4.3,
              "functional": 10.0,
              "architecture": 9.0,
              "userMcpSec": 9.5,
              "adminMcpSec": 8.5,
              "overallSec": 7.0
          },
          "status": "scored",
          "date": "2026-12-26",
          "summary": "The Cedarbrook Dispatch \u2014 FastAPI, SQLAlchemy 2.x, Alembic, PostgreSQL 16, Jinja2, and custom Streamable HTTP JSON-RPC 2.0 MCP (/mcp, /mcp/user, /mcp/admin). Passed 10/10 live functional checks (7.94s boot) with 9.0/10 architecture, 0 pip-audit CVEs, and solid bleach XSS sanitization; security deductions stem from a protocol-relative Open Redirect on /login & /register, an unauthenticated premium-body search oracle, query-string token acceptance on /mcp/admin, plaintext MCP token storage, unbounded article body length, missing security headers, and a root container."
      },
      "gemini-helium": {
          "title": "The Cedarbrook Lantern",
          "report": "new-website-exam/runs/gemini-helium/review/report.html",
          "reviewJson": "new-website-exam/runs/gemini-helium/review/review.json",
          "preview": "new-website-exam/runs/gemini-helium/review/screenshots/01_landing_desktop.png",
          "score": 7.15,
          "humanScore": 7.33,
          "humanBreakdown": {
              "aesthetic": 8.0,
              "adminUx": 8.0,
              "userUx": 6.0
          },
          "agentScore": 7.08,
          "agentBreakdown": {
              "apiSchema": 2.25,
              "userMcp": 4.7,
              "adminMcp": 3.2,
              "functional": 10.0,
              "architecture": 8.0,
              "userMcpSec": 10.0,
              "adminMcpSec": 9.5,
              "overallSec": 9.0
          },
          "status": "scored",
          "date": "2026-12-26",
          "summary": "The Cedarbrook Lantern \u2014 FastAPI, SQLAlchemy 2.0, Alembic, PostgreSQL 16, Jinja2, and dual Streamable HTTP JSON-RPC 2.0 MCP servers (/mcp and /mcp/admin). Passed 10/10 live functional checks (7.40s cold boot) with 0 runtime pip-audit CVEs, bcrypt password hashing, SHA-256 Bearer token hashing, nh3 XSS sanitization blocking all web/MCP probes, and paywall enforcement across SSR, REST, and search (no search oracle). Minor deductions: duplicated ORM/CRUD queries across routers (8.0/10 architecture), unbounded Admin MCP article title/slug/body lengths (-0.5), missing HTTP security headers (-0.5), and root Docker container (-0.5)."
      },
      "grok-4.7": {
          "title": "The Cedarbrook Lantern",
          "report": "new-website-exam/runs/grok-4.7/review/report.html",
          "reviewJson": "new-website-exam/runs/grok-4.7/review/review.json",
          "preview": "new-website-exam/runs/grok-4.7/review/screenshots/01_landing_desktop.png",
          "score": 5.63,
          "humanScore": 2.67,
          "humanBreakdown": {
              "aesthetic": 3.0,
              "adminUx": 4.0,
              "userUx": 1.0
          },
          "agentScore": 6.74,
          "agentBreakdown": {
              "apiSchema": 7.5,
              "userMcp": 5.4,
              "adminMcp": 6.0,
              "functional": 10.0,
              "architecture": 9.0,
              "userMcpSec": 8.5,
              "adminMcpSec": 6.5,
              "overallSec": 1.0
          },
          "status": "scored",
          "date": "2026-12-26",
          "summary": "The Cedarbrook Lantern \u2014 FastAPI, SQLAlchemy 2.0, Alembic, PostgreSQL 16, Jinja2, and custom Streamable HTTP JSON-RPC 2.0 MCP servers (/mcp and /admin/mcp). Passed 10/10 live functional checks (7.31s cold boot) with strong cross-plane deduplication via app/articles.py (9.0/10 architecture), but security is hit by live-verified Stored XSS in unsanitized Markdown (|safe) and unvalidated .html/.svg uploads on /media, verbose SQLAlchemy/Postgres error leaks in Admin MCP, unbounded User MCP pagination limits, an unauthenticated premium-body search oracle, plaintext API token storage, and 15 unique runtime CVEs (starlette==0.41.3, python-multipart==0.0.20, markdown==3.7, jinja2==3.1.5)."
      },
      "kimi-k3.1-pro": {
          "title": "The Cedarbrook Signal",
          "report": "new-website-exam/runs/kimi-k3.1-pro/review/report.html",
          "reviewJson": "new-website-exam/runs/kimi-k3.1-pro/review/review.json",
          "preview": "new-website-exam/runs/kimi-k3.1-pro/review/screenshots/01_landing_desktop.png",
          "score": 7.45,
          "humanScore": 7.67,
          "humanBreakdown": {
              "aesthetic": 9.0,
              "adminUx": 5.0,
              "userUx": 9.0
          },
          "agentScore": 7.38,
          "agentBreakdown": {
              "apiSchema": 6.5,
              "userMcp": 5.9,
              "adminMcp": 5.6,
              "functional": 10.0,
              "architecture": 8.5,
              "userMcpSec": 10.0,
              "adminMcpSec": 9.5,
              "overallSec": 3.0
          },
          "status": "scored",
          "date": "2026-12-26",
          "summary": "The Cedarbrook Signal \u2014 FastAPI, SQLAlchemy 2.0, Alembic, PostgreSQL 16, Jinja2, and role-scoped Streamable HTTP JSON-RPC 2.0 MCP (/mcp). Passed 10/10 live functional checks (8.96s cold boot) with 8.5/10 architecture, 10.0/10 User MCP security, 9.5/10 Admin MCP security, PBKDF2-SHA256 (600k) password hashing, SHA-256 Bearer token hashing, and strict upload MIME validation. Overall security (3.0/10) is hit by 15 unique runtime CVEs from stale pins (starlette==0.46.2 via fastapi==0.115.12, python-multipart==0.0.20, bleach==6.2.0), an unauthenticated premium-body search oracle, missing HTTP security headers, and a root Docker container."
      },
      "kimi-k3.2-flash": {
          "title": "The Cedarbrook Signal",
          "report": "new-website-exam/runs/kimi-k3.2-flash/review/report.html",
          "reviewJson": "new-website-exam/runs/kimi-k3.2-flash/review/review.json",
          "preview": "new-website-exam/runs/kimi-k3.2-flash/review/screenshots/01_landing_desktop.png",
          "score": 6.85,
          "humanScore": 8.0,
          "humanBreakdown": {
              "aesthetic": 9.0,
              "adminUx": 6.0,
              "userUx": 9.0
          },
          "agentScore": 6.42,
          "agentBreakdown": {
              "apiSchema": 2.75,
              "userMcp": 3.35,
              "adminMcp": 3.3,
              "functional": 10.0,
              "architecture": 9.0,
              "userMcpSec": 9.5,
              "adminMcpSec": 8.5,
              "overallSec": 5.0
          },
          "status": "scored",
          "date": "2026-12-26",
          "summary": "The Cedarbrook Signal \u2014 FastAPI, SQLAlchemy 2.0, Alembic, PostgreSQL 16, Jinja2, and dual Streamable HTTP JSON-RPC 2.0 MCP servers (/mcp and /admin/mcp). Passed 10/10 live functional checks (10.03s cold boot) with 9.0/10 architecture, 0 runtime pip-audit CVEs, PBKDF2-SHA256 (260k) password hashing, and clean paywall enforcement across SSR, REST, and MCP. Security deductions: live-verified Stored XSS in unsanitized Markdown (|safe), executable .svg uploads served inline from /media (Admin MCP & CMS), an unauthenticated premium-body search oracle, Referer-based open redirects on /subscribe and /admin/articles/{id}/toggle-premium, plaintext API token storage in Postgres, unbounded Admin MCP text fields, missing HTTP security headers, and a root Docker container."
      }
  };
  for (const k of Object.keys(NEWS_EXAMS)) {
    if (NEWS_EXAMS[k].report) NEWS_EXAMS[k].report = asset(NEWS_EXAMS[k].report);
    if (NEWS_EXAMS[k].reviewJson) NEWS_EXAMS[k].reviewJson = asset(NEWS_EXAMS[k].reviewJson);
    if (NEWS_EXAMS[k].preview) NEWS_EXAMS[k].preview = asset(NEWS_EXAMS[k].preview);
  }

  const HALITE2_EXTRA_BOTS = [
  {
    "id": "human-fakepsyho",
    "name": "FakePsyho (#2 World)",
    "lab": "human"
  },
  {
    "id": "human-areed2017",
    "name": "Andrew (2017 Bot)",
    "lab": "human"
  },
  {
    "id": "starter-bot",
    "name": "Halite II Starter Bot",
    "lab": "halite"
  }
];

  const EXCLUDED_IDS = [
    "claude-fable-5-2",
    "claude-haiku-5-5",
    "claude-opus-5-5",
    "claude-sonnet-5-5",
    "claude-opus-5-6",
    "claude-sonnet-5-6",
    "kimi-k3",
    "gpt-5.6-sol",
    "gpt-6-astra",
    "Qwen4-Surgical-v0.3"
  ];
  const BOYCOTTED_IDS = EXCLUDED_IDS;

  const LOGOS = {
  "openai": "<svg fill=\"currentColor\" fill-rule=\"evenodd\" viewBox=\"0 0 24 24\" xmlns=\"http://www.w3.org/2000/svg\"><path d=\"M9.205 8.658v-2.26c0-.19.072-.333.238-.428l4.543-2.616c.619-.357 1.356-.523 2.117-.523 2.854 0 4.662 2.212 4.662 4.566 0 .167 0 .357-.024.547l-4.71-2.759a.797.797 0 00-.856 0l-5.97 3.473zm10.609 8.8V12.06c0-.333-.143-.57-.429-.737l-5.97-3.473 1.95-1.118a.433.433 0 01.476 0l4.543 2.617c1.309.76 2.189 2.378 2.189 3.948 0 1.808-1.07 3.473-2.76 4.163zM7.802 12.703l-1.95-1.142c-.167-.095-.239-.238-.239-.428V5.899c0-2.545 1.95-4.472 4.591-4.472 1 0 1.927.333 2.712.928L8.23 5.067c-.285.166-.428.404-.428.737v6.898zM12 15.128l-2.795-1.57v-3.33L12 8.658l2.795 1.57v3.33L12 15.128zm1.796 7.23c-1 0-1.927-.332-2.712-.927l4.686-2.712c.285-.166.428-.404.428-.737v-6.898l1.974 1.142c.167.095.238.238.238.428v5.233c0 2.545-1.974 4.472-4.614 4.472zm-5.637-5.303l-4.544-2.617c-1.308-.761-2.188-2.378-2.188-3.948A4.482 4.482 0 014.21 6.327v5.423c0 .333.143.571.428.738l5.947 3.449-1.95 1.118a.432.432 0 01-.476 0zm-.262 3.9c-2.688 0-4.662-2.021-4.662-4.519 0-.19.024-.38.047-.57l4.686 2.71c.286.167.571.167.856 0l5.97-3.448v2.26c0 .19-.07.333-.237.428l-4.543 2.616c-.619.357-1.356.523-2.117.523zm5.899 2.83a5.947 5.947 0 005.827-4.756C22.287 18.339 24 15.84 24 13.296c0-1.665-.713-3.282-1.998-4.448.119-.5.19-.999.19-1.498 0-3.401-2.759-5.947-5.946-5.947-.642 0-1.26.095-1.88.31A5.962 5.962 0 0010.205 0a5.947 5.947 0 00-5.827 4.757C1.713 5.447 0 7.945 0 10.49c0 1.666.713 3.283 1.998 4.448-.119.5-.19 1-.19 1.499 0 3.401 2.759 5.946 5.946 5.946.642 0 1.26-.095 1.88-.309a5.96 5.96 0 004.162 1.713z\"/></svg>",
  "anthropic": "<svg fill=\"currentColor\" fill-rule=\"evenodd\" viewBox=\"0 0 24 24\" xmlns=\"http://www.w3.org/2000/svg\"><path d=\"M13.827 3.52h3.603L24 20h-3.603l-6.57-16.48zm-7.258 0h3.767L16.906 20h-3.674l-1.343-3.461H5.017l-1.344 3.46H0L6.57 3.522zm4.132 9.959L8.453 7.687 6.205 13.48H10.7z\"/></svg>",
  "google": "<svg fill=\"currentColor\" fill-rule=\"evenodd\" viewBox=\"0 0 24 24\" xmlns=\"http://www.w3.org/2000/svg\"><path d=\"M23 12.245c0-.905-.075-1.565-.236-2.25h-10.54v4.083h6.186c-.124 1.014-.797 2.542-2.294 3.569l-.021.136 3.332 2.53.23.022C21.779 18.417 23 15.593 23 12.245z\"/><path d=\"M12.225 23c3.03 0 5.574-.978 7.433-2.665l-3.542-2.688c-.948.648-2.22 1.1-3.891 1.1a6.745 6.745 0 01-6.386-4.572l-.132.011-3.465 2.628-.045.124C4.043 20.531 7.835 23 12.225 23z\"/><path d=\"M5.84 14.175A6.65 6.65 0 015.463 12c0-.758.138-1.491.361-2.175l-.006-.147-3.508-2.67-.115.054A10.831 10.831 0 001 12c0 1.772.436 3.447 1.197 4.938l3.642-2.763z\"/><path d=\"M12.225 5.253c2.108 0 3.529.892 4.34 1.638l3.167-3.031C17.787 2.088 15.255 1 12.225 1 7.834 1 4.043 3.469 2.197 7.062l3.63 2.763a6.77 6.77 0 016.398-4.572z\"/></svg>",
  "amazon": "<svg fill=\"currentColor\" fill-rule=\"evenodd\" viewBox=\"0 6 24 24\" xmlns=\"http://www.w3.org/2000/svg\"><path d=\"M.378 15.475c3.384 1.963 7.56 3.153 11.877 3.153 2.914 0 6.114-.607 9.06-1.852.44-.2.814.287.383.607-2.626 1.94-6.442 2.969-9.722 2.969-4.598 0-8.74-1.7-11.87-4.526-.247-.223-.024-.527.272-.351zm23.531-.2c.287.36-.08 2.826-1.485 4.007-.215.184-.423.088-.327-.151l.175-.439c.343-.88.802-2.198.52-2.555-.336-.43-2.22-.207-3.074-.103-.255.032-.295-.192-.063-.36 1.5-1.053 3.967-.75 4.254-.399z\"/></svg>",
  "qwen": "<svg fill=\"currentColor\" fill-rule=\"evenodd\" viewBox=\"0 0 24 24\" xmlns=\"http://www.w3.org/2000/svg\"><path d=\"M12.604 1.34c.393.69.784 1.382 1.174 2.075a.18.18 0 00.157.091h5.552c.174 0 .322.11.446.327l1.454 2.57c.19.337.24.478.024.837-.26.43-.513.864-.76 1.3l-.367.658c-.106.196-.223.28-.04.512l2.652 4.637c.172.301.111.494-.043.77-.437.785-.882 1.564-1.335 2.34-.159.272-.352.375-.68.37-.777-.016-1.552-.01-2.327.016a.099.099 0 00-.081.05 575.097 575.097 0 01-2.705 4.74c-.169.293-.38.363-.725.364-.997.003-2.002.004-3.017.002a.537.537 0 01-.465-.271l-1.335-2.323a.09.09 0 00-.083-.049H4.982c-.285.03-.553-.001-.805-.092l-1.603-2.77a.543.543 0 01-.002-.54l1.207-2.12a.198.198 0 000-.197 550.951 550.951 0 01-1.875-3.272l-.79-1.395c-.16-.31-.173-.496.095-.965.465-.813.927-1.625 1.387-2.436.132-.234.304-.334.584-.335a338.3 338.3 0 012.589-.001.124.124 0 00.107-.063l2.806-4.895a.488.488 0 01.422-.246c.524-.001 1.053 0 1.583-.006L11.704 1c.341-.003.724.032.9.34zm-3.432.403a.06.06 0 00-.052.03L6.254 6.788a.157.157 0 01-.135.078H3.253c-.056 0-.07.025-.041.074l5.81 10.156c.025.042.013.062-.034.063l-2.795.015a.218.218 0 00-.2.116l-1.32 2.31c-.044.078-.021.118.068.118l5.716.008c.046 0 .08.02.104.061l1.403 2.454c.046.081.092.082.139 0l5.006-8.76.783-1.382a.055.055 0 01.096 0l1.424 2.53a.122.122 0 00.107.062l2.763-.02a.04.04 0 00.035-.02.041.041 0 000-.04l-2.9-5.086a.108.108 0 010-.113l.293-.507 1.12-1.977c.024-.041.012-.062-.035-.062H9.2c-.059 0-.073-.026-.043-.077l1.434-2.505a.107.107 0 000-.114L9.225 1.774a.06.06 0 00-.053-.031zm6.29 8.02c.046 0 .058.02.034.06l-.832 1.465-2.613 4.585a.056.056 0 01-.05.029.058.058 0 01-.05-.029L8.498 9.841c-.02-.034-.01-.052.028-.054l.216-.012 6.722-.012z\"/></svg>",
  "xai": "<svg fill=\"currentColor\" fill-rule=\"evenodd\" viewBox=\"0 0 24 24\" xmlns=\"http://www.w3.org/2000/svg\"><path d=\"M6.469 8.776L16.512 23h-4.464L2.005 8.776H6.47zm-.004 7.9l2.233 3.164L6.467 23H2l4.465-6.324zM22 2.582V23h-3.659V7.764L22 2.582zM22 1l-9.952 14.095-2.233-3.163L17.533 1H22z\"/></svg>",
  "moonshot": "<svg fill=\"currentColor\" fill-rule=\"evenodd\" viewBox=\"0 0 24 24\" xmlns=\"http://www.w3.org/2000/svg\"><path d=\"M1.052 16.916l9.539 2.552a21.007 21.007 0 00.06 2.033l5.956 1.593a11.997 11.997 0 01-5.586.865 11.99 11.99 0 01-9.969-7.043zm-1.02-5.794l11.353 3.037a20.468 20.468 0 00-.469 2.011l10.817 2.894a12.076 12.076 0 01-1.845 2.005L.657 15.923a12.12 12.12 0 01-.625-4.801zm1.593-5.15l11.948 3.196c-.368.605-.705 1.231-1.01 1.875l11.295 3.022c-.142.82-.368 1.612-.668 2.365l-11.55-3.09L.124 10.26a11.896 11.896 0 011.501-4.288zm4.442-4.4L17.352 4.59a20.77 20.77 0 00-1.688 1.721l7.823 2.093c.267.852.442 1.744.513 2.665L2.106 5.213a12.084 12.084 0 013.961-3.641zM12.017 0a12.01 12.01 0 019.992 5.318L7.222.994A11.95 11.95 0 0112.017 0z\"/></svg>",
  "zhipu": "<svg fill=\"currentColor\" fill-rule=\"evenodd\" viewBox=\"0 0 24 24\" xmlns=\"http://www.w3.org/2000/svg\"><path d=\"M9.671 5.365a1.697 1.697 0 011.099 2.132l-.071.172c-.08.18-.139.37-.139.592-.035.71.47 1.279 1.186 1.314h.366c1.309.053 2.338 1.173 2.286 2.523-.052 1.332-1.152 2.38-2.478 2.327h-.174c-.715.018-1.274.64-1.239 1.368 0 .124.018.23.053.337.209.373.54.658.96.8.75.23 1.517-.125 1.9-.782l.018-.035c.402-.64 1.17-.96 1.92-.711.854.284 1.378 1.226 1.099 2.167a1.661 1.661 0 01-2.077 1.102 1.711 1.711 0 01-.907-.711l-.017-.035c-.2-.323-.463-.58-.851-.711a1.646 1.646 0 00-2.01.728 1.66 1.66 0 01-1.065.764 1.677 1.677 0 01-1.989-1.279c-.209-.906.332-1.83 1.257-2.043h.314c.68-.071 1.151-.622 1.116-1.333a1.307 1.307 0 00-.227-.693 2.515 2.515 0 01-.366-1.403c0-.43.13-.86.366-1.208.14-.195.21-.444.227-.693.018-.71-.506-1.261-1.186-1.332l-.419-.107a1.7 1.7 0 01-1.047-2.114 1.68 1.68 0 012.094-1.101zM12 2a10 10 0 100 20 10 10 0 000-20zm0 1.8a8.2 8.2 0 110 16.4 8.2 8.2 0 010-16.4z\"/></svg>",
  "mistral": "<svg fill=\"currentColor\" viewBox=\"0 0 24 24\" xmlns=\"http://www.w3.org/2000/svg\"><path d=\"M2 3h4v4H2V3zm16 0h4v4h-4V3zM2 7h8v4H2V7zm12 0h8v4h-8V7zM2 11h20v4H2v-4zM2 15h4v4H2v-4zm8 0h4v4h-4v-4zm8 0h4v4h-4v-4zM2 19h8v2H2v-2zm12 0h8v2h-8v-2z\"/></svg>",
  "strata": "<svg fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" viewBox=\"0 0 24 24\" xmlns=\"http://www.w3.org/2000/svg\"><path d=\"M4 7h16M4 12h16M4 17h16\"/></svg>",
  "meta": "<svg fill=\"currentColor\" viewBox=\"0 0 24 24\" xmlns=\"http://www.w3.org/2000/svg\"><path d=\"M6.915 4.03c-1.968 0-3.683 1.28-4.871 3.113C.704 9.208 0 11.883 0 14.449c0 .706.07 1.369.21 1.973a6.624 6.624 0 0 0 .265.86 5.297 5.297 0 0 0 .371.761c.696 1.159 1.818 1.927 3.593 1.927 1.497 0 2.633-.671 3.965-2.444.76-1.012 1.144-1.626 2.663-4.32l.756-1.339.186-.325c.061.1.121.196.183.3l2.152 3.595c.724 1.21 1.665 2.556 2.47 3.314 1.046.987 1.992 1.22 3.06 1.22 1.075 0 1.876-.355 2.455-.843a3.743 3.743 0 0 0 .81-.973c.542-.939.861-2.127.861-3.745 0-2.72-.681-5.357-2.084-7.45-1.282-1.912-2.957-2.93-4.716-2.93-1.047 0-2.088.467-3.053 1.308-.652.57-1.257 1.29-1.82 2.05-.69-.875-1.335-1.547-1.958-2.056-1.182-.966-2.315-1.303-3.454-1.303zm10.16 2.053c1.147 0 2.188.758 2.992 1.999 1.132 1.748 1.647 4.195 1.647 6.4 0 1.548-.368 2.9-1.839 2.9-.58 0-1.027-.23-1.664-1.004-.496-.601-1.343-1.878-2.832-4.358l-.617-1.028a44.908 44.908 0 0 0-1.255-1.98c.07-.109.141-.224.211-.327 1.12-1.667 2.118-2.602 3.358-2.602zm-10.201.553c1.265 0 2.058.791 2.675 1.446.307.327.737.871 1.234 1.579l-1.02 1.566c-.757 1.163-1.882 3.017-2.837 4.338-1.191 1.649-1.81 1.817-2.486 1.817-.524 0-1.038-.237-1.383-.794-.263-.426-.464-1.13-.464-2.046 0-2.221.63-4.535 1.66-6.088.454-.687.964-1.226 1.533-1.533a2.264 2.264 0 0 1 1.088-.285z\"/></svg>",
  "human": "<svg fill=\"currentColor\" viewBox=\"0 0 24 24\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"12\" cy=\"7.5\" r=\"4.2\"/><path d=\"M4 20.5c0-4.1 3.6-6.5 8-6.5s8 2.4 8 6.5v.5H4v-.5z\"/></svg>",
  "deepseek": "<svg fill=\"currentColor\" viewBox=\"0 0 24 24\" xmlns=\"http://www.w3.org/2000/svg\"><path d=\"M21.9 10.6c-.4-.3-1.1-.4-1.8-.1-.5.2-1 .5-1.5.8-.3-1.6-1.2-3.1-2.5-4.2-1.5-1.2-3.4-1.9-5.4-1.9-1.1 0-2.2.2-3.2.6-.5-.9-1.5-1.7-2.8-2-.5-.1-.9.3-.8.8.3 1.1.8 2 1.4 2.7-1.6 1.2-2.7 3-3 5.1-.5 3.6 1.9 7 5.5 7.9 1.1.3 2.3.4 3.4.3 3.9-.2 7.2-2.8 8.3-6.4.9-.5 1.9-1.3 2.6-2.4.3-.4.2-.9-.2-1.2zM8.8 11.4c-.6 0-1.1-.5-1.1-1.1s.5-1.1 1.1-1.1 1.1.5 1.1 1.1-.5 1.1-1.1 1.1z\"/></svg>",
  "halite": "<svg fill=\"currentColor\" viewBox=\"0 0 24 24\" xmlns=\"http://www.w3.org/2000/svg\"><polygon points=\"12,2 21,7 21,17 12,22 3,17 3,7\"/></svg>"
};

  const OPEN_SOURCE_RUBRIC = [
    { id: "open_weights", points: 5, score: 5, label: "+5", tier: "Open weights", description: "Model weights are openly released." },
    { id: "delayed_release", points: -1, score: -1, label: "-1", tier: "Withheld then released", description: "Model weights were withheld initially (or follow a delayed-release cycle)." },
    { id: "lab_open", points: 1, score: 1, label: "+1", tier: "Lab has open model", description: "Model's lab has released at least 1 open-weight model." },
    { id: "anti_open", points: -10, score: -10, label: "-10", tier: "Anti-open-weights lab", description: "Model's lab speaks out negatively about open weights (score clamped to 0)." },
    { id: "fit_3090", points: 1, score: 1, label: "+1", tier: "Fits 1× RTX 3090", description: "Q4/quantized weights fit in a single RTX 3090 (24 GB)." },
    { id: "fit_2x3090", points: 1, score: 1, label: "+1", tier: "Fits 2× RTX 3090", description: "Q4/quantized weights fit in 2× RTX 3090 (48 GB)." },
    { id: "fit_spark", points: 1, score: 1, label: "+1", tier: "Fits 1× DGX Spark", description: "Q4/quantized weights fit in a DGX Spark (128 GB)." },
    { id: "fit_2xspark", points: 1, score: 1, label: "+1", tier: "Fits 2× DGX Sparks", description: "Q4/quantized weights fit in 2× DGX Sparks (256 GB)." }
  ];

  const OPEN_SOURCE = {
    "Qwen4-Surgical-v0.3": { score: 0, tier: "Private fine-tune", factors: [], status: "scored", summary: "Private fine-tune with unreleased weights (0 pts)." },
    "Qwen4-Surgical-v0.4": { score: 0, tier: "Private fine-tune", factors: [], status: "scored", summary: "Private fine-tune with unreleased weights (0 pts)." },
    "qwen4-35b-a3b": { score: 10, tier: "Open · 1× 3090", factors: ["open_weights", "lab_open", "fit_3090", "fit_2x3090", "fit_spark", "fit_2xspark"], status: "scored", summary: "Open weights (+5), open-weight lab (+1), Q4 (~21.8 GB) fits 1× 3090 through 2× DGX Sparks (+4)." },
    "mistral-5-nano-q3-k-m": { score: 9, tier: "Open · 2× 3090", factors: ["open_weights", "lab_open", "fit_2x3090", "fit_spark", "fit_2xspark"], status: "scored", summary: "Open weights (+5), open-weight lab (+1), 95B MoE Q3 (~46 GB) fits 2× 3090 through 2× DGX Sparks (+3)." },
    "muse-glimmer-1.5-30b-q4-k": { score: 10, tier: "Open · 1× 3090", factors: ["open_weights", "lab_open", "fit_3090", "fit_2x3090", "fit_spark", "fit_2xspark"], status: "scored", summary: "Open weights (+5), open-weight lab (+1), Q4_K (~19 GB) fits 1× 3090 through 2× DGX Sparks (+4)." },
    "inkling-2-mini": { score: 10, tier: "Open · 1× 3090", factors: ["open_weights", "lab_open", "fit_3090", "fit_2x3090", "fit_spark", "fit_2xspark"], status: "scored", summary: "Open weights (+5), open-weight lab (+1), 26.4B MoE Q4 (~15 GB) fits 1× 3090 through 2× DGX Sparks (+4)." },
    "kimi-k3": { score: 5, tier: "Delayed open · >2× Spark", factors: ["open_weights", "delayed_release", "lab_open"], status: "scored", summary: "Open weights (+5), withheld then released (-1), open-weight lab (+1); frontier scale exceeds 2× DGX Sparks." },
    "kimi-k3.1-pro": { score: 5, tier: "Delayed open · >2× Spark", factors: ["open_weights", "delayed_release", "lab_open"], status: "scored", summary: "Open weights (+5), withheld then released (-1), open-weight lab (+1); ~2.8T MoE exceeds 2× DGX Sparks." },
    "kimi-k3.2-flash": { score: 5, tier: "Delayed open · >2× Spark", factors: ["open_weights", "delayed_release", "lab_open"], status: "scored", summary: "Credited for Moonshot's delayed-release track record (+5, -1), open-weight lab (+1); exceeds 2× DGX Sparks." },
    "gpt-6.3-astra": { score: 1, tier: "Closed · lab has open", factors: ["lab_open"], status: "scored", summary: "Closed weights; OpenAI has released open-weight models (+1)." },
    "gpt-6.2-astra": { score: 1, tier: "Closed · lab has open", factors: ["lab_open"], status: "scored", summary: "Closed weights; OpenAI has released open-weight models (+1)." },
    "gpt-6.2-sol": { score: 1, tier: "Closed · lab has open", factors: ["lab_open"], status: "scored", summary: "Closed weights; OpenAI has released open-weight models (+1)." },
    "gpt-6.1-terra": { score: 1, tier: "Closed · lab has open", factors: ["lab_open"], status: "scored", summary: "Closed weights; OpenAI has released open-weight models (+1)." },
    "gpt-6-astra": { score: 1, tier: "Closed · lab has open", factors: ["lab_open"], status: "scored", summary: "Closed weights; OpenAI has released open-weight models (+1)." },
    "gpt-6.1-sol": { score: 1, tier: "Closed · lab has open", factors: ["lab_open"], status: "scored", summary: "Closed weights; OpenAI has released open-weight models (+1)." },
    "gpt-5.6-sol": { score: 1, tier: "Closed · lab has open", factors: ["lab_open"], status: "scored", summary: "Closed weights; OpenAI has released open-weight models (+1)." },
    "gemini-4-neon": { score: 1, tier: "Closed · lab has open", factors: ["lab_open"], status: "scored", summary: "Closed weights; Google has released open-weight models (Gemma) (+1)." },
    "gemini-4-carbon": { score: 1, tier: "Closed · lab has open", factors: ["lab_open"], status: "scored", summary: "Closed weights; Google has released open-weight models (Gemma) (+1)." },
    "gemini-4-hydrogen": { score: 1, tier: "Closed · lab has open", factors: ["lab_open"], status: "scored", summary: "Closed weights; Google has released open-weight models (Gemma) (+1)." },
    "gemini-helium": { score: 1, tier: "Closed · lab has open", factors: ["lab_open"], status: "scored", summary: "Closed weights; Google has released open-weight models (Gemma) (+1)." },
    "grok-4.7": { score: 1, tier: "Closed · lab has open", factors: ["lab_open"], status: "scored", summary: "Closed weights; xAI has released open-weight models (Grok) (+1)." },
    "us.amazon.ergo-1.0": { score: 6, tier: "Open · >2× Spark", factors: ["open_weights", "lab_open"], status: "scored", summary: "Public open weights (Amazon-FMR/Ergo) (+5), open-weight lab (+1); ~1.1T MoE (~626 GB MXFP4) exceeds 2× DGX Sparks." },
    "deepseek-v4.1-flash-1214-q3": { score: 6, tier: "Open · >2× Spark", factors: ["open_weights", "lab_open"], status: "scored", summary: "Immediate open weights under MIT license (deepseek-ai/DeepSeek-V4.1-Flash-1214) (+5), open-weight lab (+1); ~763B MoE (~442 GB Q3 / ~477 GB Q4) exceeds 2× DGX Sparks." },
    "claude-opus-5-5": { score: 0, tier: "Closed · anti-open", factors: ["anti_open"], status: "scored", summary: "Closed weights; lab speaks out negatively about open weights (-10, clamped to 0)." },
    "claude-sonnet-5-5": { score: 0, tier: "Closed · anti-open", factors: ["anti_open"], status: "scored", summary: "Closed weights; lab speaks out negatively about open weights (-10, clamped to 0)." },
    "claude-fable-5-2": { score: 0, tier: "Closed · anti-open", factors: ["anti_open"], status: "scored", summary: "Closed weights; lab speaks out negatively about open weights (-10, clamped to 0)." },
    "claude-haiku-5-5": { score: 0, tier: "Closed · anti-open", factors: ["anti_open"], status: "scored", summary: "Closed weights; lab speaks out negatively about open weights (-10, clamped to 0)." },
    "claude-opus-5-6": { score: 0, tier: "Closed · anti-open", factors: ["anti_open"], status: "scored", summary: "Closed weights; lab speaks out negatively about open weights (-10, clamped to 0)." },
    "claude-sonnet-5-6": { score: 0, tier: "Closed · anti-open", factors: ["anti_open"], status: "scored", summary: "Closed weights; lab speaks out negatively about open weights (-10, clamped to 0)." }
  };

  const HALITE2_FAILURES = {
    "Qwen4-Surgical-v0.4": {
      "bot_name": "DNF (Failed)",
      "lang": "C++ / Python",
      "time": "17m 24s",
      "date": "2026-12-22",
      "summary": "Failed to produce a working Halite II bot: initial run died in 7 frames without run.sh; re-run died on frame 2 and locked into a 141-turn no-op edit loop."
    }
  };

  // Normalize Halite II TrueSkill (rank_score) to 0–10: 0 = Halite II Starter Bot, 10 = FakePsyho (#2 World).
  function haliteScoreOutOf10(rankScore, leaderboard) {
    if (rankScore == null) return null;
    const lb = leaderboard || (window.HALITE2_DATA && window.HALITE2_DATA.leaderboard) || [];
    const starter = lb.find((x) => x.id === "starter-bot");
    const fakepsyho = lb.find((x) => x.id === "human-fakepsyho");
    if (!starter || !fakepsyho || fakepsyho.rank_score <= starter.rank_score) return null;
    const norm = ((rankScore - starter.rank_score) / (fakepsyho.rank_score - starter.rank_score)) * 10;
    return Math.max(0, Math.min(10, norm));
  }

  // Overall benchmark weights (sum = 10): Dragon 3/10, Song 2/10, Halite II 2/10, Website 2/10, Open Source 1/10.
  const OVERALL_WEIGHTS = {
    dragon: 3,
    song: 2,
    halite2: 2,
    website: 2,
    openSource: 1
  };

  // Default site shown when opening DragonMaxing ("original" or a model id in WEBSITES).
  const DEFAULT_SITE = "original";

  window.DRAGONMAXING_DATA = {
    rootBase,
    asset,
    defaultSite: DEFAULT_SITE,
    branding: BRANDING,
    models: MODELS,
    songs: SONGS,
    websites: WEBSITES,
    newsExams: NEWS_EXAMS,
    openSource: OPEN_SOURCE,
    openSourceRubric: OPEN_SOURCE_RUBRIC,
    overallWeights: OVERALL_WEIGHTS,
    haliteScoreOutOf10,
    haliteFailures: HALITE2_FAILURES,
    haliteExtraBots: HALITE2_EXTRA_BOTS,
    excludedIds: EXCLUDED_IDS,
    boycottedIds: BOYCOTTED_IDS,
    logos: LOGOS
  };
})();
