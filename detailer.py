"""CPU detection and local ComfyUI refinement for anime portraits."""
from functools import lru_cache
from pathlib import Path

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


def local_pass(graph, image, detections, descriptions, seed, bindings, *, repaint=None):
    """Repaint independent crops, then feather them onto the intact base."""
    current = ["100", 0]
    for index, (kind, (cx, cy, side)) in enumerate(detections):
        x = max(0, min(cx - side // 2, image.width - side))
        y = max(0, min(cy - side // 2, image.height - side))
        slot = min(len(descriptions) - 1, max(0, cx * len(descriptions) // image.width))
        face = kind == "face"
        text = ("anime face, detailed irises and eyelashes, " + descriptions[slot] if face else
                "anime hand, five distinct fingers, natural thumb, clean contours, accurate finger joints")
        if repaint:
            text = repaint[0]
        elif not face:
            for gesture in ("peace sign", "waving", "friendly wave", "holding a folding fan"):
                if gesture in descriptions[slot].lower():
                    text += ", " + gesture
                    break
        base = 110 + index * 10

        def node(offset, name, **inputs):
            key = str(base + offset)
            graph[key] = {"class_type": name, "inputs": inputs}
            return [key, 0]

        crop = node(0, "ImageCrop", image=current, width=side, height=side, x=x, y=y)
        large = node(1, "ImageScale", image=crop, upscale_method="lanczos", crop="disabled",
                     width=640, height=640)
        latent = node(2, "VAEEncode", pixels=large, vae=["3", 0])
        model = graph["7"]["inputs"]["model"]
        if face and bindings and bindings[slot]:
            binding = bindings[slot]
            key = str(300 + slot)
            graph[key] = {"class_type": "LoraLoaderModelOnly", "inputs": {
                "model": model, "lora_name": binding["lora"], "strength_model": binding["strength"],
            }}
            model = [key, 0]
            text = ", ".join(filter(None, (binding["trigger"], text)))
        condition = node(3, "CLIPTextEncode", clip=["2", 0], text=text)
        sample = node(4, "KSampler", model=model, positive=condition,
                      negative=["5", 0], latent_image=latent, seed=(seed + index) % 2**64,
                      steps=16 if repaint else 10, cfg=graph["7"]["inputs"]["cfg"], sampler_name="euler",
                      scheduler="simple", denoise=repaint[1] if repaint else 0.22 if face else 0.43)
        decoded = node(5, "VAEDecode", samples=sample, vae=["3", 0])
        patch = node(6, "ImageScale", image=decoded, upscale_method="lanczos", crop="disabled",
                     width=side, height=side)
        mask = node(7, "SolidMask", value=1.0, width=side, height=side)
        edge = side // (8 if repaint else 4)
        soft = node(8, "FeatherMask", mask=mask, left=edge, right=edge, top=edge, bottom=edge)
        current = node(9, "ImageCompositeMasked", destination=current, source=patch, mask=soft,
                       x=x, y=y, resize_source=False)
    graph["9"]["inputs"].update(images=current, filename_prefix="NekoCanvas_Edit" if repaint else "NekoCanvas_Detail")
