![NekoCanvas · Your Anime Illustration Playground](docs/banner.svg)

<div align="center">

### Your Anime Illustration Playground

Type a scene, draw it locally, then ask for changes in the same chat.

**[🐾 Download stable](https://github.com/2974620366kevin-cpu/NekoCanvas/releases/latest)**　 · 　[🌱 Download source](https://github.com/2974620366kevin-cpu/NekoCanvas/archive/refs/heads/main.zip)　 · 　[简体中文](README.md)

Local on Windows　 · 　No generation API key　 · 　[MIT license](LICENSE)

</div>

![NekoCanvas 2.3](docs/studio23.png)

### 2.8.1 · Hold a bouquet and wave

Use Fine mode with automatic or portrait framing. Try this Chinese prompt and follow-up in chat.

> 海边木栈道上，一位银发女孩穿浅蓝牛仔外套和白色长裙，右手抱着一只橘猫，左手挥手，全身入镜。
>
> 背景换成图书馆，其他不变。

The character holds an orange cat in her right arm and waves with her left. The next turn moves her to a library. The optional pose model also supports a bouquet. Specify both hands from the character’s perspective. A new background regenerates the image, so fingers, eyes and clothing can change. To resume an interrupted Python download, choose the same install folder.

### 2.8 · Start from an image

Open **Image to prompt** in the sidebar or from a gallery image. Pick, drop or paste a PNG, JPEG or WebP. Images stay local. Drop and paste accept up to 20 MB. All inputs are limited to 32 megapixels.

- **Automatic recovery** reads supported ComfyUI and A1111 prompts, negative prompts and seeds when available. Complex graphs may be incomplete. Select **Full** to analyze pixels instead.
- **Visual analysis** uses the optional local Qwen vision component. Choose English, bilingual or focus on style, clothing, action, scene or framing. Check details before drawing. The model cannot recover missing seeds. Edit the text or type a change and click **Revise**.
- **Draw** with Anima or MOSS from the edited text. This creates a new composition. Sending text to chat uses the existing Anima studio.

- **Bilingual** translates the local English observation, reusing the Full result when available. Check the summary before drawing.
- **MOSS Image Edit** is suited to outfit, lighting or background changes. Open Edit image below a chat picture or select MOSS Image Edit in the prompt window. Enter just the change. The optional adapter needs another 284 MiB. Edits save a new picture and may affect faces or framing.
- **Local edits** let you change a pose or expression, or clear a book after a supported reading pose. Use Edit locally in original chat to review the source number and instruction before sending. Imported pictures have no linked chat.

**Optional MOSS-Image** requires recent ComfyUI with the moss_image encoder. The installer downloads about 13 GB of weights with resume and SHA-256 checks. Start with Preview on 8 GB VRAM and 16 GB RAM. Vision and MOSS jobs run separately. This text-to-image mode does not use Anima add-ons, region controls or inpainting. See the [Comfy guide](https://docs.comfy.org/tutorials/image/moss-image/moss-image).

### Follow-up edits with multiple characters

| Try this in chat | What happens |
| --- | --- |
| 左边祥子穿白毛衣捧着咖啡，右边爱音穿绿外套看书，两人在窗边咖啡馆，半身 | Track Sakiko’s white sweater and coffee separately from Anon’s green jacket and book. |
| 右边改成挥手，其他不变 | Repaint the person on the right waving and save a new image. |
| 再让她闭眼 | Keep the focus on Anon and close her eyes. The app asks who you mean if the reference is unclear. |
| 让左边的祥子闭眼，右边不变 | Close Sakiko’s eyes while retaining the previous edit on the right. |
| 把背景换成图书馆 | Redraw the scene in a library using the updated descriptions. The composition may change. |

The first local edit offers to download about 24 MB of face and hand detectors and install ONNX Runtime if necessary. Local mode keeps images on this device. External mode sends prompts and any required reference, edit or pose images to the selected server. Connect only to a trusted server. Specify one person at a time. Overlap or unclear faces can prevent detection. Pixels outside the mask stay unchanged. Hair, expressions and nearby objects inside the mask can change. Drag the comparison slider to inspect the result.

- **Styles and add-ons**　Pick a built-in style or stack up to three LoRAs. Import reads trigger words offline and screens for known incompatible architectures. Check the author's compatibility notes. Explicit metadata lookup sends the file's SHA-256 digest to Civitai.
- **Downloads**　The library offers ModelScope, HF Mirror and international sources. Local Qwen weights can use a mirror or Hugging Face. Fine mode enables RescaleCFG by default. You can turn it off in chat preferences.

### 2.5 · Keep track of who is doing what

Local Qwen separates scene and interaction details from each character's outfit and actions. After installing the optional local vision component, type “开启看图自动修正” to check headcount, cropping, placement, color and props. A detected mismatch can trigger one additional render. The first result is kept. Reviews can be wrong. Type “关闭看图检查” to turn reviews off.

### 2.4 · Pick up an earlier drawing

Images are numbered. Try “用第一张，背景换成海边” to revise image 1 and compare the result with its source. Type “start over, a village in the rain” for a fresh idea. Search the sidebar for any message you wrote.

### 2.3 · Conversation first

Describe the scene directly. The chat asks for clarification when a change is ambiguous, without queuing a render. In Chinese you can refer back to an earlier result by number. The advanced workspace keeps presets and manual controls.

### 2.1 · Chat quality

Chat uses the full positive and negative preset. It starts in Fine (32 steps) when installed, otherwise Quick (10 steps). The prompt button shows the stored input for new renders. Known actions and names use the preset library, while the local model translates remaining details. For a duo, specify a side to change one person. Generated details may vary.

### 2.0 · Chat studio

Type a brief. Press Enter to draw or Shift + Enter for a new line. Ask for a change in the same thread. Revisions reuse the previous seed and redraw the scene, so details may change. **Another version** uses a new seed. Compare adjacent results or bring a picture into **Advanced** for manual controls.

The optional assistant downloads on first use with confirmation. Conversation text and settings are stored locally in conversations.json. Delete a chat to remove its record. Gallery files are managed separately.

| 🎀 Cast | 🎨 Compose | 💌 Revisit |
| :--- | :--- | :--- |
| Direct one to four characters with individual outfits, poses and expressions. | Pair a scene with a style, preview in Turbo and refine with Aesthetic. | Keep personal cards, compare images and reuse recipes. |

### Preview before you pick

| 55 outfits | 30 poses | 60 places |
| --- | --- | --- |
| ![Wardrobe](docs/fashion.png) | ![Poses](docs/poses.png) | ![Places](docs/places.png) |

Use **Cards / List** in the picker. Drawings are offline illustrations. A heart marks a matching local render. Use **Hide results** to show illustrations only. Search with the English title, original name or prompt terms.

**Make a card yours.** Use the top-right expand button to inspect the illustration and full prompt. Pick a cover from your gallery, filter by filename or favorites, or restore automatic matching. Covers stay on your computer. The picker returns to your previous search and scroll position.

<details>
<summary>More previews · First run and a custom rainy bookstore scene</summary>

![NekoCanvas](docs/tour.png)

![Rainy bookstore](docs/workspace.png)

</details>

## 1.9 · Local image review

**Review** beside Just draw offers optional CPU vision with Qwen3.5-2B and its [F16 projector](https://huggingface.co/unsloth/Qwen3.5-2B-GGUF). Download about 668 MB with 2B already installed, otherwise about 2 GB. Images stay local. Off by default. Explicit settings are preserved. Disable or allow one extra render for suspected cropping. Full-body requests get an extra check. Look in image details for results. Reports are estimates, not identity or anatomy verification. Both renders remain in the gallery.

## 1.8 · Just draw

Write a Chinese brief and press **Just draw** to queue one image using your current quality. Manual presets, references and packs stay separate. First use offers the optional 0.8B download. If both models are installed this path uses 2B. Use **Refine** in the current session to redraw the last brief with the same seed. The model may still change details. For full manual control use the regular generation button.

## 1.7 · Local English prompts

Enter a Chinese brief and select **English preview → Install → Preview English**. Edit or undo before rendering. The optional CPU assistant uses about 561 MB (0.8B) or 1.31 GB (2B) of downloads from GitHub and Hugging Face, stored under NekoCanvas-AI inside ComfyUI. No API key. Check negations, pose and names. Full-body walking mode disables regional guidance. [Eight comparison cases](docs/writer-test.md)

[llama.cpp](https://github.com/ggml-org/llama.cpp) · [Qwen3.5 0.8B GGUF](https://huggingface.co/unsloth/Qwen3.5-0.8B-GGUF) · [2B GGUF](https://huggingface.co/unsloth/Qwen3.5-2B-GGUF)

## 1.6 · Plan a scene

Select **Plan** with the description empty to try the built-in example. Review the cast and select **Apply**. Open the prompt check and choose **Model prompts** to see positive, negative and regional text.

![Local two-person preview](docs/duo16.webp)

This local fast render used seed 1600 and a 50/50 split. Poses and expressions may vary. The planner matches preset names, Chinese phrases and known character aliases locally. Write each name before their outfit and pose, separating details with commas. Use 1–4 people. Pair interactions override individual poses unless you choose individual poses only. Check unmatched text, including negations, before rendering. Applying a new group replaces the cast and layout and clears the reference and pack. Use ↶ to undo in this session.

## 1.5 · Arrange your cast

![Portrait library](docs/portraits.png)

| Outfits | Poses |
|---|---|
| ![Outfit library](docs/outfit15.png) | ![Pose library](docs/motion15.png) |

The library includes 77 character portraits, 55 outfits and 30 pose samples generated locally with Anima Turbo. They illustrate the presets and may differ from your renders. In the character picker, star a favorite and choose **Starred → Fill portraits** to queue up to eight missing portraits. The confirmation lists the jobs. Renders use your GPU and go to your local gallery. You can also choose an individual cover or switch to the original pose sketch.

| Position editor | Two-character run |
|---|---|
| ![Reorder and resize regions](docs/composition.png) | ![60/40 example](docs/duo.webp) |

In Group mode open **Layout**, drag portraits to swap people, then move dividers to adjust guidance. Arrow buttons swap adjacent slots. Each person keeps their pose, expression and outfit. Apply guidance to save the layout to the draft. Regional conditioning works horizontally and does not guarantee exact positions. Changing the number of characters resets the widths.

<!-- APP_GUIDE -->
### Fitting room

![Three outfits with the same seed](docs/fitting.png)

Pick a solo character, open **Fitting room** and choose up to four looks. Render a set using one seed. It keeps your prompt, scene, pose and active add-on. Clear any reference and remove conflicting clothing descriptions first. The trials use Turbo when available, skip enhancement and save to Gallery. **Use outfit** copies the outfit and seed to your draft. Faces and poses may vary. Preview results remain available in the fitting room during the session.


## 2.8.1 · Installation and upgrades

**For the 2.8 source on this page**, choose **Download source**, extract the archive and run **Start-NekoCanvas.bat**. The setup wizard can install the runtime and models.

**For stable builds**, use the version listed under **Download stable**. Extract the entire package (for example **NekoCanvas-v2.8.1.zip**) and run **NekoCanvas.exe** or **Start-NekoCanvas.bat**. The unsigned launcher needs its accompanying files. You can create a desktop shortcut in Settings.

**Upgrading from 1.3 or a preview** · Close NekoCanvas. Extract into a new directory and keep your previous copy. To preserve settings, copy local.json, preferences.json, custom-presets.json, anima-characters.json, favorites.json, covers.json, bindings.json, draft.json and pack-library.json if present. If local.json has no output setting, copy the generated folder too. Keep your old runtime and reselect it if necessary. The app never needs your GitHub password.

- **First run** checks model files. Try a sunlit garden fills in a prompt without starting a job.
- **Language** switches the main studio controls between Chinese and English. Preset names, some advanced tools, errors and classic mode remain in Chinese.
- **Launcher** can be built on Windows x64 with `Build-Launcher.bat` using the system .NET Framework compiler. Keep the unsigned `NekoCanvas.exe` alongside its files.
- **Updates** can be checked manually or on startup (opt-in). Only stable GitHub releases are checked. Downloads with a SHA-256 digest are verified in the updates folder. Otherwise use the GitHub link. Installation creates a sibling folder, copies preferences and personal cards and reuses the same gallery path. Close the original and start the new version from its folder. Keep the original folder for shared files.

## First run

The wizard supports Chinese and English. English prompt text works directly.

1. Extract the entire ZIP to a writable folder. Double-click **Start-NekoCanvas.bat**.
2. Pick a short destination such as `D:\AI`. Select optional Chinese translation or fine illustrations, then click **Install and launch**. Keep the console open. The wizard installs a private Python environment, PyTorch, ComfyUI and the models. No separate Python, Git or API key is required.
3. Type `a small bookshop at night, rain on the window, warm light` and select 快速预览 (quick preview). Press **Ctrl + Enter**. Once your first image appears in 图库 (gallery), the full pipeline is working. Use the same launcher next time.

### Before downloading

Automatic setup targets Windows 10/11 x64 with an NVIDIA GPU, compute capability 7.5+ and driver 580+. It needs access to Astral, GitHub, PyPI, PyTorch and Hugging Face. Reserve **27 GiB** for the basic setup or **33 GiB** with Aesthetic. Actual VRAM needs depend on resolution and features.

| Component | Model download | When to choose it |
| --- | ---: | --- |
| Turbo + text encoder + VAE | 5.63 GB | Included for previews |
| Chinese translation | +0.32 GB | Write descriptions in Chinese |
| Aesthetic | +4.23 GB | Fine illustrations |

**Two-person chat poses** · In Fine mode with automatic framing, try “音乐教室里，左边丰川祥子闭眼拉小提琴，右边千早爱音举起自己的左手挥手”. Positions are screen-relative. Hands are relative to the person. Only specific Chinese requests are recognized, including guitar or violin plus a wave with a specified hand, and standing hugs between two selected characters.

**One prop per person** · Try “庭院桌旁，左边的女孩双手抱着一束向日葵，右边的女孩双手捧着热茶” for sunflowers on the left and hot tea on the right. Name each side and describe its action. The two-handed pose works best with one distinct prop per person. Shared props, handoffs and multiple items per person are outside its scope. Check the hands and who holds each item.

The Fine installer optionally fetches the [toyxyz pose model](https://huggingface.co/toyxyz/Anima_ControlNet-LLLite) (51 MB, [upstream terms](https://huggingface.co/circlestone-labs/Anima/blob/main/LICENSE.md)). Existing installations can place `anima_3dpose_outline_7000.safetensors` in ComfyUI's `models/model_patches/` and restart ComfyUI. Requires the built-in `AnimaLLLiteApply` node and SciPy. Text guidance remains available without these components. Shared umbrellas, reference and local edits, previews, and HD refinement skip pose control. Duets require landscape framing, while the single-person poses above require portrait framing. Facial details and hand anatomy can still vary.

Runtime downloads are additional. To retry or add options, open **Setup-NekoCanvas.bat** and choose the same parent folder. Model downloads resume where supported and are verified with SHA-256. Check `NekoCanvasRuntime/installation.log` and the console if setup fails. Install [WebView2 Evergreen](https://developer.microsoft.com/microsoft-edge/webview2/) if missing. Follow local script policies on managed devices.

### Already running ComfyUI or using an AMD GPU?

**Windows 11 / RX 6750 XT** · First generate an Anima image in ComfyUI. Keep it running, open `Setup-NekoCanvas.bat` from the extracted release, choose **External URL (AMD)**, enter the server root (often `http://127.0.0.1:8188`) and click **Test and connect**. The check verifies connectivity. You also need the Anima model, text encoder and VAE. The RX 6750 XT has not been hardware-tested. AMD driver and inference stack installation remain manual.

The launcher sets a process-only PowerShell policy for the bundled scripts. It leaves the global policy unchanged. Run only trusted releases. Prompts and input images go to the configured server.

Automatic setup targets Windows x64 + NVIDIA (compute 7.5+, driver 580+). For AMD GPUs (ROCm / ZLUDA / DirectML), ComfyUI Portable (`python_embeded`), Desktop, or WSL2:

- Select **Use existing ComfyUI** and point to a folder containing `main.py` (`.venv` and `python_embeded` are auto-detected, or you can pick `python.exe` manually). Optional `local.json` keys: `comfy_python`, `comfy_args` (e.g. `["--lowvram"]`), and `comfy_env`.
- Or select **External URL (AMD)** to connect to an already-running ComfyUI server (e.g. `http://127.0.0.1:8188`). NekoCanvas stages images via HTTP `/upload/image` and fetches outputs via `/view` using a lightweight UI-only Python runtime (`external_comfy: true`, `comfy_url`, `ui_python`).
- To download only verified Anima models into an existing ComfyUI folder, run: `python installer.py <ComfyUI_Dir> --models-only [--fine] [--chinese]`.

The [Chinese manual](README.md) includes manual setup commands and advanced tools.

## Make a personal card

Open 场景 (scene) → 新增场景 (add scene). Enter a short name and an English description such as `quiet bookstore, rainy night`. Choose 保存并使用 (save and apply). With local translation installed, Chinese descriptions are converted to English on save.

- 我的预设 filters your cards. 我的 · 编辑 lets you rename, edit or delete one. Deletion requires a second click and preserves existing images. Review old recipes after changing a card.
- Create cards for actions, expressions, outfits, hosiery, facial details, scenes and styles. In group mode, set actions, expressions and outfits per person. Interaction poses take priority.
- Close the app before copying `custom-presets.json` to another installation. Keep your settings, drafts, images and credentials private. Share a clean Git archive. Optional online pack search and downloads contact third parties.

## License

NekoCanvas code is [MIT licensed](LICENSE). Review upstream terms for [Anima](https://huggingface.co/circlestone-labs/Anima), [translation](https://huggingface.co/Helsinki-NLP/opus-mt-zh-en), [ComfyUI](https://github.com/Comfy-Org/ComfyUI) and other dependencies before installation. Model weights are downloaded separately.
