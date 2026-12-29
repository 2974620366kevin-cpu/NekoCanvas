"""Tests for NekoCanvas v2.6.0: smart LoRA inspection, domestic mirrors, multi-LoRA, RescaleCFG, @artist & localized actions."""
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image
from safetensors.numpy import save_file

import anima_prompt as a
import catalog
import detailer
import packs
import pose_edit
import qwen_bridge as qb
import workbench as w


class V26CatalogTests(unittest.TestCase):
    def test_inspect_lora_architecture_and_metadata(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Valid Anima 28-block with ss_tag_frequency & CLIP adapter key
            anima = root / "sakiko_style.safetensors"
            save_file(
                {
                    "lora_unet_blocks_0_cross_attn_q.lora_up.weight": np.ones((2, 2), dtype=np.float32),
                    "lora_unet_blocks_27_mlp_layer1.lora_up.weight": np.ones((2, 2), dtype=np.float32),
                    "llm_adapter_0.lora_up.weight": np.ones((2, 2), dtype=np.float32),
                },
                str(anima),
                metadata={
                    "modelspec.architecture": "anima-preview/lora",
                    "modelspec.title": "Sakiko Style",
                    "ss_tag_frequency": json.dumps({
                        "set1": {"1girl": 50, "solo": 49, "\ufeffsafe": 48, "sakiko_custom": 40, "ribbon_motif": 25}
                    }),
                },
            )
            info = catalog.inspect_lora(anima)
            self.assertTrue(info["compatible"])
            self.assertEqual(info["architecture"], "Anima")
            self.assertTrue(info["needs_clip"])
            self.assertEqual(info["category"], "画风")
            self.assertEqual(info["suggested_triggers"][:2], ["sakiko_custom", "ribbon_motif"])

            # Incompatible SDXL
            sdxl = root / "bad_sdxl.safetensors"
            save_file(
                {"lora_unet_down_blocks_0.lora_up.weight": np.ones((2, 2), dtype=np.float32)},
                str(sdxl),
                metadata={"modelspec.architecture": "stable-diffusion-xl-v1-base"},
            )
            self.assertFalse(catalog.inspect_lora(sdxl)["compatible"])
            with self.assertRaisesRegex(ValueError, "SDXL"):
                catalog.check_weights(sdxl)

            # Incompatible SD1.5
            sd15 = root / "bad_sd15.safetensors"
            save_file({"lora_te_text_model_encoder_layers_0.lora_up.weight": np.ones((2, 2), dtype=np.float32)}, str(sd15))
            self.assertEqual(catalog.inspect_lora(sd15)["architecture"], "SD1.5")

            # Incompatible Flux
            flux = root / "bad_flux.safetensors"
            save_file({"lora_unet_double_blocks_0.lora_up.weight": np.ones((2, 2), dtype=np.float32)}, str(flux))
            self.assertEqual(catalog.inspect_lora(flux)["architecture"], "Flux")

            # Incompatible Anima 2.9B (40-block)
            b40 = root / "bad_29b.safetensors"
            save_file({"lora_unet_blocks_30_cross_attn_q.lora_up.weight": np.ones((2, 2), dtype=np.float32)}, str(b40))
            self.assertFalse(catalog.inspect_lora(b40)["compatible"])
            self.assertIn("40", catalog.inspect_lora(b40)["architecture"])

    def test_featured_channels_and_modelscope_parse(self):
        cn_packs = packs.featured("cn")
        self.assertGreaterEqual(len(cn_packs), 7)
        self.assertTrue(any("modelscope.cn" in p.url for p in cn_packs))
        self.assertTrue(any("hf-mirror.com" in p.url for p in cn_packs))
        gl_packs = packs.featured("global")
        self.assertTrue(any("huggingface.co" in p.url for p in gl_packs))

        ms_payload = {
            "Data": {
                "Files": [
                    {
                        "Path": "style/sample_anima.safetensors",
                        "Name": "sample_anima.safetensors",
                        "Size": 5000000,
                        "Sha256": "a" * 64,
                    }
                ]
            }
        }
        with patch.object(catalog, "get_json", return_value=ms_payload):
            found = catalog.search("https://modelscope.cn/models/user/my-anima-lora")
            self.assertEqual(len(found), 1)
            self.assertEqual(found[0].provider, "modelscope")
            self.assertIn("resolve/master/style/sample_anima.safetensors", found[0].url)

    def test_hf_mirror_keyword_search_and_hash_lookup(self):
        repo_list = [{"id": "author/anima-watercolor-lora"}]
        repo_detail = {
            "sha": "1" * 40,
            "tags": ["anima", "lora"],
            "siblings": [
                {
                    "rfilename": "watercolor_anima.safetensors",
                    "lfs": {"size": 2000000, "sha256": "b" * 64},
                }
            ],
        }

        def fake_get(url, **kwargs):
            if "/api/models?" in url or url.endswith("/api/models"):
                return repo_list
            return repo_detail

        with patch.object(catalog, "get_json", side_effect=fake_get):
            res = catalog.search("watercolor", channel="hf-mirror")
            self.assertEqual(len(res), 1)
            self.assertEqual(res[0].provider, "hf-mirror")
            self.assertTrue(res[0].url.startswith("https://hf-mirror.com/"))

        with patch.object(catalog, "get_json", return_value={
            "id": 99, "modelId": 12, "baseModel": "Anima",
            "trainedWords": ["mimo_trig"], "model": {"id": 12, "name": "Mimo Style"},
            "images": [{"nsfwLevel": 1, "url": "https://image.civitai.com/x.png"}],
        }):
            hit = catalog.lookup_by_hash("c" * 64)
            self.assertEqual(hit["words"], ["mimo_trig"])
            self.assertEqual(hit["title"], "Mimo Style")

        with patch.object(catalog, "get_json", side_effect=RuntimeError("offline")):
            self.assertIsNone(catalog.lookup_by_hash("c" * 64))


class V26GraphAndStyleTests(unittest.TestCase):
    def test_artist_deconfliction_and_wave_gaze_negatives(self):
        pos, neg, _ = a.compile_prompt(
            "@mimoza, 丰川祥子, upper body, friendly wave",
            lambda _: None,
            mode=a.FINE,
            preset=a.CUSTOM,
        )
        self.assertNotIn("score_9", pos)
        self.assertNotIn("painterly anime illustration", pos)
        self.assertIn("@mimoza", pos)
        self.assertIn("both hands raised", neg)
        self.assertIn("fused fingers", neg)

        # Without @artist or style LoRA, legacy POSITIVE_DEFAULT stays intact
        pos_plain, _, _ = a.compile_prompt("丰川祥子, upper body", lambda _: None, mode=a.FINE, preset=a.CUSTOM)
        self.assertIn("score_9", pos_plain)

    def test_multi_lora_stack_and_rescalecfg(self):
        with TemporaryDirectory() as tmp:
            install = Path(tmp)
            (install / "models" / "diffusion_models").mkdir(parents=True)
            (install / "models" / "diffusion_models" / a.FINE_MODEL).touch()
            (install / "models" / "loras").mkdir(parents=True)
            for name in ("boost.safetensors", "style.safetensors", "char.safetensors"):
                (install / "models" / "loras" / name).touch()

            captured = {}

            def fake_render(wf, *args, **kwargs):
                captured["wf"] = wf
                return install / "out.png"

            def fake_needs_clip(name):
                return name == "char.safetensors"

            with patch.object(a, "INSTALL", install), \
                 patch.object(a, "start_comfy"), \
                 patch.object(a, "render", side_effect=fake_render), \
                 patch.object(a, "_lora_needs_clip", side_effect=fake_needs_clip):
                a.generate(
                    "togawa sakiko",
                    lambda _: None,
                    mode=a.FINE,
                    preset=a.CUSTOM,
                    loras=[
                        {"name": "char.safetensors", "strength": 0.75, "trigger": "sakiko_tr", "kind": "角色"},
                        {"name": "style.safetensors", "strength": 0.6, "trigger": "sty_tr", "kind": "画风"},
                        {"name": "boost.safetensors", "strength": 0.45, "trigger": "", "kind": "增强"},
                    ],
                    rescale_cfg=True,
                )
            wf = captured["wf"]
            # Order: detail(14) -> style(16) -> char(17, full LoraLoader) -> RescaleCFG(18) -> KSampler(7) (default full-scene excludes CFGZeroStar)
            self.assertEqual(wf["14"]["class_type"], "LoraLoaderModelOnly")
            self.assertEqual(wf["14"]["inputs"]["lora_name"], "boost.safetensors")
            self.assertEqual(wf["16"]["class_type"], "LoraLoaderModelOnly")
            self.assertEqual(wf["16"]["inputs"]["lora_name"], "style.safetensors")
            self.assertEqual(wf["17"]["class_type"], "LoraLoader")
            self.assertEqual(wf["17"]["inputs"]["lora_name"], "char.safetensors")
            self.assertEqual(wf["18"]["class_type"], "RescaleCFG")
            self.assertEqual(wf["18"]["inputs"]["model"], ["17", 0])
            self.assertEqual(wf["18"]["inputs"]["multiplier"], 0.7)
            self.assertNotIn("40", wf)
            self.assertEqual(wf["7"]["inputs"]["model"], ["18", 0])
            self.assertEqual(wf["4"]["inputs"]["clip"], ["17", 1])
            self.assertEqual(wf["5"]["inputs"]["clip"], ["17", 1])
            # Style LoRA strips score_9
            self.assertNotIn("score_9", wf["4"]["inputs"]["text"])
            self.assertIn("sakiko_tr", wf["4"]["inputs"]["text"])

            # Verify explicit cfg_zero_star=True replaces RescaleCFG(18) instead of stacking both
            with patch.object(a, "INSTALL", install), \
                 patch.object(a, "start_comfy"), \
                 patch.object(a, "render", side_effect=fake_render):
                a.generate("togawa sakiko", lambda _: None, mode=a.FINE, preset=a.CUSTOM, rescale_cfg=True, cfg_zero_star=True)
            self.assertNotIn("18", captured["wf"])
            self.assertEqual(captured["wf"]["40"]["class_type"], "CFGZeroStar")
            self.assertEqual(captured["wf"]["40"]["inputs"]["model"], ["1", 0])
            self.assertEqual(captured["wf"]["7"]["inputs"]["model"], ["40", 0])

            # Verify localized patch with default cfg_zero_star=None mounts CFGZeroStar(40) -> DifferentialDiffusion(42)
            base_png = install / "base.png"
            mask_png = install / "mask.png"
            Image.new("RGB", (64, 64), "white").save(base_png)
            Image.new("RGB", (64, 64), "white").save(mask_png)
            with patch.object(a, "INSTALL", install), \
                 patch.object(a, "REFERENCE_INPUT", install), \
                 patch.object(a, "start_comfy"), \
                 patch.object(a, "run_workflow", side_effect=fake_render):
                a.generate("waving", lambda _: None, mode=a.FINE, preset=a.CUSTOM, patch=(base_png, (32, 32, 64), 0.7, mask_png))
            self.assertNotIn("18", captured["wf"])
            self.assertEqual(captured["wf"]["40"]["class_type"], "CFGZeroStar")
            self.assertEqual(captured["wf"]["42"]["class_type"], "DifferentialDiffusion")
            self.assertEqual(captured["wf"]["42"]["inputs"]["model"], ["40", 0])

    def test_soft_regional_anchor_and_latent_differential_mask(self):
        import quality
        graph = {
            "4": {"inputs": {"clip": ["2", 0]}},
            "6": {"inputs": {"width": 1440, "height": 960}},
            "7": {"inputs": {"positive": ["4", 0]}},
        }
        quality.soft_regional_anchor(graph, ["left person", "right person"])
        # Nodes 90-97 added with tuned 0.45 / 0.55 defaults, 20-39 untouched
        self.assertEqual(graph["91"]["inputs"]["x"], 0)
        self.assertGreater(graph["91"]["inputs"]["width"], 720)
        self.assertEqual(graph["91"]["inputs"]["strength"], 0.45)
        self.assertLess(graph["95"]["inputs"]["x"], 720)
        self.assertEqual(graph["92"]["inputs"]["end"], 0.55)
        self.assertEqual(graph["96"]["inputs"]["end"], 0.55)
        self.assertEqual(graph["7"]["inputs"]["positive"], ["97", 0])
        self.assertNotIn("20", graph)

        bp = qb.build_blueprint({
            "cast": [["邦邦 · 丰川祥子", "", "", ""], ["邦邦 · 千早爱音", "", "", ""]],
            "subjectDetails": {"邦邦 · 丰川祥子": "red sweater", "邦邦 · 千早爱音": "blue dress"},
            "choices": {}, "interaction": "各自动作", "regional": False,
        }, w.CAT, w.a.CHARACTERS)
        self.assertTrue(bp["soft_regions"])
        self.assertEqual(bp["soft_region_strength"], 0.45)
        self.assertEqual(bp["soft_region_end"], 0.55)

        dgraph = {
            "4": {"inputs": {"clip": ["2", 0]}},
            "5": {"inputs": {"text": "worst quality"}},
            "7": {"inputs": {"model": ["40", 0], "cfg": 4, "sampler_name": "er_sde"}},
            "9": {"inputs": {}},
            "42": {"class_type": "DifferentialDiffusion", "inputs": {"model": ["40", 0], "strength": 1.0}},
        }
        detailer.local_pass(
            dgraph, Image.new("RGB", (1440, 960), "white"),
            [("manual", (1050, 420, 640))], ["waving"], 42, (),
            repaint=("waving", 0.7), mask_image="edit-1/mask.png", diff_model=["42", 0],
        )
        self.assertEqual(dgraph["101"]["class_type"], "LoadImage")
        self.assertEqual(dgraph["103"]["class_type"], "ImageToMask")
        self.assertEqual(dgraph["104"]["class_type"], "SetLatentNoiseMask")
        self.assertEqual(dgraph["114"]["inputs"]["latent_image"], ["104", 0])
        self.assertEqual(dgraph["114"]["inputs"]["model"], ["42", 0])

    def test_rescue_missing_semantics_and_scene_cleanup(self):
        plan = {
            "cast": [["邦邦 · 丰川祥子", "", "", ""], ["邦邦 · 千早爱音", "", "", ""]],
            "layers": {"场景": "two people in a quiet cafe"},
            "subjectDetails": {"邦邦 · 丰川祥子": "red sweater"},
            "choices": {},
            "framing": "upper body",
        }
        qb.rescue_missing_semantics("丰川祥子和爱音在黄昏逆光的咖啡馆，烟花夜空，不要下雨", plan)
        self.assertEqual(plan["layers"]["场景"], "a quiet cafe")
        self.assertIn("fireworks", plan["layers"]["光线"])
        self.assertIn("backlighting", plan["layers"]["光线"])
        self.assertNotIn("rain", plan["layers"]["光线"])

    def test_detailer_respects_reading_downward_gaze(self):
        graph = {
            "4": {"inputs": {"clip": ["17", 1]}},
            "5": {"inputs": {"text": "worst quality"}},
            "7": {"inputs": {"model": ["18", 0], "cfg": 4, "sampler_name": "er_sde"}},
            "9": {"inputs": {}},
        }
        img = Image.new("RGB", (800, 600), "white")
        detailer.local_pass(graph, img, [("face", (200, 200, 140))], ["reading a book, looking down"], 1, ())
        self.assertEqual(graph["113"]["inputs"]["clip"], ["17", 1])
        self.assertIn("lowered gaze", graph["113"]["inputs"]["text"])
        self.assertEqual(graph["114"]["inputs"]["negative"], ["350", 0])
        self.assertIn("looking at viewer", graph["350"]["inputs"]["text"])


class V26PoseEditAndBridgeTests(unittest.TestCase):
    pair = {
        "cast": [["邦邦 · 丰川祥子", "", "", ""], ["邦邦 · 千早爱音", "", "", ""]],
        "interaction": "各自动作",
        "blueprint": {
            "setting": "quiet cafe beside window",
            "lighting": "warm morning light",
            "subjects": [
                {"tag": "togawa sakiko", "features": "pale blue hair", "outfit": "white sweater", "pose": "holding a cup of hot coffee"},
                {"tag": "chihaya anon", "features": "pink hair", "outfit": "green jacket", "pose": "reading a book"},
            ],
        },
    }

    def test_localized_action_routing_and_strict_mask(self):
        # Preserve legacy contracts
        self.assertIsNone(pose_edit.intent("右边改成挥手，其他不变", self.pair))
        with self.assertRaises(ValueError):
            pose_edit.intent("只改她的头发，其他地方不要动", self.pair)

        # New explicit localized action routing by character name & side
        ed = pose_edit.intent("只改爱音的动作，改成挥手", self.pair)
        self.assertEqual(ed["kind"], "action")
        self.assertEqual(ed["side"], "right")
        self.assertEqual(ed["action_zh"], "挥手")

        ed2 = pose_edit.intent("局部重绘左边比耶", self.pair)
        self.assertEqual(ed2["kind"], "action")
        self.assertEqual(ed2["side"], "left")

        # Hard pixel boundary on opposite character
        img = Image.new("RGB", (800, 600), "white")
        right_box = (600, 310, 360)
        left_face = (220, 220, 120)
        _, mask = pose_edit.region(img, right_box, "action", [left_face], side="right")
        arr = np.asarray(mask)
        self.assertTrue(arr[:, 450:].any())
        self.assertFalse(arr[:, :400].any())

        # Prompt cleans up old book prop when switching to waving and includes quality tags
        pos, neg, strength = pose_edit._action_prompt(ed)
        self.assertIn("masterpiece, best quality", pos)
        self.assertIn("chihaya anon", pos)
        self.assertIn("waving", pos)
        self.assertIn("palm facing viewer", pos)
        self.assertIn("book", neg)
        self.assertIn("seam", neg)
        self.assertGreater(strength, 0.5)

        # Ensure feathered mask tapers smoothly instead of jumping straight to 255 at the boundary
        edge_col = arr[:, 400]
        self.assertEqual(int(edge_col.max()), 0)

    def test_director_style_shortcuts_and_highfive_neg(self):
        import director
        parsed = director.parse("丰川祥子在图书馆微笑挥手，半身，用甜美柔彩画风", w.CAT, w.a.CHARACTERS, w.a.PAIR_ACTIONS)
        self.assertEqual(parsed["choices"]["画风"], "轻画风 · 甜美柔彩 (@mimoza)")
        self.assertNotIn("甜美柔彩", parsed["text"])
        pos, neg, _ = a.compile_prompt(
            "summer festival fireworks",
            lambda _: None,
            cast=[("togawa sakiko", "", "", ""), ("chihaya anon", "", "", "")],
            interaction="双人 · 击掌",
            mode=a.FINE,
        )
        self.assertIn("third person", neg)
        self.assertIn("background people", neg)

    def test_blueprint_gaze_and_pose_only_anchor(self):
        plan = dict(
            self.pair,
            _pose_only_revision=True,
            layers={"光线": "warm morning light"},
            subjectDetails={
                "邦邦 · 丰川祥子": "white sweater, holding a hot coffee",
                "邦邦 · 千早爱音": "green jacket, reading a book",
            },
        )
        bp = qb.build_blueprint(plan, w.CAT, w.a.CHARACTERS)
        self.assertEqual(bp["anchor_end"], 0.50)
        self.assertIn("eyes focused down", bp["subjects"][1]["pose"])
        self.assertIn("warm morning light", bp["anchor"])

    @unittest.skipUnless(shutil.which("node"), "Node required")
    def test_chat_v26_commands_and_html(self):
        root = Path(__file__).resolve().parent
        html = (root / "room.html").read_text("utf8")
        self.assertIn('id="styleCapsule"', html)
        for banned in ("duetPicker", "renderMode", "checkArt", "ideaList"):
            self.assertNotIn(banned, html)
        script = (root / "room.js").read_text("utf8")
        logic = script[script.index("function readTurn"):script.index("async function sendWish")]
        subprocess.run(
            ["node", "-"],
            input=logic + r"""
const assert=require('node:assert/strict'), L=(zh,en)=>zh;
const c={plan:{id:1}}, t={turns:[c]};
assert.equal(readTurn(t,'修一下手').upgrade.hand,true);
assert.equal(readTurn(t,'关闭增强包').clearLoras,true);
assert.equal(readTurn(t,'关闭画风').setStyle,'');
""",
            encoding="utf8",
            check=True,
        )

    def test_chat_prefs_hash_refresh_and_merged_script(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            prefs_file = root / "preferences.json"
            loras_dir = root / "loras"
            loras_dir.mkdir()
            lora_file = loras_dir / "sample_style.safetensors"
            save_file(
                {"lora_unet_blocks_0_cross_attn_q.lora_up.weight": np.ones((2, 2), dtype=np.float32)},
                str(lora_file),
            )
            with patch.object(w, "PREFS", prefs_file), \
                 patch.object(w, "LORAS", loras_dir), \
                 patch.object(catalog, "INDEX", root / "pack-library.json"):
                desk = w.Desktop()
                saved = desk.save_chat_prefs({
                    "style": "轻画风 · 甜美柔彩 (@mimoza)",
                    "quality": "高清细化",
                    "aspect": "wide",
                    "rescaleCfg": False,
                    "autoHand": True,
                    "loras": [
                        {"name": "sample_style.safetensors", "strength": 1.8, "trigger": "trig", "kind": "画风"},
                        {"name": "missing.safetensors", "strength": 0.5},
                    ],
                })
                self.assertEqual(saved["quality"], "高清细化")
                self.assertEqual(saved["aspect"], "wide")
                self.assertEqual(len(saved["loras"]), 1)
                self.assertEqual(saved["loras"][0]["strength"], 1.5)
                self.assertEqual(desk.init()["chatPrefs"]["style"], "轻画风 · 甜美柔彩 (@mimoza)")

                # refresh_pack_hash hit
                with patch.object(catalog, "lookup_by_hash", return_value={
                    "title": "Sample Style", "words": ["sample_tr"], "source": "https://civitai.com/models/1"
                }):
                    res = desk.refresh_pack_hash("sample_style.safetensors")
                    self.assertTrue(res["found"])
                    self.assertEqual(res["packMeta"]["sample_style.safetensors"]["keyword"], "sample_tr")

                # refresh_pack_hash offline miss
                with patch.object(catalog, "lookup_by_hash", return_value=None):
                    self.assertFalse(desk.refresh_pack_hash("sample_style.safetensors")["found"])

        # Verify complete inline HTML assembly and merged <script> syntax via Node
        app_root = Path(__file__).resolve().parent
        html = (app_root / "ui.html").read_text("utf8")
        for filename in ("ui.css", "ui.js", "welcome.js", "cards.js", "studio15.js", "room.js", "room.css", "room.html"):
            html = html.replace("{{" + filename + "}}", (app_root / filename).read_text("utf8"))
        self.assertNotIn("{{", html)
        if shutil.which("node"):
            import re
            m = re.search(r"<script>(.*)</script>", html, re.S)
            self.assertIsNotNone(m)
            with TemporaryDirectory() as tmp:
                bundle = Path(tmp) / "bundle.js"
                bundle.write_text(m.group(1), encoding="utf8")
                subprocess.run(["node", "--check", str(bundle)], check=True)

    def test_complex_actions_duet_framing_and_local_specs(self):
        import local_writer as lw
        desk = w.Desktop()

        # 1. Six new complex duet interactions keep regional=False, soft_regions=False, anchor_end=0.52
        with patch.object(lw, "installed", return_value=False), \
             patch.object(a, "translate_caption", side_effect=lambda s, *_: s), \
             patch.object(lw, "infer", side_effect=lambda folder, size, s: {
                 "在公园": "in a park", "在咖啡馆": "in a cafe",
                 "穿蓝白连衣裙在海边": "blue and white dress at the beach",
             }.get(s, "blue and white dress at the beach, dynamic mid-air jump, both feet off the ground")):
            for phrase, expected_inter, neg_token in (
                ("丰川祥子和千早爱音在公园拥抱", "双人 · 拥抱", "fused limbs"),
                ("丰川祥子和千早爱音背靠背站着", "双人 · 背靠背", "wide gap"),
                ("丰川祥子和千早爱音在咖啡馆碰杯干杯", "双人 · 干杯碰杯", "spilled drink"),
                ("丰川祥子和千早爱音靠肩小憩", "双人 · 靠肩小憩", "wide gap"),
                ("丰川祥子和千早爱音牵手奔跑", "双人 · 牵手奔跑", "cut off feet"),
                ("丰川祥子和千早爱音一起自拍", "双人 · 一起自拍", "extra phones"),
            ):
                with self.subTest(phrase=phrase):
                    plan = lw.compose(".", "2", phrase, desk.direct, w.CAT, w.a.CHARACTERS)
                    self.assertEqual(plan["interaction"], expected_inter)
                    self.assertFalse(plan["regional"])
                    self.assertFalse(plan["blueprint"]["soft_regions"])
                    self.assertEqual(plan["blueprint"]["anchor_end"], 0.52)
                    cast_tags = [(w.CAT["角色"][r[0]], r[1], r[2], r[3]) for r in plan["cast"]]
                    pos, neg, _ = a.compile_prompt(
                        plan["text"], lambda _: None, mode=a.FINE,
                        cast=cast_tags,
                        interaction=plan["interaction"], blueprint=plan["blueprint"],
                    )
                    self.assertIn(neg_token, neg)
                    if expected_inter == "双人 · 牵手奔跑":
                        self.assertIn("full body", pos)
                        self.assertTrue(plan["blueprint"]["checklist"]["full_body"])

            # 2. Auto full-body framing for jumping, but explicit 半身 overrides it
            jump_plan = lw.compose(".", "2", "丰川祥子穿蓝白连衣裙在海边跳起来", desk.direct, w.CAT, w.a.CHARACTERS)
            self.assertIn("full body", jump_plan["framing"])
            self.assertTrue(jump_plan["blueprint"]["checklist"]["full_body"])
            self.assertEqual(jump_plan["blueprint"]["anchor_end"], 0.52)
            _, jump_neg, _ = a.compile_prompt(
                jump_plan["text"], lambda _: None, mode=a.FINE,
                selected_role=w.CAT["角色"]["邦邦 · 丰川祥子"], blueprint=jump_plan["blueprint"],
            )
            self.assertIn("standing on ground", jump_neg)

            half_jump = lw.compose(".", "2", "丰川祥子跳起来，半身", desk.direct, w.CAT, w.a.CHARACTERS)
            self.assertEqual(half_jump["framing"], "upper body")

        # 3. Complex asymmetric instrument duet keeps soft_regions=True, anchor_end=0.52 & instrument negatives
        inst_plan = {
            "cast": [["邦邦 · 丰川祥子", "", "", ""], ["邦邦 · 千早爱音", "演奏 · 弹钢琴", "", ""]],
            "subjectDetails": {"邦邦 · 丰川祥子": "black dress, playing violin", "邦邦 · 千早爱音": "white dress"},
            "choices": {"场景": "音乐教室"},
            "interaction": "各自动作",
            "regional": False,
            "layers": {"场景": "music room"},
            "text": "music room",
        }
        inst_bp = qb.build_blueprint(inst_plan, w.CAT, w.a.CHARACTERS)
        self.assertTrue(inst_bp["soft_regions"])
        self.assertEqual(inst_bp["anchor_end"], 0.52)
        _, inst_neg, _ = a.compile_prompt(
            "music room", lambda _: None, mode=a.FINE,
            cast=[("togawa sakiko", "", "", ""), ("chihaya anon", "", "", "")],
            blueprint=inst_bp,
        )
        self.assertIn("floating instrument", inst_neg)

        # 4. New localized actions & ACTION_SPECS + pure {'动作'} classification
        for zh, expected_word in (
            ("比心", "hand heart"),
            ("拿折扇", "folding fan"),
            ("整理头发", "behind one ear"),
            ("举相机", "camera"),
        ):
            ed = pose_edit.intent(f"只改爱音的动作，改成{zh}", self.pair, has_source=True)
            self.assertEqual(ed["action_zh"], zh)
            pos, neg, strength = pose_edit._action_prompt(ed)
            self.assertIn(expected_word, pos)
            self.assertIn("book", neg)
            self.assertGreaterEqual(strength, 0.64)
        for pose in pose_edit.ACTION_EN.values():
            with self.subTest(pose=pose):
                self.assertEqual(set(qb.subject_parts(pose)), {"动作"})

    def test_round7_anima_trio_soft_regions_and_qwen_sanitizer(self):
        import director
        import quality
        # 1. 3-person center ordering in director.parse
        parsed = director.parse(
            "右边是椎名立希穿黑色夹克，中间是千早爱音穿粉色外套，左边是长崎素世穿米色毛衣",
            w.CAT, w.a.CHARACTERS, w.a.PAIR_ACTIONS,
        )
        self.assertEqual(
            [row[0] for row in parsed["cast"]],
            ["邦邦 · 长崎素世", "邦邦 · 千早爱音", "邦邦 · 椎名立希"],
        )
        self.assertNotIn("中间", parsed["text"])

        # 2. 3-person soft_regional_anchor uses nodes 90-97 + 200-203 (never touches 100-114)
        graph = {
            "4": {"inputs": {"clip": ["2", 0]}},
            "6": {"inputs": {"width": 1536, "height": 864}},
            "7": {"inputs": {"positive": ["4", 0]}},
        }
        quality.soft_regional_anchor(graph, ["left", "center", "right"], strength=0.48, end=0.58)
        self.assertEqual(graph["91"]["inputs"]["x"], 0)
        self.assertGreater(graph["91"]["inputs"]["width"], 512)
        self.assertLess(graph["95"]["inputs"]["x"], 512)
        self.assertGreater(graph["201"]["inputs"]["x"], 800)
        self.assertNotIn("100", graph)
        self.assertEqual(graph["7"]["inputs"]["positive"], ["203", 0])

        # 3. sanitize_decomp fixes impossible verbs, fake interactions, and lighting contradictions
        cleaned = qb.sanitize_decomp("黄昏在海边拉小提琴", {
            "scene": "beach at dusk, bright daylight",
            "lighting": "warm sunset, bright daylight",
            "interaction": "Togawa Sakiko playing violin, Chihaya Anon playing piano",
            "subjects": {"Alice": "holding violin", "Bella": "holding piano"},
        })
        self.assertEqual(cleaned["subjects"]["Bella"], "playing piano")
        self.assertEqual(cleaned["interaction"], "")
        self.assertNotIn("bright daylight", cleaned["scene"])
        self.assertNotIn("bright daylight", cleaned["lighting"])

        # 4. build_blueprint applies post-adapter T5 emphasis (<=1.18) & 3-person soft_regions (0.48/0.58)
        trio_bp = qb.build_blueprint({
            "cast": [
                ["邦邦 · 长崎素世", "", "", ""],
                ["邦邦 · 千早爱音", "", "", ""],
                ["邦邦 · 椎名立希", "", "", ""],
            ],
            "subjectDetails": {
                "邦邦 · 长崎素世": "beige sweater, holding teacup",
                "邦邦 · 千早爱音": "pink jacket, making peace sign",
                "邦邦 · 椎名立希": "black jacket, arms crossed",
            },
            "choices": {"场景": "窗边咖啡馆"},
            "interaction": "各自动作",
            "regional": False,
        }, w.CAT, w.a.CHARACTERS)
        self.assertTrue(trio_bp["soft_regions"])
        self.assertEqual(trio_bp["soft_region_strength"], 0.48)
        self.assertEqual(trio_bp["soft_region_end"], 0.58)

        b2b_bp = qb.build_blueprint({
            "cast": [["邦邦 · 长崎素世", "", "", ""], ["邦邦 · 千早爱音", "", "", ""]],
            "subjectDetails": {"邦邦 · 长崎素世": "black cardigan", "邦邦 · 千早爱音": "pink sweater"},
            "choices": {},
            "interaction": "双人 · 背靠背",
            "regional": False,
        }, w.CAT, w.a.CHARACTERS)
        self.assertIn(":1.18)", b2b_bp["anchor"])
        self.assertFalse(b2b_bp["soft_regions"])

        # 5. 3-person auto canvas selects 1536x864 Fine and adds triptych negative
        with TemporaryDirectory() as tmp:
            install = Path(tmp)
            (install / "models" / "diffusion_models").mkdir(parents=True)
            (install / "models" / "diffusion_models" / a.FINE_MODEL).touch()
            captured = {}
            def fake_render(wf, *args, **kwargs):
                captured["wf"] = wf
                return install / "out.png"
            with patch.object(a, "INSTALL", install), \
                 patch.object(a, "start_comfy"), \
                 patch.object(a, "render", side_effect=fake_render):
                a.generate(
                    "cafe", lambda _: None, mode=a.FINE, preset=a.CUSTOM,
                    cast=[("nagasaki soyo", "", "", ""), ("chihaya anon", "", "", ""), ("shiina taki", "", "", "")],
                    blueprint=trio_bp,
                )
            self.assertEqual(captured["wf"]["6"]["inputs"]["width"], 1536)
            self.assertEqual(captured["wf"]["6"]["inputs"]["height"], 864)
            self.assertIn("triptych", captured["wf"]["5"]["inputs"]["text"])
            self.assertIn("203", captured["wf"])

    def test_round10_gaze_hair_lighting_and_trio_hand_guard(self):
        # 1. Hair color extraction never bleeds across comma chunks from eyes/hair clips
        self.assertEqual(qb._extract_hair_color("long pink hair, blue eyes, blue and yellow cube hair clips"), "pink")
        self.assertEqual(qb._extract_hair_color("short blue bob, yellow eyes"), "blue")
        self.assertEqual(qb._extract_hair_color("red hair, yellow-green eyes, side ponytail"), "red")
        self.assertEqual(qb._extract_hair_color("long pale mint-green hair, golden eyes"), "green")
        self.assertEqual(qb._extract_hair_color("short ash-gray bob, long side bangs, muted rose-gold eyes"), "gray")

        # 2. Back-to-back dual gaze preserved in main positive + anchor + anti-profile negatives + lighting dedupe
        b2b_plan = {
            "cast": [["邦邦 · 若叶睦", "", "", ""], ["邦邦 · 三角初华", "", "", ""]],
            "subjectDetails": {
                "邦邦 · 若叶睦": "white dress, looking back at the viewer",
                "邦邦 · 三角初华": "light blue shirt, looking back at the viewer",
            },
            "choices": {},
            "layers": {
                "场景": "sunflower field",
                "光线": "warm sunset backlighting, backlighting, luminous rim light on hair, golden hour backlighting, warm rim light, sunset glow",
            },
            "interaction": "双人 · 背靠背",
            "regional": False,
        }
        qb.reconcile_lighting_layers("夕阳逆光", b2b_plan)
        self.assertLessEqual(len(b2b_plan["layers"]["光线"].split(",")), 2)
        b2b_bp = qb.build_blueprint(b2b_plan, w.CAT, w.a.CHARACTERS)
        self.assertIn("both turning heads to look directly at the viewer", b2b_bp["anchor"])
        pos, neg, _ = a.compile_prompt(
            "sunflower field", lambda _: None, mode=a.FINE,
            cast=[(w.CAT["角色"]["邦邦 · 若叶睦"], "", "", ""), (w.CAT["角色"]["邦邦 · 三角初华"], "", "", "")],
            interaction="双人 · 背靠背", blueprint=b2b_bp,
        )
        self.assertIn("both looking at viewer", pos)
        self.assertIn("side profile", neg)

        # 3. 3-person bouquet upgrade, redundant wave-hand cleanup, edge margin & cropped-hand negative
        cleaned = qb.sanitize_decomp("喜多郁代手捧一束向日葵", {
            "subjects": {"Cara": "light blue dress, holding a sunflower"},
        })
        self.assertIn("bouquet of sunflowers with both hands", cleaned["subjects"]["Cara"])
        trio_bp = qb.build_blueprint({
            "cast": [
                ["孤独摇滚 · 后藤一里", "互动 · 挥手打招呼", "", ""],
                ["孤独摇滚 · 山田凉", "", "", ""],
                ["孤独摇滚 · 喜多郁代", "", "", ""],
            ],
            "source": "左边后藤一里挥手，中间山田凉抱胸，右边喜多郁代手捧一束向日葵",
            "subjectDetails": {
                "孤独摇滚 · 后藤一里": "pink jacket, waving right hand",
                "孤独摇滚 · 山田凉": "black shirt, arms crossed over chest",
                "孤独摇滚 · 喜多郁代": "light blue dress, holding a bouquet of sunflowers with both hands",
            },
            "choices": {}, "layers": {"场景": "park"}, "interaction": "各自动作", "regional": False,
        }, w.CAT, w.a.CHARACTERS)
        self.assertNotIn("waving right hand", trio_bp["subjects"][0]["pose"])
        self.assertIn("hand kept inside frame", trio_bp["subjects"][0]["pose"])
        trio_pos, trio_neg, _ = a.compile_prompt(
            "upper body. park", lambda _: None, mode=a.FINE,
            cast=[(w.CAT["角色"][s["role"]], "", "", "") for s in trio_bp["subjects"]],
            blueprint=trio_bp,
        )
        self.assertIn("space on left and right margins", trio_pos)
        self.assertIn("cropped hand", trio_neg)

        # 4. _trio_region masks out protruding neighbor hand straddling boundary
        im = Image.new("RGB", (900, 600))
        faces = [(150, 160, 180), (450, 160, 180), (750, 160, 180)]
        edit = dict(side="center", kind="action")
        _, mask_plain, _ = pose_edit._trio_region(im, faces, edit)
        # Hand centered at x=605 (>= hi=600), y=310, size=120 protrudes left into center slot;
        # target's own hand inside center slot (x=545) must NOT be hollowed out.
        _, mask_guard, _ = pose_edit._trio_region(im, faces, edit, hands=[(605, 310, 120), (545, 310, 120)])
        self.assertEqual(mask_guard.getpixel((595, 310)), 0)
        self.assertGreater(mask_guard.getpixel((500, 310)), 0)
        self.assertIsNotNone(mask_guard.getbbox())
        self.assertLessEqual(
            int((np.asarray(mask_guard) > 0).sum()),
            int((np.asarray(mask_plain) > 0).sum()),
        )

        # 5. 3-person hair-color permutation audit warns without auto-repair patch
        obs = {
            "people": 3,
            "left_obs": "red hair, pink jacket, waving",
            "center_obs": "pink hair, black shirt, arms crossed",
            "right_obs": "blue hair, light blue dress, sunflowers",
        }
        audit = qb.audit_observation(trio_bp, obs)
        self.assertTrue(any("互换" in p for p in audit["problems"]))
        self.assertIsNone(qb.build_repair_patch(trio_bp, audit))

    def test_round12_bottom_mask_arms_crossed_and_desk_prop_segmentation(self):
        # 1. region() keeps bottom rows near 255 when crop reaches image bottom edge
        img = Image.new("RGB", (1536, 864), "white")
        box = (764, 495, 738)
        _, mask = pose_edit.region(img, box, "action", [(283, 263, 344), (1235, 229, 352)])
        self.assertGreaterEqual(mask.getpixel((764, 855)), 245)
        self.assertGreaterEqual(mask.getpixel((764, 860)), 245)
        # Arms-crossed spec raised to 0.85 with explicit anti-grab negatives
        pos_spec, neg_spec, strength = pose_edit.ACTION_SPECS[("抱胸",)]
        self.assertIn("both forearms layered horizontally", pos_spec)
        self.assertIn("grabbing bicep", neg_spec)
        self.assertEqual(strength, 0.85)

        # 2. Extended neighbor gestures (peace sign / bouquet) populate wavers list
        trio_prior = {
            "cast": [
                ["孤独摇滚 · 后藤一里", "", "", ""],
                ["孤独摇滚 · 山田凉", "", "", ""],
                ["孤独摇滚 · 喜多郁代", "", "", ""],
            ],
            "interaction": "各自动作",
            "blueprint": {
                "subjects": [
                    {"tag": "gotou hitori", "pose": "making a peace sign"},
                    {"tag": "yamada ryou", "pose": "arms crossed"},
                    {"tag": "kita ikuyo", "pose": "holding a bouquet of sunflowers with both hands"},
                ],
            },
        }
        ed = pose_edit.intent("只让山田凉双手抱胸，其他不变", trio_prior, has_source=True)
        self.assertEqual(ed["subject"]["wavers"], [0, 2])

        # 3. Adaptive tabletop prop segmentation: left dark walnut + sleeve guard, right white marble, empty & occluded rejections
        dark_desk = Image.new("RGB", (800, 600), (48, 36, 30))
        # Left green sleeve connected to top edge y=top (356)
        dark_desk.paste((40, 120, 70), (60, 340, 170, 430))
        # Cream book on left tabletop
        dark_desk.paste((235, 225, 200), (160, 450, 360, 580))
        guide_l, mask_l, _ = pose_edit._clear_book_guide(dark_desk.copy(), Image.new("L", dark_desk.size), (200, 200, 200), "left", (200, 300, 600))
        self.assertGreater(mask_l.getpixel((260, 515)), 200)
        self.assertEqual(mask_l.getpixel((110, 390)), 0)
        self.assertIsNone(mask_l.crop((400, 0, 800, 600)).getbbox())

        marble_desk = Image.new("RGB", (800, 600), (235, 235, 232))
        marble_desk.paste((35, 55, 110), (470, 450, 690, 580))
        _, mask_r, _ = pose_edit._clear_book_guide(marble_desk.copy(), Image.new("L", marble_desk.size), (600, 200, 200), "right", (600, 300, 600))
        self.assertGreater(mask_r.getpixel((580, 515)), 200)
        self.assertIsNone(mask_r.crop((0, 0, 400, 600)).getbbox())

        # Empty desk raises ValueError
        empty_desk = Image.new("RGB", (800, 600), (210, 195, 180))
        with self.assertRaisesRegex(ValueError, "书本"):
            pose_edit._clear_book_guide(empty_desk.copy(), Image.new("L", empty_desk.size), (600, 200, 200), "right", (600, 300, 600))

        # Heavily occluded book raises ValueError
        with self.assertRaisesRegex(ValueError, "遮挡"):
            pose_edit._clear_book_guide(marble_desk.copy(), Image.new("L", marble_desk.size), (600, 200, 200), "right", (600, 300, 600), hands=[(580, 515, 260)])

    def test_round13_midline_desk_fill_table_edge_and_preflight_clearbook(self):
        import detailer

        # 1. Sunlit wood seam with >88% varied dark jacket/shadow coverage in right ROI keeps warm sunlit fill
        sunlit = Image.new("RGB", (800, 600), (224, 207, 194))
        # Realistic shaded olive jacket folds & shadow across most of the right ROI (connected to top edge y=356)
        sunlit_arr = np.asarray(sunlit).copy()
        yy, xx = np.mgrid[350:600, 420:800]
        sunlit_arr[350:600, 420:800, 0] = np.clip(75 + (xx - 420) // 10 + (yy - 350) // 5, 0, 255)
        sunlit_arr[350:600, 420:800, 1] = np.clip(80 + (yy - 350) // 6, 0, 255)
        sunlit_arr[350:600, 420:800, 2] = np.clip(62 + (xx - 420) // 12, 0, 255)
        sunlit = Image.fromarray(sunlit_arr)
        # Open cream/blue book sitting near the center-right tabletop
        sunlit.paste((115, 128, 162), (410, 440, 660, 595))
        guide, mask, _ = pose_edit._clear_book_guide(
            sunlit.copy(), Image.new("L", sunlit.size), (600, 200, 200), "right", (600, 300, 600)
        )
        gr, gg, gb = guide.getpixel((520, 520))
        self.assertGreater(gr, 205)
        self.assertGreater(gg, 185)
        self.assertGreater(gb, 170)
        # Strict midline protection
        self.assertIsNone(mask.crop((0, 0, 400, 600)).getbbox())

        # 2. Bottom-up table edge detection skips dark upper wall and rejects empty lower tan tabletop
        low_table = Image.new("RGB", (800, 600), (60, 48, 38))
        low_table.paste((225, 195, 170), (0, 520, 800, 600))
        with self.assertRaisesRegex(ValueError, "书本"):
            pose_edit._clear_book_guide(
                low_table.copy(), Image.new("L", low_table.size), (200, 200, 200), "left", (200, 300, 600)
            )

        # 3. Pre-flight fast-fail before Pass 1 calls generate 0 times on empty desk
        empty_pair = Image.new("RGB", (800, 600), (218, 200, 185))
        gen_calls = 0

        def fake_gen(*args, **kwargs):
            nonlocal gen_calls
            gen_calls += 1
            raise AssertionError("generate must not be called when preflight fails")

        def fake_detect(im, kind, limit):
            if kind == "face":
                return [(200, 200, 200), (600, 200, 200)]
            return []

        with TemporaryDirectory() as tmp, \
             patch.object(detailer, "detect", side_effect=fake_detect), \
             patch.object(Path, "is_file", return_value=True):
            src = Path(tmp) / "empty.png"
            empty_pair.save(src)
            orig = src.read_bytes()
            edit = dict(kind="action", action_zh="比心", side="left", target_idx=0, people=2, clearBook=True, subject={})
            with self.assertRaisesRegex(ValueError, "书本"):
                pose_edit.run(src, edit, "fine", 42, lambda _: None, {}, fake_gen)
            self.assertEqual(gen_calls, 0)
            self.assertEqual(src.read_bytes(), orig)

        # 4. Pre-flight skips hand.onnx occlusion refusal; Pass 2 still enforces it
        occluded = Image.new("RGB", (800, 600), (235, 235, 232))
        occluded.paste((35, 55, 110), (470, 450, 690, 580))

        def fake_detect_occ(im, kind, limit):
            if kind == "face":
                return [(200, 200, 200), (600, 200, 200)]
            return [(580, 515, 260)]

        with patch.object(detailer, "detect", side_effect=fake_detect_occ), \
             patch.object(Path, "is_file", return_value=True):
            g_pre, m_pre, _ = pose_edit.locate(occluded, dict(kind="table", people=2, side="right", preflight=True))
            self.assertIsNotNone(m_pre.getbbox())
            self.assertEqual(g_pre.size, occluded.size)
            with self.assertRaisesRegex(ValueError, "遮挡"):
                pose_edit.locate(occluded, dict(kind="table", people=2, side="right"))

        # 5. Upper high-contrast sleeve-cuff residual (area~0.06, cy_frac<0.38) is rejected on empty desk
        cuff_empty = Image.new("RGB", (800, 600), (223, 207, 195))
        # Dark cuff contour hovering near top of ROI (y=368..406; top=356, ROI height=244 -> cy_frac~0.13)
        cuff_empty.paste((24, 28, 22), (480, 368, 660, 404))
        with self.assertRaisesRegex(ValueError, "书本"):
            pose_edit._clear_book_guide(
                cuff_empty.copy(), Image.new("L", cuff_empty.size), (600, 200, 200), "right", (600, 300, 600)
            )

        # 6. _has_table_context catches "dark wooden table" inside subjects[0]['pose'] when layout is empty
        pose_table_prior = {
            "cast": [["邦邦 · 长崎素世", "", "", ""], ["邦邦 · 椎名立希", "", "", ""]],
            "interaction": "各自动作",
            "blueprint": {
                "layout": "",
                "setting": "night cafe",
                "subjects": [
                    {"tag": "nagasaki soyo", "pose": "seated at dark wooden table, looking at open book on table"},
                    {"tag": "shiina taki", "pose": "holding coffee cup, standing beside dark wooden table"},
                ],
            },
        }
        ed_left = pose_edit.intent("只改素世的动作，改成比心，拿走桌上的书", pose_table_prior, has_source=True)
        self.assertTrue(ed_left["clearBook"])
        self.assertEqual(ed_left["side"], "left")

    def test_round14_qwen4b_registry_kiss_duet_and_fullbody_alignment(self):
        import local_writer as lw

        # 1. Qwen3.5 0.8/2/4/9B registry & pick_installed preference order
        for size in ("0.8", "2", "4", "9"):
            self.assertIn(size, lw.MODELS)
            length, sha = lw.MODELS[size]
            self.assertGreater(length, 100_000_000)
            self.assertRegex(sha, r"^[0-9a-f]{64}$")
        with patch.object(lw, "installed", side_effect=lambda folder, s: s in ("2", "4")):
            self.assertEqual(lw.pick_installed("."), "4")
            self.assertEqual(lw.pick_installed(".", "2"), "2")
            self.assertEqual(lw.pick_installed(".", "9"), "4")

        # 2. Kiss + full-body duet alignment end-to-end (mocked Qwen decomposition)
        desk = w.Desktop()
        fake_decomp = {
            "scene": "seaside beach at sunset",
            "lighting": "warm golden sunset light",
            "interaction": "",
            "subjects": {
                "Alice": "full body standing, leaning in",
                "Bella": "full body standing, leaning in",
            },
        }
        with patch.object(lw, "installed", return_value=True), \
             patch.object(qb, "decompose_group", return_value=fake_decomp):
            plan = lw.compose(
                ".", "4", "丰川祥子和千早爱音在夕阳海边亲吻，要求全身出现在画面内",
                desk.direct, w.CAT, w.a.CHARACTERS,
            )
        self.assertEqual(plan["interaction"], "双人 · 亲吻")
        self.assertFalse(plan["regional"])
        self.assertIn("head to toe", plan["framing"])
        bp = plan["blueprint"]
        self.assertTrue(bp["checklist"]["full_body"])
        self.assertFalse(bp["soft_regions"])
        self.assertEqual(bp["anchor_end"], 0.55)
        self.assertIn("head to toe", bp["anchor"])

        cast = tuple((w.CAT["角色"][r[0]], r[1], r[2], r[3]) for r in plan["cast"])
        pos, neg, _ = a.compile_prompt(
            plan["text"], lambda _: None, mode=a.FINE,
            cast=cast, interaction=plan["interaction"], blueprint=bp,
        )
        # full body and kiss front-loaded before character narrative
        self.assertIn("full body, wide shot, entire body from head to toe", pos)
        self.assertIn("kiss, kissing", pos)
        self.assertLess(pos.index("full body"), pos.index("On the left"))
        self.assertNotIn("all faces visible", pos)
        self.assertNotIn("fused bodies", neg)
        self.assertIn("cowboy shot", neg)

        # Auto canvas selects portrait 960x1440 for full-body tight close-contact duet
        with TemporaryDirectory() as tmp:
            install = Path(tmp)
            (install / "models" / "diffusion_models").mkdir(parents=True)
            (install / "models" / "diffusion_models" / a.FINE_MODEL).touch()
            captured = {}
            with patch.object(a, "INSTALL", install), \
                 patch.object(a, "start_comfy"), \
                 patch.object(a, "render", side_effect=lambda wf, *args, **kwargs: (captured.update(wf=wf), install / "out.png")[1]):
                a.generate(
                    plan["text"], lambda _: None, mode=a.FINE, preset=a.CUSTOM,
                    cast=cast, interaction=plan["interaction"], blueprint=bp,
                )
            self.assertEqual((captured["wf"]["6"]["inputs"]["width"], captured["wf"]["6"]["inputs"]["height"]), (960, 1440))

        # 3. Cheek kiss and forehead kiss preserve specific kiss variant
        rel_cheek, rest_cheek = lw.shared_request("丰川祥子亲吻千早爱音的脸颊，校园走廊", "")
        self.assertEqual(rel_cheek, "双人 · 亲吻")
        self.assertIn("cheek kiss", rest_cheek)
        rel_fh, rest_fh = lw.shared_request("丰川祥子亲吻千早爱音的额头", "")
        self.assertEqual(rel_fh, "双人 · 亲吻")
        self.assertIn("forehead kiss", rest_fh)

        # 4. Unseen physical contact verb forces regional=False even when Qwen returns Interaction: none
        with patch.object(lw, "installed", return_value=True), \
             patch.object(qb, "decompose_group", return_value={"scene": "campus", "lighting": "", "interaction": "", "subjects": {"Alice": "carrying Bella", "Bella": "blushing"}}):
            carry_plan = lw.compose(".", "4", "丰川祥子在校园里公主抱千早爱音，全身", desk.direct, w.CAT, w.a.CHARACTERS)
        self.assertFalse(carry_plan["regional"])

        # 5. sanitize_decomp removes hallucinated cafe table, hand-to-lips, and intimate moment fluff
        cleaned = qb.sanitize_decomp("丰川祥子和千早爱音亲吻，全身", {
            "scene": "intimate moment between two characters, cafe table beside window",
            "lighting": "warm indoor lighting",
            "interaction": "",
            "subjects": {
                "Alice": "seated at cafe table, holding right hand to Bella's lips",
                "Bella": "standing beside table",
            },
        })
        self.assertNotIn("intimate moment", cleaned["scene"])
        self.assertNotIn("cafe table", cleaned["scene"])
        self.assertNotIn("hand to Bella's lips", cleaned["subjects"]["Alice"])
        self.assertNotIn("seated at cafe table", cleaned["subjects"]["Alice"])
        self.assertIn("kiss", cleaned["interaction"])

        # 6. Cheek-kiss phrase "on the cheek" triggers cheek-kiss focus & lip-kiss negative; sakura tree rescued
        sakura_plan = {"cast": [["邦邦 · 长崎素世", "", "", ""], ["邦邦 · 千早爱音", "", "", ""]], "layers": {}}
        qb.rescue_missing_semantics("长崎素世和千早爱音在樱花树下亲吻，全身", sakura_plan)
        self.assertIn("cherry blossom", sakura_plan["layers"]["场景"])
        cheek_pos, cheek_neg, _ = a.compile_prompt(
            "full body, head to toe. school corridor, Togawa Sakiko leaning in to kiss Chihaya Anon on the cheek",
            lambda _: None, mode=a.FINE,
            cast=cast, interaction="双人 · 亲吻",
        )
        self.assertIn("cheek kiss", cheek_pos)
        self.assertIn("mouth to mouth", cheek_neg)
        self.assertIn("diptych", cheek_neg)
        self.assertIn("extra shoes", cheek_neg)
