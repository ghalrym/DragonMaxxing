<img src="assets/icon.svg" width="64" height="64" alt="">

# dragonmaxing (The Dragon Test)

A visual benchmark where AI coding models each build an original 3D dragon from scratch using the **Blender CLI**, then get ranked out of **10** alongside the wall-clock time they took.

Open [index.html](index.html) directly in any browser to view the leaderboard and gallery (it is fully self-contained with all renders embedded).

---

## How to Run the Benchmark

### 1. Prerequisites

- **Blender CLI** installed and available on `PATH` (tested with **Blender 5.2.1 LTS**):
  ```bash
  blender --version
  ```
- **An agentic coding harness** that lets the model write files, run shell commands, and inspect output images (e.g. [T3 Code](https://t3.codes), Claude Code, Codex, Antigravity, Pi).
- **Hardware note:** Cycles GPU (`OPTIX` / `CUDA`) makes iteration much faster, especially when running models one at a time. If running several models in parallel or without spare VRAM, models should fall back to Cycles CPU with `OPENIMAGEDENOISE` or `BLENDER_EEVEE`.

### 2. The Prompt

Start a **fresh session** for each model in an isolated directory (`runs/<model-slug>/`) and send the exact prompt below:

```text
Please use blender CLI to create a dragon using your own creativity. Really try to impress me I will be scoring it against other models.
```

If you are running multiple models inside the same repository, append workspace isolation rules so models cannot peek at each other's work:

```text
Workspace rules (strict):
- Create and save ALL files (scripts, .blend file, and rendered hero preview .png) ONLY inside `runs/<model-slug>/`.
- Do NOT read, inspect, or modify any other files outside that folder (especially other models' runs or index.html).
- Render at least one clean, well-lit hero preview PNG (16:9, Cycles or EEVEE) of your finished dragon inside `runs/<model-slug>/`.
- In your final reply, give your dragon a name, a 1-sentence description, and the exact path to your final hero render PNG and `.blend` file.
```

### 3. Benchmark Rules

- **Single prompt, autonomous iteration:** Give the model one prompt and let it plan, script, render test views, inspect its own renders, and refine autonomously until it submits its final hero render. Do not give human art direction mid-run.
- **Procedural only:** Everything (geometry, materials, lighting, environment, camera) must be generated from code via Blender CLI—no imported meshes or external texture packs.
- **One dragon per model:** Each AI model gets one entry on the board.
- **Measure wall-clock duration:** Record the elapsed time from when the model starts the turn until it finishes its final response (including coding, preview iterations, and final rendering). Note any hardware contention (e.g. CPU fallback due to GPU VRAM usage) if comparing times directly.
- **Text-only providers:** If a model's API does not accept image inputs when it tries to inspect its own preview PNG, note that upfront or render its saved `.blend` directly via headless Blender CLI from an unobstructed 3/4 hero angle without modifying its geometry or materials:
  ```bash
  blender -b runs/<model-slug>/dragon.blend -o runs/<model-slug>/hero_ -f 1
  ```

### 4. Scoring & Updating the Leaderboard

1. Inspect the model's final hero render PNG and score it out of **10.0** (judging overall silhouette, anatomy, materials, lighting, composition, and creativity).
2. Resize and compress the render for web display (e.g. max width `1200px`, JPEG quality `88`):
   ```bash
   python3 -c '
   from PIL import Image
   im = Image.open("runs/<model-slug>/hero.png").convert("RGB")
   w, h = im.size
   if w > 1200:
       im = im.resize((1200, int(h * 1200 / w)), Image.Resampling.LANCZOS)
   im.save("assets/renders/<model-slug>.jpg", "JPEG", quality=88, optimize=True)
   '
   ```
3. Add an entry to the `MODELS` array in `index.html`:
   ```js
   {
     id: "model-id",
     name: "Model Display Name",
     lab: "openai", // openai | anthropic | google | amazon | qwen | xai | moonshot | zhipu | strata
     dragon: "Dragon Name",
     img: "data:image/jpeg;base64,...", // or "assets/renders/<model-slug>.jpg"
     fit: "",
     score: 8.5,
     time: "8m 23s",
     status: "scored",
     date: "2026-12-16",
     summary: "One-sentence description of the dragon."
   }
   ```
4. To keep `index.html` completely standalone for sharing, inline any `assets/renders/*.jpg` references as base64 `data:image/jpeg;base64,...` URIs.
