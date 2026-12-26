import unittest
from PIL import Image

from detailer import local_pass


class DetailGraphTest(unittest.TestCase):
    def test_bindings_are_local_and_overlapping_crops_keep_previous_repairs(self):
        graph = {"7": {"inputs": {"model": ["1", 0], "cfg": 4}}, "9": {"inputs": {}}}
        boxes = [("face", (300, 250, 300)), ("face", (700, 250, 300)), ("hand", (600, 450, 300))]
        binding = {"lora": "right.safetensors", "strength": 0.7, "trigger": "right character"}
        local_pass(graph, Image.new("RGB", (1000, 650)), boxes, ["left", "right"], 42, [None, binding])
        self.assertEqual(graph["114"]["inputs"]["model"], ["1", 0])
        self.assertEqual(graph["124"]["inputs"]["model"], ["301", 0])
        self.assertEqual(graph["134"]["inputs"]["model"], ["1", 0])
        self.assertIn("right character", graph["123"]["inputs"]["text"])
        self.assertEqual(graph["130"]["inputs"]["image"], ["129", 0])
        self.assertEqual(graph["9"]["inputs"]["images"], ["139", 0])

    def test_repaint_has_independent_prompt_and_soft_edges(self):
        graph = {"7": {"inputs": {"model": ["1", 0], "cfg": 1}}, "9": {"inputs": {}}}
        local_pass(graph, Image.new("RGB", (640, 800)), [("manual", (400, 250, 240))],
                   ["ignored"], 12, (), repaint=("a red scarf", .42))
        self.assertEqual(graph["113"]["inputs"]["text"], "a red scarf")
        self.assertEqual(graph["114"]["inputs"]["denoise"], .42)
        self.assertEqual(graph["118"]["inputs"]["left"], 30)
        self.assertEqual(graph["119"]["inputs"]["destination"], ["100", 0])
        self.assertEqual(graph["119"]["inputs"]["x"], 280)
        self.assertEqual(graph["9"]["inputs"]["filename_prefix"], "NekoCanvas_Edit")

    def test_closed_eyes_and_fine_face_steps(self):
        graph = {"7": {"inputs": {"model": ["1", 0], "cfg": 4, "sampler_name": "er_sde"}}, "9": {"inputs": {}}}
        local_pass(graph, Image.new("RGB", (800, 800)), [("face", (400, 260, 240))],
                   ["togawa sakiko, closed eyes, serene smile"], 7, [None])
        self.assertIn("closed eyelids", graph["113"]["inputs"]["text"])
        self.assertNotIn("detailed irises", graph["113"]["inputs"]["text"])
        self.assertEqual(graph["114"]["inputs"]["steps"], 14)
        self.assertEqual(graph["114"]["inputs"]["sampler_name"], "er_sde")
