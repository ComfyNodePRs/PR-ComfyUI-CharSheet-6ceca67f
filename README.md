# 🎨 ComfyUI CharSheet

**Character turnaround sheets for ComfyUI** — one MiniMax H3 orbit produces a stitched multi-view sheet (front, left, back, right, three-quarter, close-up), ready for keyframe/IC-LoRA pipelines.

[![license](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
[![version](https://img.shields.io/badge/version-0.1.2-brightgreen)](pyproject.toml)
[![Registry](https://img.shields.io/badge/ComfyUI_Registry-install_from_Manager-8A2BE2)](https://registry.comfy.org/publishers/huchukato/nodes/ComfyUI-CharSheet)
[![stars](https://img.shields.io/github/stars/huchukato/ComfyUI-CharSheet?style=social)](https://github.com/huchukato/ComfyUI-CharSheet/stargazers)
[![Discord](https://img.shields.io/discord/1578889783093231737?style=for-the-badge&logo=discord&logoColor=white&label=Discord&color=5865F2)](https://discord.gg/kFJ26Hvazm) <a href="https://ko-fi.com/S6S21U9QDE"><img src="https://ko-fi.com/img/githubbutton_sm.svg" height="28" alt="ko-fi"></a>

![ComfyUI CharSheet](https://raw.githubusercontent.com/huchukato/ComfyUI-CharSheet/master/banner.png)

# ComfyUI CharSheet

Small ComfyUI nodes for building character turnaround sheets — one-run MiniMax H3 orbit generation or manual layout of image-edit views, works with any IMAGE source.

## Nodes

- **Character Sheet Turnaround (H3)** — generates the sheet itself in one MiniMax H3 REF2VA run: the camera orbits your reference picture, the model invents the unseen sides, and the picked frames land side by side as a turnaround sheet. Same trick as the H3 Director's "Make character sheet". Outputs the stitched `sheet` plus the raw decoded `frames` batch if you want different `frame_indices`.
- **Character Sheet Compositor** — takes 5 IMAGE inputs and lays them out side by side on one sheet. Every panel is scaled to a shared height; the close-up stays full width, the other four get a centered width crop (`body_width_pct`) so they read as thinner panels. `target_aspect_ratio` solves the crop automatically so the canvas lands exactly on 16:9, 4:3, 1:1, 3:2 or 21:9.
- **Images to RGB** — converts IMAGE batches to RGB, preserving alpha, or compositing transparency onto a chosen `#RRGGBB` background.
- **Save Text** — saves STRING text to any writable folder with automatic numbering (`{date}` supported). Never overwrites existing files.

## Install

```bash
comfy node install ComfyUI-CharSheet
```

or clone into `ComfyUI/custom_nodes/`:

```bash
git clone https://github.com/huchukato/ComfyUI-CharSheet
```

No extra dependencies — only ComfyUI itself (torch, PIL, numpy).

## Usage

### Turnaround from one picture (MiniMax H3)

| With RMBG input prep | Plain `LoadImage` |
|---|---|
| ![With RMBG](https://raw.githubusercontent.com/huchukato/ComfyUI-CharSheet/master/media/mmh3-charsheet-2.png) | ![Without RMBG](https://raw.githubusercontent.com/huchukato/ComfyUI-CharSheet/master/media/mmh3-charsheet.png) |

<video src="https://raw.githubusercontent.com/huchukato/ComfyUI-CharSheet/master/media/mmh3-charsheet.mp4" controls muted playsinline width="100%"></video>

`UNETLoader (ref2va) → CLIPLoader (type: minimax) → VAELoader → LoadImage` into **Character Sheet Turnaround (H3)**. One run orbits the camera around the figure and stitches the views — ~4 min with the `ref2v_turbo` LoRA wired before the model input at `steps: 6`, ~20 steps without it. The default `frame_indices` (`2,24,48,72,96,120` on `length: 124`) land on front / left / back / right / three-quarter / face; `PLACE_PROMPT` in the source is the environment variant (`1280×704`, `length: 243`, frames `2,40,80,120,160,200`, `per_row: 3`). Requires a ComfyUI with the native MiniMax H3 nodes.

Tip: wire a background-removal node (e.g. `PixaromaRemoveBackground` with `birefnet_v2_dis5k`, ComfyUI ≥ 0.48) between the loader and the node — the orbit then conditions on the cutout subject only, no backdrop bleed into the invented sides.

### Manual layout

Generate the 5 views with your image-edit model (e.g. Qwen Image Edit with `<image1>` reference views), extract each frame, feed the five IMAGE outputs into **Character Sheet Compositor**, and save the sheet. The resulting sheet is a ready reference image for keyframe/IC-LoRA workflows.

## License

MIT. Based on the Character Sheet Compositor from [Muse-CharacterSheet-H3](https://github.com/muse-collective-26/Muse-CharacterSheet-H3) (Muse Collective, MIT) — their pack also ships a heavier H3 generation node (multi-ref, CHUNK/CUT prompt compiler, refinement passes); `CharSheetTurnaround` is the minimal single-node take on the same orbit-and-stitch idea, inspired by the NG H3 Director's "Make character sheet".
