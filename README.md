![NekoCanvas · 你的二次元插画创作乐园](docs/banner.svg)

<div align="center">

### 你的二次元插画创作乐园

说一句想画什么，再接着告诉小猫想改哪里。

**[🐾 下载稳定版](https://github.com/2974620366kevin-cpu/NekoCanvas/releases/latest)**　 · 　[🌱 下载源码](https://github.com/2974620366kevin-cpu/NekoCanvas/archive/refs/heads/main.zip)　 · 　[English](README.en.md)

Windows 本地绘画　 · 　无需生图 API Key　 · 　[MIT 开源](LICENSE)

</div>

![NekoCanvas 2.3 对话画室](docs/studio23.png)

### 2.7 · 多人画面也能接着改

| 在对话里这样说 | 小猫会怎么画 |
| --- | --- |
| 左边祥子穿白毛衣捧着咖啡，右边爱音穿绿外套看书，两人在窗边咖啡馆，半身 | 分别记录两人的服装、动作和道具 |
| 右边改成挥手，其他不变 | 尝试定位右边的人，只重绘她的局部区域，另存一张 |
| 再让她闭眼 | 延续刚才的对象，只调整爱音的眼部。对象不明确时会追问 |
| 让左边的祥子闭眼，右边不变 | 基于上一张修改眼部，保留刚才的挥手 |
| 把背景换成图书馆 | 带着已修改的角色描述重绘整张，构图可能变化 |

第一次使用局部修改时，确认后会下载约 24 MB 的面部和手部检测模型，并按需安装 ONNX Runtime。图像保留在本机。请一次指定一个人。人物重叠或无法定位时可能无法修改。蒙版外沿用原图，蒙版内的发型、表情和周围细节也可能变化。点「前后对比」可拖动分隔线检查。

- **画风和增强包**　可选轻画风或叠加至多 3 个增强包（LoRA）。本地导入离线读取触发词并筛查已知的不兼容架构，识别结果仍需结合模型作者说明。主动查询元数据时会向 Civitai 发送文件的 SHA-256 摘要。
- **下载通道**　增强包库支持魔搭、HF 镜像与国际源。本地千问模型可通过镜像或 Hugging Face 下载。精细绘图默认启用 RescaleCFG，可在对话偏好中关闭。

### 2.5 · 让千问记录谁在做什么

本地千问将复杂描述拆成场景、互动和每个人的细节，用于画面构图和分区绘制。可直接说「开启看图自动修正」。安装视觉组件后，程序会检查人数、裁切、左右站位、服装颜色与道具，发现可处理的偏差时最多补画一次，保留第一张。视觉判断可能出错。也可以说「关闭看图检查」。

### 2.4 · 从喜欢的那一张接着改

每张图都有编号。说「回到第一张」，再说「背景换成海边」，前后对比会显示第一张和新图。说「换个主题，画雨中的小镇」可以放下旧描述。侧栏搜索会匹配对话中途写过的内容。

### 2.3 · 直接说想画什么

输入描述即可画图。说「背景不对」后，小猫会先问想换成什么。接着说「换成海边」，或说「用第一张，把图书馆换成海边」。需要指定双人图里的某个人时，可以直接回答「右边那个」。手动选角色、服装和场景预设请切到高级模式。

### 2.1 · 对话画质与动作

对话使用完整正负预设。装有精细模型时默认 32 步精细插画，高级模式可选 10 步快速预览。点新作品下方的「提示词」查看实际正负条件。角色、服装和常用动作优先从预设库读取，本地千问翻译其余细节。试试「祥子在音乐教室弹钢琴」→「背景换成图书馆」→「换成看书」。双人可说「左边改成挥手」。未指定局部修改时，调整动作通常会重绘整张。

### 2.0 · 从一句话开始

直接输入描述，按 Enter 画一张，Shift + Enter 换行。第一次使用会提示安装本地助手。接着说「背景换成日落时的海边」，就能沿用上一次的种子重新绘制，画面细节可能变化。想换一种画法就点「再画一张」，它会使用新种子。用「前后对比」查看修改前后的两版。

从顶部切换到「高级模式」，可以手动设置多人构图、试衣间、增强包、参考图等。点作品下方的「高级精修」可在确认后复用参数。普通对话与手动画布的草稿互相独立。

对话内容和参数只保存在本机 conversations.json。删除对话会保留图库作品。删除图库图片后，对话中不再显示该图，文字记录会保留。

| 🎀 选好主角 | 🎨 安排画面 | 💌 收藏灵感 |
| :--- | :--- | :--- |
| 单人或 2–4 人合绘，分别指定服装、动作与表情。 | 搭配光线、场景和画风，先快速预览，再精细绘制。 | 保存个人卡片，对比两次绘制，复用喜欢的参数。 |

### 高级模式 · 看图挑选，再动笔

![高级模式](docs/advanced20.png)

| 55 套服装 | 30 个动作 | 60 个场景 |
| --- | --- | --- |
| ![小衣橱](docs/fashion.png) | ![动作](docs/poses.png) | ![场景](docs/places.png) |

点开分类即可选择图卡，也可以切换为列表。插画在本地绘制，帮助判断大致效果。标有 ♥ 的卡片来自本机图库，点「隐藏作品」可仅看示意图。支持中英文名称和提示词搜索。

**把喜欢的作品变成卡片封面。** 点击卡片右上角放大按钮，查看完整提示词和大图。可按文件名搜索图库、只看收藏，点选作品即可设为本机封面。「恢复自动」会重新匹配作品，保留原图。返回时会保留搜索条件和浏览位置。

<details>
<summary>展开看看 · 英文工作台和「雨夜书店」预设</summary>

![NekoCanvas](docs/studio.png)

![Rainy bookstore](docs/workspace.png)

</details>

## 1.9 · 猫猫看图

「一句话画图」旁点 **看图检查**。首次安装 [Qwen3.5-2B 视觉组件](https://huggingface.co/unsloth/Qwen3.5-2B-GGUF) 约需 668 MB，未装 2B 时共约 2 GB。默认关闭，已手动启用的设置保留。看图在本机 CPU 上完成，每次约需十几秒，全身图多检查一次。

- **仅提示** 在作品信息里查看主体人数、脚部入镜情况及场景、动作、衣着描述。仅对部分关键词做比对，不能确认角色身份、肢体结构或全部细节。
- **允许补画一次** 仅当要求全身、初查未确认脚部入镜且复查判断裁切时，尝试调整构图再画一张，保留两版。判断冲突会提示待确认。补画也可能出错。
- **关闭检查** 不额外占用看图时间。手动生图和已有图库不自动检查。

## 1.8 · 一句话画图

在画面描述里写「祥子穿蓝色连衣裙在图书馆微笑挥手的全身照，不要路人」，点 **一句话画图**。自动处理角色、英文、构图与常见排除项，直接排队画一张。首次使用可确认安装轻量助手，两款都装好时优先用 2B。仅沿用当前画质，手动预设、增强包和参考图请用原有「生成图片」。

本次打开窗口期间，点 **继续改**，输入「背景换成日落时的海边，其他不变」或「把蓝色换成白色」。优先在中文原句里替换能定位的词，其他修改交给模型改写。沿用上一条助手任务的种子重新生成，画面细节可能变化。需要换角色时请写完整的新描述。

## 1.7 · 猫猫助手

输入中文，点 **英文预览 → 一键安装 → 生成英文预览**。可改英文，再应用或撤销。空白时可体验双人示例。默认轻量 0.8B，想对比服装细节可选 2B。首次下载约 561 MB 或 1.31 GB，第二个模型共享运行程序。需要能访问 GitHub 与 Hugging Face。安装在 ComfyUI 下的 NekoCanvas-AI 目录，翻译时用 CPU，无需密钥。无需助手时仍可直接智能拆解。

![英文预览](docs/writer.png)

请检查否定、人物位置与动作。并肩走路时可选全身构图，会关闭分区，换取更连贯的画面。近景与肢体接触仍可能不准。[查看 8 组实测](docs/writer-test.md)

[llama.cpp](https://github.com/ggml-org/llama.cpp) · [Qwen3.5 0.8B GGUF](https://huggingface.co/unsloth/Qwen3.5-0.8B-GGUF) · [2B GGUF](https://huggingface.co/unsloth/Qwen3.5-2B-GGUF)

## 1.6 · 用一句话安排合绘

在「画面描述」输入下面这句，点 **智能拆解**。先看人物卡片，再点 **应用到画布**。空白时点按钮也可以预览这个例子。

> 右边是千早爱音穿格纹背带裙，挥手，左边是丰川祥子穿深蓝风衣，微笑，雨后街道，正面全身

![拆解预览](docs/director.png)

**检查描述 → 查看模型提示词** 可看正向、负向及启用分区后每个人的描述。下面是本地快速预览的一次结果，种子 1600、左右各 50%。动作和表情可能偏离描述。

![双人合绘实测](docs/duo16.webp)

拆解在本机按预设和别名匹配，支持 1–4 人。请把动作和服装写在人名后，用逗号分开。双人互动会覆盖个人动作，也可以选择仅用个人动作。未匹配的细节留在描述框，否定句不会自动变成负向词。应用合绘会重设人物、站位、参考图和增强包，可点 ↶ 恢复本次拆解前的草稿。

## 1.5 · 角色与构图

![角色头像库](docs/portraits.png)

| 服装实图 | 动作实图 |
|---|---|
| ![服装实图](docs/outfit15.png) | ![动作实图](docs/motion15.png) |

本版内置 77 张角色头像、55 套服装和 30 个动作的 Anima Turbo 本地生成样图，实际出图会有差异。点头像上的星星，再用「常用 → 补齐头像」，可以为缺少实图的角色排队生成头像。每批最多 8 张，确认后使用本机显卡，结果保存到图库。也可在卡片详情里单独生成样图、指定封面或对照示意图。

| 站位编辑 | 双人生成实测 |
|---|---|
| ![三人构图](docs/composition.png) | ![左右分区 60/40](docs/duo.webp) |

在多人合绘里点击「调整构图」，拖动头像或点击箭头交换人物，动作、服装和表情随人移动。拖动分隔线调整宽度，点「应用分区引导」后写入草稿，高清细化也会沿用。分区只引导左右位置，无法保证人物精确落点。增减人数后恢复均分。

<!-- APP_GUIDE -->
### 角色试衣间

![同一角色三套搭配](docs/fitting.png)

单人模式选好角色后，打开「试衣间」，选择 1–4 套服装。试画共用同一个种子，保留描述、场景、动作和已启用的增强包。请先移除参考图并检查手写服装是否冲突。试画优先使用快速模型，跳过细化，结果自动保存到图库。点「采用搭配」才会把服装和种子写回草稿。相同种子无法保证面部和姿势完全一致。对比组保留到本次退出。


## 2.7.0 · 首次安装与升级

**使用本页的 2.7 源码**　点顶部「下载源码」，解压后双击 **Start-NekoCanvas.bat**。首次使用可按向导安装环境和模型。

**使用稳定版**　点「下载稳定版」，以发布页列出的版本为准。完整解压版本包（例如 **NekoCanvas-v2.7.0.zip**）后，双击 **NekoCanvas.exe** 或 **Start-NekoCanvas.bat**。启动器尚未签名，请保留同目录程序文件。设置里可以创建桌面快捷方式。

**从 1.3 或预览版升级**　关闭软件，解压到新目录，保留旧目录和原有模型。将旧目录中已有的 local.json、preferences.json、custom-presets.json、anima-characters.json、favorites.json、covers.json、bindings.json、draft.json 和 pack-library.json 复制到新目录。如果 local.json 未指定 output 路径，还需复制 generated 文件夹。需要时可重新接入原有 ComfyUI。软件无需 GitHub 密码。

- **首次引导**　检查基础模型文件，选择「试试雨后花园」填入示例。它不会自动提交图片任务。
- **语言**　在设置中切换中文或 English。主要创作控件已支持英文，角色和卡片名保留原文，部分高级工具、报错和经典版仍为中文。
- **小猫启动器**　在 Windows x64 上双击 `Build-Launcher.bat`，使用系统 .NET Framework 编译器生成未签名的 `NekoCanvas.exe`。以后双击它启动，保留同目录程序文件。
- **更新**　设置中可手动检查或开启启动时检查，默认不联网检查。仅查询 GitHub 正式版。有摘要时可下载至 updates 并验证 SHA-256，否则请打开 GitHub。选择安装后会在程序旁边创建新版本文件夹，复制设置和个人卡片，并使用原图库路径。关掉原版后从新目录启动。旧版和图库不会被删除，请保留旧目录。

## 第一次打开

1. 将 ZIP 完整解压到可写目录，如 `D:\Apps`。双击 `Start-NekoCanvas.bat`。已有环境可直接选「接入已有 ComfyUI」，选择含 main.py 和 .venv 的根目录。
2. 新电脑选择安装位置，建议短路径，如 `D:\AI`。想直接用中文写描述就勾选「中文自由描述」，首次体验可暂不选「精细插画」。点击「安装并启动」，保持窗口开启。无需另装 Python、Git 或填写 API Key。
3. 打开工作台后选「场景 → 雨后街道」和一个角色，使用快速预览，按 Ctrl + Enter。首次载入较慢，图库出现第一张图即完成验证。以后双击同一个启动文件即可。

**自动安装条件**　Windows 10/11 x64，NVIDIA 算力至少 7.5，驱动版本 580 或更高，至少预留 27 GiB，含精细模型预留 33 GiB。显存不足时先关闭高清细化。需能访问 GitHub、Astral、PyTorch、PyPI 和 Hugging Face。基础模型约 5.63 GB，中文翻译另加 0.32 GB，精细插画另加 4.18 GB，运行环境另计。

**重试与补装**　双击 `Setup-NekoCanvas.bat`，选择原来的上级目录，向导会复用 NekoCanvasRuntime。模型支持断点续传和 SHA-256 校验。若失败，检查该目录内的 installation.log 和窗口提示。若系统策略禁止脚本运行，请遵循本机策略，参考下方手动安装说明。缺少界面组件请安装 [WebView2 Evergreen](https://developer.microsoft.com/microsoft-edge/webview2/)。

## 我的预设

打开动作、场景、服装、表情、画风、袜装或面部细节，点「新增」。例如名称填「雨夜书店」，描述填 `quiet bookstore, rainy night, warm window light`，点「保存并使用」。中文描述需要本地翻译，保存时会转成英文。

- 点「我的预设」只看个人卡片，点「我的 · 编辑」可改名、修改描述或二次确认删除。内置卡片受保护。多人模式可在每个人的设置里选不同的动作、表情、服装。
- 个人卡片保存在程序目录的 custom-presets.json。换电脑可关闭工作台后单独备份或迁移此文件。删除卡片会清除当前选择，已生成的图片保留。旧配方若引用被删改的卡片，请重新检查描述。
- 分享源码请使用干净的 Git 归档，避免打包整个使用中的目录。图片、草稿、密钥和本机设置应留在自己的电脑上。联网搜索和下载增强包需访问第三方服务。

## 许可

NekoCanvas 自有代码采用 [MIT](LICENSE)。模型、运行环境和增强包各自遵循上游条款，安装前请阅读 [Anima](https://huggingface.co/circlestone-labs/Anima)、[翻译模型](https://huggingface.co/Helsinki-NLP/opus-mt-zh-en) 和 [ComfyUI](https://github.com/Comfy-Org/ComfyUI) 的说明。

## 桌面工作台

启动器默认打开 WebView2 工作台。原有 ComfyUI、模型、图库、角色库、收藏、增强包和本机配置可以继续使用。升级前保留旧版目录，解压后仅替换程序文件。个人配置、模型和图片不在发布包内。

- 左侧切换画布、图库和收藏。图库能按文件名、角色及提示词搜索。作品预览是压缩后的显示副本，原始 PNG 在「目录」中。
- 中间滚轮缩放，拖拽平移，双击切换原始尺寸和适应窗口。左右键切换作品，F 进入专注模式，Esc 返回。点「对比」选第二张，拖动分隔线。点「重绘」打开局部修改工具，结果另存。
- 右侧输入描述，选角色、服装、场景和画风。预设与手写内容分开保存，「检查描述」能查看组合内容和常见冲突。Ctrl + Enter 提交。当前草稿自动写入本机 draft.json，含设置和参考图路径，不包含图片。
- 多人模式按从左到右选 2 至 4 人。点击每个角色右侧的设置可分别选动作、表情和服装。已选择人物互动时优先按互动绘制。
- 选角色后进「增强包」查找匹配资源或在「已安装」选择本地文件。可在增强包设置中记住角色绑定。切换参考图与增强包会关闭另一项。选中角色后点画布的作品信息，可把作品设为该角色的封面。
- 设置中可打开经典版，使用原有环境检查、预设封面管理等工具。两版共享本机文件，各自管理队列。建议只从一个窗口提交任务。缺少新界面依赖时程序会尝试打开经典版。也可在项目目录使用 ComfyUI 环境的 python.exe 运行 `anima_prompt.py --classic`。

### Windows 界面依赖

新界面使用 [Microsoft Edge WebView2 Runtime](https://developer.microsoft.com/microsoft-edge/webview2/) 和 [pywebview](https://pywebview.flowrl.com/)。若未安装 WebView2，请从微软页面安装 Evergreen Runtime。启动器会检查 pywebview。已安装旧版且直接运行 Python 的用户，在 ComfyUI 根目录执行以下命令后重启。

```powershell
& .\.venv\Scripts\python.exe -m pip install pywebview
```

## 手动安装 · 仅在需要自行搭建时使用

下文使用独立 Python 虚拟环境。其他系统未验证。便携版的 python_embeded 和部分桌面版目录不能直接交给当前启动器。若目录内缺少 .venv，请按下面的步骤另建一套环境。

### 1. 准备 ComfyUI

先装 [Git for Windows](https://git-scm.com/download/win)、[Python 3.12 64 位](https://www.python.org/downloads/windows/)（含 Python Launcher 和 Tk）及适合显卡的驱动。预留足够磁盘空间，建议先只装快速模型。打开 PowerShell，下面示例使用新的 D:\ComfyUI 目录，若已经存在请换目录，不要覆盖已有安装。

```powershell
git clone https://github.com/Comfy-Org/ComfyUI.git D:\ComfyUI
Set-Location D:\ComfyUI
py -3.12 -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install --upgrade pip
```

先在 [PyTorch 安装选择器](https://pytorch.org/get-started/locally/) 选择 Windows、Pip、Python 和驱动支持的 CUDA 版本，把页面给出的命令开头 pip 或 pip3 换成 `& $py -m pip`，保留其余参数，在同一窗口运行。然后执行以下命令。重新打开 PowerShell 时，先回到 ComfyUI 目录并重新设置 $py。

```powershell
& $py -m pip install -r requirements.txt
& $py -m pip install Pillow Send2Trash requests safetensors pywebview
& $py -c "import torch, tkinter; print('CUDA:', torch.cuda.is_available())"
```

NVIDIA 机器应显示 CUDA: True。若显示 False，先检查显卡驱动和安装的 PyTorch 版本。更多说明见 [ComfyUI 官方手动安装指南](https://docs.comfy.org/installation/manual_install)。

### 2. 放好三个基础模型文件

从 [Anima 官方文件库](https://huggingface.co/circlestone-labs/Anima/tree/main/split_files) 按下表下载。路径均相对 ComfyUI 根目录，保留原文件名。先看作者许可。不要把网页另存为模型。

| 用途 | 下载 | 放入目录 |
|---|---|---|
| 快速底模，推荐先装 | [anima-turbo-v1.1.safetensors](https://huggingface.co/circlestone-labs/Anima/blob/main/split_files/diffusion_models/anima-turbo-v1.1.safetensors) | models/diffusion_models |
| 文本编码，必需 | [qwen_3_06b_base.safetensors](https://huggingface.co/circlestone-labs/Anima/blob/main/split_files/text_encoders/qwen_3_06b_base.safetensors) | models/text_encoders |
| 图像解码，必需 | [qwen_image_vae.safetensors](https://huggingface.co/circlestone-labs/Anima/blob/main/split_files/vae/qwen_image_vae.safetensors) | models/vae |

可另装 [anima-aesthetic-v1.1.safetensors](https://huggingface.co/circlestone-labs/Anima/blob/main/split_files/diffusion_models/anima-aesthetic-v1.1.safetensors) 到 models/diffusion_models 以使用精细插画。普通生图两种底模任选其一，局部重绘需要快速底模。

### 3. 启动并生成第一张图

完整解压 NekoCanvas 到可写目录，双击 Start-NekoCanvas.bat。首次选择包含 main.py 和 .venv 的 ComfyUI 根目录，例如 D:\ComfyUI。启动器会提示补充缺失的常用组件。如需检查文件，点「设置 → 本机检查与安装指南」。

先选「快速预览」，输入 `white cat sleeping on a lilac blanket, morning sunshine, anime illustration`，点「生成图片」。首次加载可能较慢。程序会自动在本机启动 ComfyUI，新配置默认端口 8192。无需另开同端口的服务。默认作品在 NekoCanvas/generated/anima，点「打开目录」即可查看。local.json 记录环境位置，旧配置可以继续用。

### 4. 按需启用其他能力

- 中文角色和预设直接展开为英文，不用翻译模型。自由输入中文时，在 ComfyUI 目录运行下面两条命令下载 [本地翻译模型](https://huggingface.co/Helsinki-NLP/opus-mt-zh-en)，完成后重启。
- 参考图需把 [anima-base-v1.0.safetensors](https://huggingface.co/circlestone-labs/Anima/blob/main/split_files/diffusion_models/anima-base-v1.0.safetensors) 放入 models/diffusion_models，把 [snapref_v2s_pre1_fp8.safetensors](https://huggingface.co/0ppxnhximxr/snapref-v2s/blob/main/snapref_v2s_pre1_fp8.safetensors) 放入 models/loras。按 [SnapRef 作者说明](https://github.com/ArcAnima/SnapRef) 将仓库中的 comfyui_nodes/snapref 文件夹复制为 custom_nodes/snapref。确认有 custom_nodes/snapref/__init__.py，仅保留一份，重新启动本机后端。
- 对话里第一次使用局部修改时可确认安装检测组件，也可按文末「局部重绘与角色绑定」步骤手动安装。不安装也能手动框选。
- 显存不足可先用快速预览，关闭高清细化、参考图和手部修复。连接失败请检查端口冲突、输出目录中的 comfyui.log 和 local.json 的 comfy 路径。若下载后找不到文件，检查文件名是否多了 (1) 或重复扩展名。

```powershell
& $py -m pip install transformers sentencepiece sacremoses huggingface_hub
& $py -c "from huggingface_hub import snapshot_download; snapshot_download('Helsinki-NLP/opus-mt-zh-en', local_dir='prompt-translation/opus-mt-zh-en', allow_patterns=['*.json','*.spm','pytorch_model.bin','model.safetensors'])"
```

## v1.1 增强包库与队列

1. 在单人模式选角色，点主界面「增强包库」。输入框会带入当前角色。点「在线搜索」查找 Civitai 的 Anima LoRA，留空搜索热门资源。角色预设中文名会映射为英文，英文全名无结果时会再尝试最后一个词。短名可能重名，请核对作品和作者。
2. 也可粘贴 Civitai 模型或版本链接、Hugging Face 公开仓库或文件链接。仅粘贴普通链接，请勿粘贴带密钥的链接。Hugging Face 根据名称、标签和文件筛选 Anima 候选，无法保证兼容。可点「作者页面」核对底模、授权、用法和触发词。
3. 选择版本。若作者提供多个触发词选项，默认填入第一项，可以下拉选择或手动编辑。点「下载并选用」，回到设置点「应用」或「记住此角色」。已安装文件可离线使用。只想导入任意本地包时用「角色增强 → 导入文件」。
4. 不用填写密钥。公开包点「下载并选用」。如果网站要求登录，点「浏览器下载」，在默认浏览器登录并下载当前版本。保持增强包库打开，程序会等待系统下载文件夹中的同名文件（包括浏览器添加的数字后缀），校验一致后自动复制导入。最多等待 10 分钟。另存到其他位置或改名后，点「取消」再点「选文件」。软件不会读取浏览器凭据，也不会删除下载原件。访问权限由作者和网站决定。
5. 在线导入限制为具有 SHA-256 的 .safetensors，单文件上限 1 GiB。程序核对下载摘要和 LoRA 权重，不覆盖同名不同内容文件。来源和触发词保存在本机 pack-library.json。搜索和下载会连接所选服务，搜索词会发往 Civitai。生图仍在本机进行。选中带有公开示例的 Civitai 结果时，从其图片服务载入预览。示例仅作参考。

生成时可修改提示词和参数，点「加入队列」保存下一组设置。「生成队列」可调整优先顺序、取消等待任务、查看最近结果。「停止本组」在当前图片结束后跳过该组剩余图片，下一组照常运行。等待任务仅保留在当前会话。

「画质与种子」有快速试稿、精细插画、高清细化三种方案。高清方案在多人合绘下会在第二次采样时按放大后尺寸重建分区。在经典版点击标题下「检查本机环境」可检查模型和组件。

## v0.9 参考人物与局部重绘

**只参考合照中的一个人**

在单人模式选择图片，或从历史图库打开大图并点「用作参考」。点「框选」，选择「识别人脸」后按从左到右的编号选人。也可以直接拖动方框，用滚轮调大小。把发型、脸和标志性配饰留在框里，尽量排除其他人的特征。确认后可点「已框选」调整或恢复全图。此操作只裁剪送给模型的临时副本。

- 「角色」适合换装和动作。「角色和画风」兼顾人物与视觉风格。「仅画风」需要另写人物描述。
- 「均衡」沿用旧版设置。想保留更多特征选「紧跟参考」，动作或换装不够明显选「自由发挥」。参考强度和选区随作品设置保存。源文件移走后需重新选择。
- 识别人脸依赖下方可选的动漫面部检测器。最多显示五个人物，遮挡和侧脸可能影响检测。可随时手动选框。

**修改一处细节**

点主界面预览图或历史图库中的图片，选择「局部重绘」。拖动选框，四周留一点空间。点眼睛、头发、手部、衣物或背景示例，再按需要修改描述。默认「适中」，仅改善细节可选「轻修」，改变颜色或形状可试「明显」。

重绘使用本地 Anima Turbo，按方形区域生成并柔化边缘，不继承整图参考或增强包。结果另存为 NekoCanvas_Edit 文件。原图、提示词、种子和选区的关联随图记录。打开结果点「从原图重试」可以调整之前的选区、提示词和强度，重试会使用新种子。原图需保留在原位置。

**检查效果**

重绘成功后自动打开左右对比。左右拖动分界线，左边是原图，右边是新图。也可在大图页点「选图对比」选择另一张图片。长宽比不同的图片按比例居中展示。

## v0.8 使用指南

- 历史图库按输出目录中的 PNG 文件显示，每隔约一秒同步。卡片点「删除」或大图点「移到回收站」，确认后仅移走该张图片。收藏和预设封面不会保留图片副本。原图、细化图和导出图独立管理。放回原路径后，保留的收藏、封面与 .recipes 设置可再次使用。回收站不可用时可在资源管理器自行管理文件。
- 在灵感库点「封面」，从当前图片目录选择作品。删除该作品后自动回退到其他匹配图片或文字。
- 画质旁选择张数，按相同设置逐张生成，种子从首张依次递增。点「本张后停止」保留已完成的作品。出错时停止队列。
- 「整理提示词」按完整行去重，将单独一行的常用中文标签（例如「正面全身，柔光」）展开为英文，保留无法完整识别的句子。可按 Ctrl+Z 撤销。多人模式只展开公共描述。
- 「增强包库」→「精选」→ 选用 →「应用」。精选包从 Hugging Face 下载，按固定版本和 SHA-256 校验。画风包改变全图，不保证角色相似度。使用前请查看作者说明和授权：[绝区零线条](https://huggingface.co/wesjos/Anima-ZenlessZoneZero-Lora)、[原神卡牌](https://huggingface.co/wesjos/Anima-Genshin-TCG-Lora)、[BackGwa](https://huggingface.co/BackGwa/Character-LoRA-Anima)。压缩包不含权重。

## 采样进度与瀑布流图库

生成过程中显示当前阶段、采样步数和阶段百分比。100% 表示这一轮采样结束，仍可能需要解码、细化和保存。未收到进度时显示等待动画，以保存提示为准。历史页按图片比例分列，滚轮浏览，每页最多 32 张。角色卡片显示所属作品和英文名。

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

在包含 setup_detailer.py 的 NekoCanvas 文件夹中打开 PowerShell，按实际安装位置修改第一行，执行以下命令。

```powershell
$py = "D:\ComfyUI\.venv\Scripts\python.exe"
& $py -m pip install onnxruntime
& $py .\setup_detailer.py
```

安装器从 [动漫面部检测](https://huggingface.co/deepghs/anime_face_detection) 和 [动漫手部检测](https://huggingface.co/deepghs/anime_hand_detection) 下载权重并校验 SHA-256。安装后可离线使用。关闭这两项时无需安装。

在画质与种子中勾选面部或手部。检测器按置信度选区，每人最多一张脸、两只手，按横向位置匹配人脸描述。检测到目标时另存 NekoCanvas_Detail 图片。手部重绘可能改变姿势或保留并指，建议与原图对照。参考图也会沿用原适配器。

角色绑定保存在本地 bindings.json。

多人面部细化会按横向站位读取各自的绑定，只在对应的人脸重绘时加载。避免同时把同一个角色 LoRA 设为全图 LoRA。交叉站位与严重遮挡可能导致匹配错误。先修复再导出，点击「查看原图」可以打开导出前的原始生成图。
