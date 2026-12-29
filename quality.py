"""Optional ComfyUI graph stages using core nodes only."""


def layout_edges(count, splits=None):
    if not splits:
        return [i/count for i in range(count+1)]
    if not isinstance(splits,list) or len(splits)!=count-1 or any(type(x)!=int for x in splits):
        raise ValueError("请重新设置人物分区")
    edges=[0,*splits,100]
    if any(b-a<16 for a,b in zip(edges,edges[1:])):
        raise ValueError("人物分区过窄，请重新设置")
    return [x/100 for x in edges]


def regional_guidance(graph, prompts, second=False, splits=None, strength=0.38, end=1.0):
    # Keep the complete scene as the main condition across the whole canvas.
    positive = ["4", 0]
    clip_src = graph.get("4", {}).get("inputs", {}).get("clip", ["2", 0])
    count = len(prompts)
    size = graph["12" if second else "6"]["inputs"]
    boundaries = [round(size["width"]*x/16)*16 for x in layout_edges(count,splits)]
    for index, prompt in enumerate(prompts):
        encode, area, combine = (str((50 if second else 20) + 3 * index + offset) for offset in range(3))
        graph[encode] = {"class_type": "CLIPTextEncode", "inputs": {"clip": clip_src, "text": prompt}}
        graph[area] = {"class_type": "ConditioningSetArea", "inputs": {
            "conditioning": [encode, 0], "width": boundaries[index+1]-boundaries[index], "height": size["height"],
            "x": boundaries[index], "y": 0, "strength": float(strength),
        }}
        cond2 = [area, 0]
        if not second and float(end) < 1.0:
            timer = str(80 + index)
            graph[timer] = {"class_type": "ConditioningSetTimestepRange", "inputs": {
                "conditioning": [area, 0], "start": 0.0, "end": max(0.3, min(1.0, float(end))),
            }}
            cond2 = [timer, 0]
        graph[combine] = {"class_type": "ConditioningCombine", "inputs": {
            "conditioning_1": positive, "conditioning_2": cond2,
        }}
        positive = [combine, 0]
    graph["13" if second else "7"]["inputs"]["positive"] = positive


def structural_anchor(graph, anchor_prompt, end=0.45):
    """Inject a concise Qwen structural anchor during early denoising steps (0.0 -> end)."""
    text = (anchor_prompt or "").strip()
    if not text:
        return
    clip_src = graph.get("4", {}).get("inputs", {}).get("clip", ["2", 0])
    graph["70"] = {"class_type": "CLIPTextEncode", "inputs": {"clip": clip_src, "text": text}}
    graph["71"] = {"class_type": "ConditioningSetTimestepRange", "inputs": {
        "conditioning": ["70", 0], "start": 0.0, "end": max(0.2, min(0.85, float(end))),
    }}
    graph["72"] = {"class_type": "ConditioningCombine", "inputs": {
        "conditioning_1": graph["7"]["inputs"]["positive"], "conditioning_2": ["71", 0],
    }}
    graph["7"]["inputs"]["positive"] = ["72", 0]


def soft_regional_anchor(graph, prompts, strength=0.45, end=0.55):
    """Apply gentle overlapping 2- or 3-person area hints during early steps only.

    2-person zones: 0..56%, 44..100% (nodes 90-97).
    3-person zones: 0..39%, 30..70%, 61..100% (nodes 90-97, 200-203 — avoiding 100-114).
    """
    if len(prompts) not in (2, 3) or "6" not in graph or "7" not in graph:
        return
    clip_src = graph.get("4", {}).get("inputs", {}).get("clip", ["2", 0])
    width = graph["6"]["inputs"]["width"]
    height = graph["6"]["inputs"]["height"]
    if len(prompts) == 2:
        left_w = max(16, min(width, round(width * 0.56 / 16) * 16))
        right_x = max(0, min(width - 16, round(width * 0.44 / 16) * 16))
        right_w = max(16, width - right_x)
        zones = ((90, 0, left_w, prompts[0]), (94, right_x, right_w, prompts[1]))
    else:
        w0 = max(16, min(width, round(width * 0.39 / 16) * 16))
        x1 = max(0, min(width - 16, round(width * 0.30 / 16) * 16))
        w1 = max(16, min(width - x1, round(width * 0.40 / 16) * 16))
        x2 = max(0, min(width - 16, round(width * 0.61 / 16) * 16))
        w2 = max(16, width - x2)
        zones = ((90, 0, w0, prompts[0]), (94, x1, w1, prompts[1]), (200, x2, w2, prompts[2]))
    positive = graph["7"]["inputs"]["positive"]
    t_end = max(0.2, min(0.75, float(end)))
    s_val = max(0.05, min(0.6, float(strength)))
    for base, x, w, text in zones:
        enc, area, timer, comb = (str(base + off) for off in range(4))
        graph[enc] = {"class_type": "CLIPTextEncode", "inputs": {"clip": clip_src, "text": text}}
        graph[area] = {"class_type": "ConditioningSetArea", "inputs": {
            "conditioning": [enc, 0], "width": w, "height": height,
            "x": x, "y": 0, "strength": s_val,
        }}
        graph[timer] = {"class_type": "ConditioningSetTimestepRange", "inputs": {
            "conditioning": [area, 0], "start": 0.0, "end": t_end,
        }}
        graph[comb] = {"class_type": "ConditioningCombine", "inputs": {
            "conditioning_1": positive, "conditioning_2": [timer, 0],
        }}
        positive = [comb, 0]
    graph["7"]["inputs"]["positive"] = positive


def refine(graph,splits=None):
    size = graph["6"]["inputs"]
    graph["12"] = {"class_type": "LatentUpscale", "inputs": {
        "samples": ["7", 0], "upscale_method": "bislerp", "crop": "disabled",
        "width": round(size["width"] * 4 / 3 / 16) * 16, "height": round(size["height"] * 4 / 3 / 16) * 16,
    }}
    graph["13"] = {"class_type": "KSampler", "inputs": {
        **graph["7"]["inputs"], "latent_image": ["12", 0],
        "steps": 12, "denoise": 0.23,
    }}
    regions = [node["inputs"]["text"] for k,node in graph.items()
               if 20 <= int(k) < 40 and node["class_type"] == "CLIPTextEncode"]
    if regions:
        regional_guidance(graph, regions, second=True, splits=splits)
    graph["8"] = {"class_type": "VAEDecodeTiled", "inputs": {
        "samples": ["13", 0], "vae": ["3", 0], "tile_size": 512, "overlap": 64,
        "temporal_size": 64, "temporal_overlap": 8,
    }}
