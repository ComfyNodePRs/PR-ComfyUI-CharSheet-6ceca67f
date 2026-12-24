# Character Sheet Turnaround
#
# One MiniMax H3 REF2VA run: the camera circles the reference picture once,
# the model invents the unseen sides, and the frames land side by side as a
# turnaround sheet — same trick as the H3 Director's "Make character sheet".
# Wire the model through a LoraLoaderModelOnly (ref2v_turbo) for 6-step runs;
# without it use 20 steps.

import importlib.util
import os
import sys

import numpy as np
import torch
from PIL import Image

import comfy.samplers
import nodes

CATEGORY = "CharSheet"

FIGURE_PROMPT = (
    "<Picture 1> A turnaround of the character from Picture 1: they stand completely still in a relaxed A-pose, "
    "arms slightly away from the body, on a plain light grey studio floor against a plain light grey background. The same face, hair, "
    "clothes and props as in Picture 1. The camera circles them once clockwise at the same height and distance, always showing the "
    "full body: front view at 0 seconds, their left side at 1 second, their back at 2 seconds, their right side at 3 seconds, a "
    "three-quarter front view at 4 seconds, then it stops on the face in a close-up at 5 seconds. Even soft studio light. Silence."
)
PLACE_PROMPT = (
    "<Picture 1> The place from Picture 1, completely empty and frozen in time: nothing moves, no people. The same "
    "room, furniture, materials and light as in Picture 1. The camera stands still in the middle of the place at eye height and pans "
    "right in one slow, even full circle, showing each side in turn, and ends where it began. Silence."
)

_EXTRA_CACHE = {}


def _extra(module_name, probe_attr):
    # comfy_extras modules are loaded by file path, so they have no importable
    # name — reuse the already-loaded one or load it ourselves (same trick the
    # H3 Director pack uses).
    if module_name in _EXTRA_CACHE:
        return _EXTRA_CACHE[module_name]
    suffix = "comfy_extras/" + module_name
    mod = next(
        (
            m
            for name, m in sys.modules.items()
            if m is not None
            and str(name).replace("\\", "/").endswith(suffix)
            and (probe_attr is None or hasattr(m, probe_attr))
        ),
        None,
    )
    if mod is None:
        path = os.path.join(os.path.dirname(os.path.realpath(nodes.__file__)), "comfy_extras", module_name + ".py")
        if not os.path.exists(path):
            raise ImportError(f"CharSheet: comfy_extras/{module_name}.py not found — update ComfyUI for the MiniMax H3 nodes.")
        spec = importlib.util.spec_from_file_location("_charsheet_" + module_name, path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    _EXTRA_CACHE[module_name] = mod
    return mod


def _out(node_output):
    return getattr(node_output, "args", node_output)[0]


def _frame_to_pil(frame):
    rgb = frame.detach().clamp(0.0, 1.0).mul(255.0).round().to(torch.uint8).cpu().numpy()
    return Image.fromarray(rgb)


def _stitch(frames, indices, per_row, spacing):
    tiles = [_frame_to_pil(frames[i]) for i in indices]
    w, h = tiles[0].size
    cols = min(per_row, len(tiles))
    rows = (len(tiles) + cols - 1) // cols
    canvas = Image.new(
        "RGB",
        (w * cols + spacing * (cols - 1), h * rows + spacing * (rows - 1)),
        (255, 255, 255),
    )
    for i, tile in enumerate(tiles):
        canvas.paste(tile, ((i % cols) * (w + spacing), (i // cols) * (h + spacing)))
    out = np.asarray(canvas).astype(np.float32) / 255.0
    return torch.from_numpy(out)[None]


class CharSheetTurnaround:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "model": ("MODEL",),
                "clip": ("CLIP",),
                "vae": ("VAE",),
                "image": ("IMAGE",),
                "prompt": ("STRING", {"multiline": True, "default": FIGURE_PROMPT}),
                "width": ("INT", {"default": 704, "min": 32, "max": nodes.MAX_RESOLUTION, "step": 32}),
                "height": ("INT", {"default": 1216, "min": 32, "max": nodes.MAX_RESOLUTION, "step": 32}),
                "length": ("INT", {"default": 124, "min": 5, "max": 3600, "step": 17,
                                   "tooltip": "Frames at 24 fps on the 17k+5 grid (124 = ~5s)"}),
                "steps": ("INT", {"default": 6, "min": 1, "max": 10000,
                                  "tooltip": "6 with the ref2v turbo LoRA wired before this node; 20 without"}),
                "sampler_name": (comfy.samplers.SAMPLER_NAMES, {"default": "res_multistep"}),
                "scheduler": (comfy.samplers.SCHEDULER_NAMES, {"default": "simple"}),
                "seed": ("INT", {"default": 0, "min": 0, "max": 0xFFFFFFFFFFFFFFFF, "control_after_generate": True}),
                "frame_indices": ("STRING", {"default": "2,24,48,72,96,120"}),
                "per_row": ("INT", {"default": 6, "min": 1, "max": 12}),
                "spacing": ("INT", {"default": 8, "min": 0, "max": 128}),
                "ref_image_size": (["match", "max"], {"default": "match",
                                   "tooltip": "'max' keeps more identity from the reference but is much slower"}),
            },
        }

    RETURN_TYPES = ("IMAGE", "IMAGE")
    RETURN_NAMES = ("sheet", "frames")
    FUNCTION = "run"
    CATEGORY = CATEGORY
    DESCRIPTION = "One H3 REF2VA orbit around the picture: extract views, stitch a character sheet."

    def run(self, model, clip, vae, image, prompt, width, height, length, steps,
            sampler_name, scheduler, seed, frame_indices, per_row, spacing, ref_image_size):
        mm = _extra("nodes_minimax_h3", "MiniMaxH3ReferenceToVideo")
        cs = _extra("nodes_custom_sampler", "SamplerCustomAdvanced")

        out = mm.MiniMaxH3ReferenceToVideo.execute(
            clip=clip, vae=vae, prompt=prompt, width=width, height=height, length=length,
            ref_image_size=ref_image_size, ref_images={"ref_image_0": image})
        positive, latent = getattr(out, "args", out)[:2]

        sampler = _out(cs.KSamplerSelect.execute(sampler_name))
        guider = _out(cs.BasicGuider.execute(model=model, conditioning=positive))
        sigmas = _out(cs.BasicScheduler.execute(model=model, scheduler=scheduler, steps=steps, denoise=1.0))
        noise = _out(cs.RandomNoise.execute(noise_seed=seed))
        sampled = _out(cs.SamplerCustomAdvanced.execute(
            noise=noise, guider=guider, sampler=sampler, sigmas=sigmas, latent_image=latent))

        frames = nodes.VAEDecode().decode(vae, sampled)[0]

        total = frames.shape[0]
        indices = []
        for part in frame_indices.split(","):
            part = part.strip()
            if part:
                i = max(0, min(int(part), total - 1))
                if i not in indices:
                    indices.append(i)
        if not indices:
            raise ValueError("CharSheet: frame_indices produced no frames.")
        sheet = _stitch(frames, indices, per_row, spacing)
        return (sheet, frames)


NODE_CLASS_MAPPINGS = {"CharSheetTurnaround": CharSheetTurnaround}
NODE_DISPLAY_NAME_MAPPINGS = {"CharSheetTurnaround": "Character Sheet Turnaround (H3)"}
