import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest import TestCase
from unittest.mock import patch

import catalog
import packs
import quality


class PackTests(TestCase):
    def setUp(self):
        self.file = dict(name="example.safetensors", type="Model", sizeKB=12,
                         hashes={"SHA256": "AB"*32})
        self.version = dict(id=45, files=[self.file], baseModel="Anima", trainedWords=["flower", "petal"])
        self.model = dict(type="LORA", id=12, name="flowers", modelVersions=[self.version])

    def test_version_filter_and_trigger_options(self):
        with patch.object(catalog, "get_json", return_value=self.model):
            url = "https://civitai.com/models/12/flowers?modelVersionId="
            self.assertEqual(catalog.search(url+"44"), [])
            pack = catalog.search(url+"45")[0]
            self.assertEqual(pack.words, ("flower", "petal"))
            self.assertEqual(pack.url, "https://civitai.com/api/download/models/45")
            self.version["baseModel"] = "SDXL"
            self.assertFalse(catalog.search(url+"45"))

    def test_reject_unknown_urls_and_bad_filenames(self):
        with self.assertRaises(ValueError):
            catalog.search("https://example.com/other")
        for name in ["../pack.safetensors", "bad.ckpt", "C:/escape.safetensors"]:
            self.file["name"] = name
            self.assertFalse(catalog.civ_models([self.model]))

    def test_chinese_lookup_and_fallback(self):
        with patch.object(catalog, "search", side_effect=[[], [self.model]]) as search:
            query, items = packs.lookup("丰川祥子", {"丰川祥子":"togawa sakiko"})
            self.assertEqual(query, "sakiko")
            self.assertEqual(search.call_count, 2)
            self.assertEqual(items, [self.model])

    def test_verify_before_local_import(self):
        from safetensors.numpy import save_file
        import numpy as np
        with TemporaryDirectory() as temp:
            source = Path(temp)/"original.safetensors"
            dest = Path(temp)/"models"
            save_file({"test.lora_up.weight":np.ones((2,2))}, str(source))
            pack = catalog.Pack("test","new.safetensors","","",
                                hashlib.sha256(source.read_bytes()).hexdigest(),source.stat().st_size)
            catalog.install(dest,pack,print,Event(),local_file=source)
            self.assertEqual((dest/pack.name).read_bytes(),source.read_bytes())
            (dest/pack.name).write_bytes(b"changed")
            with self.assertRaises(ValueError):
                catalog.install(dest,pack,print,Event(),local_file=source)
            self.assertEqual((dest/pack.name).read_bytes(),b"changed")

    def test_second_pass_rebuilds_regions(self):
        graph = {"6":{"inputs":{"width":1152,"height":768}}, "7":{"inputs":{}}}
        quality.regional_guidance(graph, ["left","right"])
        quality.refine(graph)
        self.assertEqual(graph["21"]["inputs"]["width"],576)
        self.assertEqual(graph["54"]["inputs"]["x"],768)
        self.assertEqual(graph["13"]["inputs"]["positive"],["55",0])
