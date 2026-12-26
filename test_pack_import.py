"""Offline coverage of local pack imports, provider metadata and the installed list."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
from safetensors.numpy import save_file

import catalog
from workspace_packs import PackLibrary


class PackImportTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = self.root / "loras"
        self.index = self.root / "library.json"
        patcher = patch.object(catalog, "INDEX", self.index)
        patcher.start()
        self.addCleanup(patcher.stop)

    def make_pack(self, name, block=0):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        save_file(
            {f"diffusion_model.blocks.{block}.cross_attn.q.lora_up.weight": np.ones((2, 2))},
            str(path),
            metadata={"modelspec.title": "Fine Style", "ss_tag_frequency": '{"s":{"1girl":5,"my_tag":4}}'},
        )
        return path

    def test_offline_batch_keeps_existing_files_and_refreshed_words(self):
        first = self.make_pack("style.safetensors")
        other = self.make_pack("others/style.safetensors", 1)
        wrong = self.make_pack("40layers.safetensors", 30)
        with patch.object(catalog, "lookup_by_hash") as lookup, patch.object(catalog, "session") as network:
            result = catalog.import_local(self.folder, [first, first, wrong, other])
            self.assertEqual(result["packs"], [first.name])
            self.assertEqual(len(result["skipped"]), 2)
            dest = self.folder / first.name
            self.assertEqual(dest.read_bytes(), first.read_bytes())
            self.assertFalse((self.folder / wrong.name).exists())
            record = catalog.saved()[first.name]
            self.assertEqual(record["keyword"], "my_tag")
            self.assertEqual(record["category"], "画风")
            record["keyword"] = "refreshed"
            self.index.write_text(json.dumps({first.name: record}), "utf8")
            catalog.import_local(self.folder, [dest])
            self.assertEqual(catalog.saved()[first.name]["keyword"], "refreshed")
            lookup.assert_not_called()
            network.assert_not_called()

    def test_no_duplicate_when_selecting_installed_subfolder(self):
        item = self.make_pack("loras/styles/test.safetensors")
        key = str(item.relative_to(self.folder))
        self.assertEqual(catalog.import_local(self.folder, [item])["packs"], [key])
        self.assertFalse((self.folder / item.name).exists())
        self.index.write_text(json.dumps({key: {"strength": "invalid"}, "bad": 7}), "utf8")
        installed = PackLibrary(self.folder).inspect_installed()
        self.assertEqual(installed[key]["strength"], 0.65)
        self.assertEqual(installed[key]["keyword"], "my_tag")

    def test_modelscope_omits_non_anima_and_hf_null_lfs_is_safe(self):
        entry = {"Path": "sample.safetensors", "Size": 2048, "Sha256": "b" * 64}
        with patch.object(catalog, "get_json", return_value={"Data": {"Files": [entry]}}):
            self.assertEqual(catalog.ms_files("user", "animal-style"), [])
            self.assertEqual(len(catalog.ms_files("user", "anima-style")), 1)
        repo = {"sha": "f" * 40, "siblings": [
            {"rfilename": "README.md", "lfs": None},
            {"rfilename": "style.safetensors", "lfs": {"size": 2048, "sha256": "a" * 64}},
        ]}
        with patch.object(catalog, "get_json", return_value=repo):
            self.assertEqual(len(catalog.hf_files("user/anima-style")), 1)
