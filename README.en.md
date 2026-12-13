![NekoCanvas · Local Illustration Studio](docs/banner.svg)

<div align="center">

[简体中文](README.md)　·　**English**　·　[MIT](LICENSE)　·　[Model manifest](models.json)

**Save the outfits, gestures and places you love. Start the next illustration with a click.**

</div>

| Compose | Draw | Revisit |
| --- | --- | --- |
| Search cards, write prompts and direct 2–4 characters individually | Preview with Anima Turbo, refine with Aesthetic or repaint a region | Compare images, mark favorites and reuse recipes locally |

![The scene picker with a personal rainy bookstore card in an empty workspace](docs/workspace.png)

## First run · 1.3

The wizard supports Chinese and English. The desktop workspace uses Chinese labels. English prompt text works directly.

1. Extract the entire ZIP to a writable folder. Double-click **Start-NekoCanvas.bat**.
2. Pick a short destination such as `D:\AI`. Select optional Chinese translation or fine illustrations, then click **Install and launch**. Keep the console open. The wizard installs a private Python environment, PyTorch, ComfyUI and the models. No separate Python, Git or API key is required.
3. Type `a small bookshop at night, rain on the window, warm light` and select 快速预览 (quick preview). Press **Ctrl + Enter**. Once your first image appears in 图库 (gallery), the full pipeline is working. Use the same launcher next time.

### Before downloading

Automatic setup targets Windows 10/11 x64 with an NVIDIA GPU, compute capability 7.5+ and driver 580+. It needs access to Astral, GitHub, PyPI, PyTorch and Hugging Face. Reserve **27 GiB** for the basic setup or **33 GiB** with Aesthetic. Actual VRAM needs depend on resolution and features.

| Component | Model download | When to choose it |
| --- | ---: | --- |
| Turbo + text encoder + VAE | 5.63 GB | Included for previews |
| Chinese translation | +0.32 GB | Write descriptions in Chinese |
| Aesthetic | +4.18 GB | Fine illustrations |

Runtime downloads are additional. To retry or add options, open **Setup-NekoCanvas.bat** and choose the same parent folder. Model downloads resume where supported and are verified with SHA-256. Check `NekoCanvasRuntime/installation.log` and the console if setup fails. Install [WebView2 Evergreen](https://developer.microsoft.com/microsoft-edge/webview2/) if missing. Follow local script policies on managed devices.

### Already running ComfyUI?

Select **Use existing ComfyUI** and point to the folder containing `main.py` and `.venv/Scripts/pythonw.exe`. Embedded Python distributions need a separate virtual environment. Check filenames against [models.json](models.json) under ComfyUI/models. The launcher offers to install missing UI dependencies. The [Chinese manual](README.md) includes manual setup commands and advanced tools.

## Make a personal card

Open 场景 (scene) → 新增场景 (add scene). Enter a short name and an English description such as `quiet bookstore, rainy night`. Choose 保存并使用 (save and apply). With local translation installed, Chinese descriptions are converted to English on save.

- 我的预设 filters your cards. 我的 · 编辑 lets you rename, edit or delete one. Deletion requires a second click and preserves existing images. Review old recipes after changing a card.
- Create cards for actions, expressions, outfits, hosiery, facial details, scenes and styles. In group mode, set actions, expressions and outfits per person. Interaction poses take priority.
- Close the app before copying `custom-presets.json` to another installation. Keep your settings, drafts, images and credentials private. Share a clean Git archive. Optional online pack search and downloads contact third parties.

## License

NekoCanvas code is [MIT licensed](LICENSE). Review upstream terms for [Anima](https://huggingface.co/circlestone-labs/Anima), [translation](https://huggingface.co/Helsinki-NLP/opus-mt-zh-en), [ComfyUI](https://github.com/Comfy-Org/ComfyUI) and other dependencies before installation. Model weights are downloaded separately.
