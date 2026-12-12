# NekoCanvas v0.6

Windows 本地动漫插画工具。使用中文选角色、服装、表情与互动，通过本机 ComfyUI 运行 Anima。压缩包提供源码和启动器，模型需单独准备。

## 启动

1. 准备可运行 Anima 的 ComfyUI，根目录需包含 main.py 和 .venv/Scripts/pythonw.exe。环境需要 Tk、Pillow 和 ComfyUI 的依赖。
2. 在 ComfyUI 的 models 目录中安装下表文件。模型及使用条款见 [Anima 模型页](https://huggingface.co/circlestone-labs/Anima)。
3. 双击 Start-NekoCanvas.bat，首次启动选择 ComfyUI 根目录。配置保存在 local.json，删除该配置可重新选择。默认端口 8192，默认图片目录 generated/anima。使用独立端口以免误连到输入输出目录不同的服务。
4. 先选角色、场景和动作，点击生成图片。多人合绘按站位选人。自行输入中文时需要在 ComfyUI 下的 prompt-translation/opus-mt-zh-en 放置完整的 Marian 中文转英文模型，并安装 transformers、sentencepiece 和 sacremoses。预设直接使用英文。

|目录|文件|
|---|---|
|diffusion_models|anima-turbo-v1.1.safetensors（快速）或 anima-aesthetic-v1.1.safetensors（精细）|
|text_encoders|qwen_3_06b_base.safetensors|
|vae|qwen_image_vae.safetensors|
|diffusion_models|参考图另需 anima-base-v1.0.safetensors|
|loras|参考图另需 snapref_v2s_pre1_fp8.safetensors 和名为 snapref 的 SnapRef 节点目录|

## 画质与种子

- 固定种子可控制随机因素。对照时保持角色、动作、模型与画布一致，每次只改一个选项。
- 多人分区引导在全图描述上叠加左右区域描述，适合站位明确的合影。多人交叉遮挡或紧密互动时可关闭。区域随人数等宽划分。
- 高清细化把潜空间宽高放大到原来的 4/3，再低降噪采样 12 步。精细模式输出长边 1920 像素。细化会增加耗时并可能改变线条。
- 2K 和 4K 导出使用 Lanczos 等比缩放。需要真实细节时先启用高清细化。
- LoRA 列表每次打开设置时扫描 models/loras。请选择与当前 Anima 模型兼容的模型权重，触发词写在文本框中。支持单个模型 LoRA，参考图使用独立适配器。
- local.json、个人角色库、输出图片与模型均不纳入源码。模型和第三方组件适用各自的许可。

## v0.6 局部重绘与角色绑定

在 ComfyUI 的虚拟环境中进入项目目录，运行 `python -m pip install onnxruntime` 和 `python setup_detailer.py`。安装器从 [动漫面部检测](https://huggingface.co/deepghs/anime_face_detection) 和 [动漫手部检测](https://huggingface.co/deepghs/anime_hand_detection) 下载权重并校验 SHA-256。安装后可离线使用。关闭这两项时无需安装。

在画质与种子中勾选面部或手部。检测器按置信度选区，每人最多一张脸、两只手，按横向位置匹配人脸描述。检测到目标时另存 NekoCanvas_Detail 图片。手部重绘可能改变姿势或保留并指，建议与原图对照。参考图也会沿用原适配器。

单人模式先从下拉框选角色，再设置 LoRA、触发词和强度，点击「记住当前角色的 LoRA 设置」。选回该角色时自动载入。选择「关闭」后再次记住即可解绑。配置保存在本地 bindings.json。多人模式手动选择的 LoRA 对整张图生效。

多人面部细化会按横向站位读取各自的绑定，只在对应的人脸重绘时加载。避免同时把同一个角色 LoRA 设为全图 LoRA。交叉站位与严重遮挡可能导致匹配错误。先修复再导出，点击「查看原图」可以打开导出前的原始生成图。
