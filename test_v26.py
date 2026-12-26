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
            # Order: detail(14) -> style(16) -> char(17, full LoraLoader) -> RescaleCFG(18) -> KSampler(7)
            self.assertEqual(wf["14"]["class_type"], "LoraLoaderModelOnly")
            self.assertEqual(wf["14"]["inputs"]["lora_name"], "boost.safetensors")
            self.assertEqual(wf["16"]["class_type"], "LoraLoaderModelOnly")
            self.assertEqual(wf["16"]["inputs"]["lora_name"], "style.safetensors")
            self.assertEqual(wf["17"]["class_type"], "LoraLoader")
            self.assertEqual(wf["17"]["inputs"]["lora_name"], "char.safetensors")
            self.assertEqual(wf["18"]["class_type"], "RescaleCFG")
            self.assertEqual(wf["18"]["inputs"]["model"], ["17", 0])
            self.assertEqual(wf["18"]["inputs"]["multiplier"], 0.7)
            self.assertEqual(wf["7"]["inputs"]["model"], ["18", 0])
            self.assertEqual(wf["4"]["inputs"]["clip"], ["17", 1])
            self.assertEqual(wf["5"]["inputs"]["clip"], ["17", 1])
            # Style LoRA strips score_9
            self.assertNotIn("score_9", wf["4"]["inputs"]["text"])
            self.assertIn("sakiko_tr", wf["4"]["inputs"]["text"])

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
