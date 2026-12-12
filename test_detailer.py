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
