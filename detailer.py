"""CPU detection and local ComfyUI refinement for anime portraits."""
from functools import lru_cache
from pathlib import Path
import re

import numpy as np
from PIL import Image


@lru_cache(maxsize=2)
def detector(kind):
    import onnxruntime as ort

    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    path = Path(__file__).parent / "detectors" / f"{kind}.onnx"
    return ort.InferenceSession(str(path), options, providers=["CPUExecutionProvider"])


def detect(image, kind, limit):
    session = detector(kind)
    source = session.get_inputs()[0]
    size = source.shape[-1] if isinstance(source.shape[-1], int) else 640
    scale = size / max(image.size)
    w, h = (round(length * scale) for length in image.size)
    x, y = (size - w) // 2, (size - h) // 2
    canvas = Image.new("RGB", (size, size), (114, 114, 114))
    canvas.paste(image.resize((w, h), Image.Resampling.BILINEAR), (x, y))
    data = np.asarray(canvas, dtype=np.float32).transpose(2, 0, 1)[None] / 255
    output = session.run(None, {source.name: data})[0][0].T
    boxes = []
    for cx, cy, bw, bh, score in output[output[:, 4].argsort()[::-1]]:
        if score < 0.45 or len(boxes) >= limit:
            break
        cx, cy = (cx - x) / scale, (cy - y) / scale
        if any(abs(cx - px) < side * 0.35 and abs(cy - py) < side * 0.35 for px, py, side in boxes):
            continue
        side = min(round(max(bw, bh) * 1.55 / scale), *image.size)
        if side >= 48:
            boxes.append((round(cx), round(cy), side))
    return sorted(boxes)


def local_pass(graph, image, detections, descriptions, seed, bindings, *,
               repaint=None, feather=True, mask_image=None, diff_model=None):
    """Repaint independent crops, then feather them onto the intact base."""
    current = ["100", 0]
    clip_src = graph.get("4", {}).get("inputs", {}).get("clip", ["2", 0])
    hand_cues = (
        "holding a cup", "holding a mug", "holding a book", "open book",
        "peace sign", "waving", "friendly wave", "high five", "holding hands",
        "bouquet", "piano keys", "umbrella", "folding fan",
    )
    for index, (kind, (cx, cy, side)) in enumerate(detections):
        x = max(0, min(cx - side // 2, image.width - side))
        y = max(0, min(cy - side // 2, image.height - side))
        slot = min(len(descriptions) - 1, max(0, cx * len(descriptions) // image.width))
        face = kind == "face"
        slot_lower = descriptions[slot].lower()
        neg_ref = ["5", 0]
        local_neg_extra = ""
        if face and re.search(r"\b(?:closed eyes|eyes closed)\b", descriptions[slot], re.I):
            text = "anime face, closed eyelids, delicate eyelashes, " + descriptions[slot]
            local_neg_extra = "open eyes, staring at viewer"
        elif face and re.search(r"\b(?:looking down|eyes focused down|reading a book|reading together)\b", slot_lower):
            text = "anime face, lowered gaze, eyes looking down at the pages, delicate eyelashes, " + descriptions[slot]
            local_neg_extra = "looking at viewer, staring at camera"
        else:
            text = ("anime face, detailed irises and eyelashes, " + descriptions[slot] if face else
                    "anime hand, five distinct fingers, natural thumb, clean contours, accurate finger joints")
        if repaint:
            text = repaint[0]
        elif not face:
            for gesture in hand_cues:
                if gesture in slot_lower:
                    text += ", " + gesture
                    break
        base = 110 + index * 10

        def node(offset, name, **inputs):
            key = str(base + offset)
            graph[key] = {"class_type": name, "inputs": inputs}
            return [key, 0]

        crop_res = min(960, max(640, round(side / 16) * 16)) if repaint else 640
        crop = node(0, "ImageCrop", image=current, width=side, height=side, x=x, y=y)
        large = node(1, "ImageScale", image=crop, upscale_method="lanczos", crop="disabled",
                     width=crop_res, height=crop_res)
        latent = node(2, "VAEEncode", pixels=large, vae=["3", 0])
        latent_ref = latent
        model = graph["7"]["inputs"]["model"]
        if repaint and mask_image and index == 0:
            # True latent-space differential inpainting: keep mask=0 pixels locked
            # inside every denoising step instead of only pasting afterwards.
            graph["101"] = {"class_type": "LoadImage", "inputs": {"image": mask_image}}
            graph["102"] = {"class_type": "ImageScale", "inputs": {
                "image": ["101", 0], "upscale_method": "bilinear", "crop": "disabled",
                "width": crop_res, "height": crop_res,
            }}
            graph["103"] = {"class_type": "ImageToMask", "inputs": {
                "image": ["102", 0], "channel": "red",
            }}
            graph["104"] = {"class_type": "SetLatentNoiseMask", "inputs": {
                "samples": latent, "mask": ["103", 0],
            }}
            latent_ref = ["104", 0]
            if diff_model:
                model = diff_model
        if face and bindings and bindings[slot]:
            binding = bindings[slot]
            key = str(300 + slot)
            graph[key] = {"class_type": "LoraLoaderModelOnly", "inputs": {
                "model": model, "lora_name": binding["lora"], "strength_model": binding["strength"],
            }}
            model = [key, 0]
            text = ", ".join(filter(None, (binding["trigger"], text)))
        fine_face = (not repaint) and face and graph["7"]["inputs"].get("cfg", 1) > 1
        fine_hand = (not repaint) and (not face) and graph["7"]["inputs"].get("cfg", 1) > 1
        fine_repaint = bool(repaint) and graph["7"]["inputs"].get("cfg", 1) > 1
        if (not repaint) and local_neg_extra and "5" in graph:
            base_neg = graph["5"]["inputs"].get("text", "")
            neg_key = str(350 + index)
            graph[neg_key] = {"class_type": "CLIPTextEncode", "inputs": {
                "clip": clip_src, "text": ", ".join(filter(None, (base_neg, local_neg_extra))),
            }}
            neg_ref = [neg_key, 0]
        condition = node(3, "CLIPTextEncode", clip=clip_src, text=text)
        sample = node(4, "KSampler", model=model, positive=condition,
                      negative=neg_ref, latent_image=latent_ref, seed=(seed + index) % 2**64,
                      steps=(20 if fine_repaint else 16) if repaint else (14 if (fine_face or fine_hand) else 10),
                      cfg=graph["7"]["inputs"]["cfg"],
                      sampler_name=graph["7"]["inputs"].get("sampler_name", "euler") if (fine_face or fine_hand or fine_repaint) else "euler",
                      scheduler="simple", denoise=repaint[1] if repaint else 0.22 if face else 0.38)
        decoded = node(5, "VAEDecode", samples=sample, vae=["3", 0])
        patch = node(6, "ImageScale", image=decoded, upscale_method="lanczos", crop="disabled",
                     width=side, height=side)
        mask = node(7, "SolidMask", value=1.0, width=side, height=side)
        edge = side // (8 if repaint else 4)
        soft = node(8, "FeatherMask", mask=mask, left=edge, right=edge, top=edge, bottom=edge)
        current = node(9, "ImageCompositeMasked", destination=current, source=patch, mask=soft if feather else mask,
                       x=x, y=y, resize_source=False)
    graph["9"]["inputs"].update(images=current, filename_prefix="NekoCanvas_Edit" if repaint else "NekoCanvas_Detail")
