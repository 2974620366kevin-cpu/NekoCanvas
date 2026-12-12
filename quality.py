"""Optional ComfyUI graph stages using core nodes only."""


def regional_guidance(graph, prompts, second=False):
    # Keep the complete scene as the main condition across the whole canvas.
    positive = ["4", 0]
    count = len(prompts)
    size = graph["12" if second else "6"]["inputs"]
    width = size["width"] // count
    for index, prompt in enumerate(prompts):
        encode, area, combine = (str((50 if second else 20) + 3 * index + offset) for offset in range(3))
        graph[encode] = {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": prompt}}
        graph[area] = {"class_type": "ConditioningSetArea", "inputs": {
            "conditioning": [encode, 0], "width": width, "height": size["height"],
            "x": index * width, "y": 0, "strength": 0.38,
        }}
        graph[combine] = {"class_type": "ConditioningCombine", "inputs": {
            "conditioning_1": positive, "conditioning_2": [area, 0],
        }}
        positive = [combine, 0]
    graph["13" if second else "7"]["inputs"]["positive"] = positive


def refine(graph):
    size = graph["6"]["inputs"]
    graph["12"] = {"class_type": "LatentUpscale", "inputs": {
        "samples": ["7", 0], "upscale_method": "bislerp", "crop": "disabled",
        "width": size["width"] * 4 // 3, "height": size["height"] * 4 // 3,
    }}
    graph["13"] = {"class_type": "KSampler", "inputs": {
        **graph["7"]["inputs"], "latent_image": ["12", 0],
        "steps": 12, "denoise": 0.23,
    }}
    regions = [node["inputs"]["text"] for k,node in graph.items()
               if 20 <= int(k) < 40 and node["class_type"] == "CLIPTextEncode"]
    if regions:
        regional_guidance(graph, regions, second=True)
    graph["8"] = {"class_type": "VAEDecodeTiled", "inputs": {
        "samples": ["13", 0], "vae": ["3", 0], "tile_size": 512, "overlap": 64,
        "temporal_size": 64, "temporal_overlap": 8,
    }}
