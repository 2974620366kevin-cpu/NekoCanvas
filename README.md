# NekoCanvas v0.8.0

Windows 本地动漫插画工具。使用中文选角色、服装、表情与互动，通过本机 ComfyUI 运行 Anima。压缩包提供源码和启动器，模型需单独准备。

## v0.8 使用指南

- 历史图库按输出目录中的 PNG 文件显示，每隔约一秒同步。卡片点「删除」或大图点「移到回收站」，确认后仅移走该张图片。收藏和预设封面不会保留图片副本。原图、细化图和导出图独立管理。放回原路径后，保留的收藏、封面与 .recipes 设置可再次使用。回收站不可用时可在资源管理器自行管理文件。
- 在灵感库点「封面」，从当前图片目录选择作品。删除该作品后自动回退到其他匹配图片或文字。
- 画质旁选择张数，按相同设置逐张生成，种子从首张依次递增。点「本张后停止」保留已完成的作品。出错时停止队列。
- 「整理提示词」按完整行去重，将单独一行的常用中文标签（例如「正面全身，柔光」）展开为英文，保留无法完整识别的句子。可按 Ctrl+Z 撤销。多人模式只展开公共描述。
- 「角色增强」→「浏览增强包小铺」→ 选用 →「应用」。仅在主动下载时访问 Hugging Face，按固定版本和 SHA-256 校验。画风包改变全图，不保证角色相似度。使用前请查看作者说明和授权：[绝区零线条](https://huggingface.co/wesjos/Anima-ZenlessZoneZero-Lora)、[原神卡牌](https://huggingface.co/wesjos/Anima-Genshin-TCG-Lora)、[BackGwa](https://huggingface.co/BackGwa/Character-LoRA-Anima)。压缩包不含权重。

## 启动

1. 准备可运行 Anima 的 ComfyUI，根目录需包含 main.py 和 .venv/Scripts/pythonw.exe。环境需要 Tk、Pillow 和 ComfyUI 的依赖。请在该虚拟环境运行 `python -m pip install Send2Trash requests` 以使用回收站和增强包下载。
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

## 灵感库与历史

点击「灵感库」，按作品筛选或搜索中英文名，点星号收藏。选角色、服装或场景会把相应内容填入编辑区。卡片优先显示本机历史图片中含有该预设的单人示例，暂无示例时显示分类文字。历史图只能作为构图参考，角色外观以实际生成为准。

在「历史图库」中点击作品看大图，再点「复用整套设置」。新版把输入、站位、互动、种子及增强设置存到图片旁的 .recipes 目录；迁移时请一并复制。参考图和模型按原路径读取。旧图可从 ComfyUI 的 PNG 元数据中取回正向提示词和种子。收藏保存在本机 favorites.json。

## 角色增强

先选角色，再点「角色增强」。没有对应包时可以直接画，或选清晰的角色图片作参考。两种增强方式可相互切换。

1. 用「导入文件」复制作者注明支持 Anima 的 .safetensors 增强包（LoRA），或从列表选现有文件。文件名匹配仅供参考。
2. 从「均衡」开始，人物特征太弱用「明显」，服装或动作跑偏用「轻微」。作者指定了关键词时再填写。高级微调可精确设定数值。
3. 「应用」只改变当前选择，「记住此角色」会在以后选中该角色时自动载入。选择「关闭」再记住即可解除绑定。多人模式下，此处手动指定的增强包影响全图。仅想增强各自面部时，在单人模式分别记住设置，再用多人面部细化。

## 画质与种子

- 固定种子可控制随机因素。对照时保持角色、动作、模型与画布一致，每次只改一个选项。
- 多人分区引导在全图描述上叠加左右区域描述，适合站位明确的合影。多人交叉遮挡或紧密互动时可关闭。区域随人数等宽划分。
- 高清细化把潜空间宽高放大到原来的 4/3，再低降噪采样 12 步。精细模式输出长边 1920 像素。细化会增加耗时并可能改变线条。
- 2K 和 4K 导出使用 Lanczos 等比缩放。需要真实细节时先启用高清细化。
- 角色增强列表每次打开时扫描 models/loras。只选择与当前 Anima 模型兼容的权重。
- local.json、个人角色库、输出图片与模型均不纳入源码。模型和第三方组件适用各自的许可。

## 局部重绘与角色绑定

在 ComfyUI 的虚拟环境中进入项目目录，运行 `python -m pip install onnxruntime` 和 `python setup_detailer.py`。安装器从 [动漫面部检测](https://huggingface.co/deepghs/anime_face_detection) 和 [动漫手部检测](https://huggingface.co/deepghs/anime_hand_detection) 下载权重并校验 SHA-256。安装后可离线使用。关闭这两项时无需安装。

在画质与种子中勾选面部或手部。检测器按置信度选区，每人最多一张脸、两只手，按横向位置匹配人脸描述。检测到目标时另存 NekoCanvas_Detail 图片。手部重绘可能改变姿势或保留并指，建议与原图对照。参考图也会沿用原适配器。

角色绑定保存在本地 bindings.json。

多人面部细化会按横向站位读取各自的绑定，只在对应的人脸重绘时加载。避免同时把同一个角色 LoRA 设为全图 LoRA。交叉站位与严重遮挡可能导致匹配错误。先修复再导出，点击「查看原图」可以打开导出前的原始生成图。
