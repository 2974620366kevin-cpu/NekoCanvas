"""Unit tests for P0 MotW bypass and P1 portable/external ComfyUI & models-only support."""
from __future__ import annotations

from io import BytesIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import MagicMock, patch

import anima_prompt as a
import duet_control as dc
import installer
import setup_detailer


class _DummyResponse:
    def __init__(self, body: bytes):
        self._body = body

    def read(self, size=None):
        return self._body[:size]

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class StartupAmdTests(unittest.TestCase):
    def test_external_output_is_fresh_and_confined(self):
        with TemporaryDirectory() as td:
            root = Path(td)
            old = root/'NekoCanvas_00001_.png'
            old.write_bytes(b'previous')
            item = dict(filename=old.name,subfolder='')
            hist = {'j':{'outputs':{'9':{'images':[item]}}}}
            with patch.object(a,'OUTPUT',root),patch.object(a,'EXTERNAL_COMFY',True),patch.object(a,'request',return_value=hist),patch.object(a,'urlopen',return_value=_DummyResponse(b'\x89PNG\r\n\x1a\nnew')) as download:
                result = a.await_image('j')
                self.assertTrue(result.read_bytes().endswith(b'new'))
                self.assertEqual(old.read_bytes(),b'previous')
                for name,sub in [('a.png','../escape'),('bad.exe',''),('../file.png','')]:
                    item.update(filename=name,subfolder=sub)
                    with self.assertRaises(ValueError):
                        a.await_image('j')
                self.assertEqual(download.call_count,1)

    def test_external_fine_only_setup(self):
        import workbench
        def info(route):
            cls=route.split('/')[-1]
            field,items={'UNETLoader':('unet_name',[a.FINE_MODEL]),'CLIPLoader':('clip_name',['qwen_3_06b_base.safetensors']),
                         'VAELoader':('vae_name',['qwen_image_vae.safetensors'])}[cls]
            return {cls:{'input':{'required':{field:[items]}}}}
        with patch.object(a,'EXTERNAL_COMFY',True),patch.object(a,'request',side_effect=info):
            checks=workbench.Desktop().setup('zh')['checks']
            self.assertFalse(checks['快速预览'])
            self.assertTrue(all(checks[k] for k in ('精细插画','文本编码','图像解码')))

    def test_resolve_comfy_python_priority(self):
        with TemporaryDirectory() as td:
            root = Path(td)
            comfy = root / "ComfyUI"
            comfy.mkdir()
            # 4) child python_embeded
            child_py = comfy / "python_embeded" / "python.exe"
            child_py.parent.mkdir(parents=True)
            child_py.touch()
            self.assertEqual(a.resolve_comfy_python(comfy, {}), child_py)
            # 3) parent python_embeded beats child
            parent_py = root / "python_embeded" / "python.exe"
            parent_py.parent.mkdir(parents=True)
            parent_py.touch()
            self.assertEqual(a.resolve_comfy_python(comfy, {}), parent_py)
            # 2) .venv beats parent python_embeded
            venv_py = comfy / ".venv" / "Scripts" / "python.exe"
            venv_py.parent.mkdir(parents=True)
            venv_py.touch()
            self.assertEqual(a.resolve_comfy_python(comfy, {}), venv_py)
            # 1) explicit comfy_python beats everything
            explicit = root / "custom" / "python.exe"
            explicit.parent.mkdir(parents=True)
            explicit.touch()
            self.assertEqual(a.resolve_comfy_python(comfy, {"comfy_python": str(explicit)}), explicit)
            # missing raises RuntimeError (separate parent so parent_py isn't inherited)
            with self.assertRaises(RuntimeError):
                a.resolve_comfy_python(root / "isolated" / "empty", {})

    def test_start_comfy_external_unreachable_no_popen(self):
        from urllib.error import URLError

        with TemporaryDirectory() as td:
            out = Path(td) / "out"
            ref = Path(td) / "ref"
            with (
                patch.object(a, "OUTPUT", out),
                patch.object(a, "REFERENCE_INPUT", ref),
                patch.object(a, "EXTERNAL_COMFY", True),
                patch.object(a, "ADDRESS", "http://127.0.0.1:18999"),
                patch.object(a, "request", side_effect=URLError("down")),
                patch.object(a.subprocess, "Popen") as popen,
            ):
                with self.assertRaisesRegex(RuntimeError, r"18999"):
                    a.start_comfy(lambda _: None)
                popen.assert_not_called()

    def test_start_comfy_merges_args_and_env(self):
        from urllib.error import URLError

        with TemporaryDirectory() as td:
            root = Path(td)
            py = root / "python.exe"
            py.touch()
            proc = MagicMock()
            proc.poll.return_value = None
            calls = []

            def fake_request(route, data=None):
                calls.append(route)
                if len(calls) == 1:
                    raise URLError("not up")
                return {"system": {}}

            cfg = {
                "comfy_python": str(py),
                "comfy_args": ["--directml", "--lowvram"],
                "comfy_env": {"HSA_OVERRIDE_GFX_VERSION": "10.3.0"},
            }
            with (
                patch.object(a, "INSTALL", root),
                patch.object(a, "OUTPUT", root / "out"),
                patch.object(a, "LOG", root / "out" / "comfyui.log"),
                patch.object(a, "REFERENCE_INPUT", root / "ref"),
                patch.object(a, "EXTERNAL_COMFY", False),
                patch.object(a, "settings", cfg),
                patch.object(a, "request", side_effect=fake_request),
                patch.object(a.subprocess, "Popen", return_value=proc) as popen,
            ):
                a.start_comfy(lambda _: None)
                cmd = popen.call_args.args[0]
                env = popen.call_args.kwargs["env"]
                self.assertEqual(cmd[0], str(py))
                self.assertIn("--directml", cmd)
                self.assertIn("--lowvram", cmd)
                self.assertEqual(env["HSA_OVERRIDE_GFX_VERSION"], "10.3.0")

    def test_await_image_downloads_via_view(self):
        with TemporaryDirectory() as td:
            out = Path(td)
            fake_png = b"\x89PNG\r\n\x1a\nFAKE"
            hist = {"job1": {"outputs": {"9": {"images": [{"filename": "ext.png", "subfolder": "sub", "type": "output"}]}}}}
            with (
                patch.object(a, "OUTPUT", out),
                patch.object(a, "ADDRESS", "http://127.0.0.1:8188"),
                patch.object(a, "request", return_value=hist),
                patch.object(a, "urlopen", return_value=_DummyResponse(fake_png)) as uo,
            ):
                saved = a.await_image("job1")
                self.assertEqual(saved, out / "sub" / "ext.png")
                self.assertEqual(saved.read_bytes(), fake_png)
                self.assertIn("/view?", uo.call_args.args[0])
                self.assertIn("filename=ext.png", uo.call_args.args[0])

    def test_upload_image_and_duet_uploader(self):
        with TemporaryDirectory() as td:
            src = Path(td) / "a.png"
            src.write_bytes(b"PNGDATA")
            resp = json.dumps({"name": "a.png", "subfolder": "neko"}).encode("utf-8")
            with (
                patch.object(a, "ADDRESS", "http://127.0.0.1:8188"),
                patch.object(a, "urlopen", return_value=_DummyResponse(resp)) as uo,
            ):
                rel = a.upload_image(src, "neko")
                self.assertEqual(rel, "neko/a.png")
                req = uo.call_args.args[0]
                self.assertEqual(req.full_url, "http://127.0.0.1:8188/upload/image")
                self.assertIn(b"PNGDATA", req.data)
            spec = {"kind": "hug", "full": False}
            wf = {"7": {"inputs": {"model": ["1", 0]}}}
            with patch.object(dc, "available", return_value=True):
                try:
                    import duet_mesh  # noqa: F401
                except ImportError:
                    self.skipTest("Optional CPU deps missing")
                out = dc.render_optional(
                    wf, spec, td, lambda _: {}, lambda _: None, lambda g: g,
                    uploader=lambda p: "uploaded/" + Path(p).name,
                )
                self.assertEqual(out["621"]["inputs"]["image"], "uploaded/mesh3d_outline.png")

    def test_model_available_queries_server_when_external(self):
        info = {"UNETLoader": {"input": {"required": {"unet_name": [[a.FAST_MODEL]]}}}}
        with (
            patch.object(a, "INSTALL", Path(r"X:\NoSuchComfy")),
            patch.object(a, "EXTERNAL_COMFY", True),
            patch.object(a, "request", return_value=info),
        ):
            self.assertTrue(a.model_available("diffusion_models", a.FAST_MODEL))
            self.assertFalse(a.model_available("diffusion_models", a.FINE_MODEL))

    def test_translate_caption_missing_torch_message(self):
        real_import = __import__

        def block_torch(name, *args, **kwargs):
            if name == "torch":
                raise ImportError("no torch")
            return real_import(name, *args, **kwargs)

        with patch("builtins.__import__", side_effect=block_torch):
            with self.assertRaisesRegex(ValueError, "torch/transformers"):
                a.translate_caption("雨后花园", lambda _: None)

    def test_setup_detailer_allows_embedded_blocks_system(self):
        self.assertTrue(setup_detailer._is_system_python(Path(r"C:\Windows\System32\python.exe")))
        self.assertFalse(setup_detailer._is_system_python(Path(r"D:\ComfyUI_windows_portable\python_embeded\python.exe")))
        self.assertFalse(setup_detailer._is_system_python(Path(r"D:\AI\NekoCanvasRuntime\python\python.exe")))

    def test_installer_models_only(self):
        with TemporaryDirectory() as td:
            comfy = Path(td) / "ComfyUI"
            comfy.mkdir()
            (comfy / "main.py").touch()
            with (
                patch.object(installer, "install_models") as im,
                patch.object(installer, "unpack") as up,
                patch.object(installer, "setup") as st,
            ):
                installer.install_models_only(comfy, fine=True, chinese=False)
                im.assert_called_once_with(comfy.resolve(), True, False)
                up.assert_not_called()
                st.assert_not_called()

    def test_launchers_use_bypass_policy(self):
        root = Path(__file__).resolve().parent
        for fn in ("Start-NekoCanvas.bat", "Setup-NekoCanvas.bat", "Launcher.cs"):
            txt = (root / fn).read_text("utf-8")
            self.assertIn("Bypass", txt, fn)
            self.assertNotIn("RemoteSigned", txt, fn)
        self.assertIn("-STA", (root / "Start-NekoCanvas.bat").read_text("utf-8"))
        self.assertIn("'Bypass'", (root / "workbench.py").read_text("utf-8"))


if __name__ == "__main__":
    unittest.main()
