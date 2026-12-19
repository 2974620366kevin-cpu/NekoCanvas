# Qwen3.5 · NekoCanvas 1.7

本机小样本测试，i9-14900HX，llama.cpp b13517，CPU 6 线程，Q4_K_M，2048 上下文，每条独立启动，温度 0。测试英文描述，未给图像准确率打分。两组分别运行，后台负载不同。角色用临时英文名占位，应用时还原角色库拼写。复测可调用 local_writer.infer(folder, size, text)，输入见 CASES。

## 1. 放学后的雨天，Alice害羞地撑着伞，Bella开心地挽着Alice的手臂，两人并肩走在街上。

- **0.8B** (2.79s) Rainy afternoon after school, Alice shyly holding an umbrella, Bella happily holding Alice's arm, walking together on the street.
- **2B** (5.01s) Rainy afternoon after school, Alice shies away while holding an umbrella, Bella happily holds Alice's arm, and they walk side by side down the street.

## 2. 右边的Alice穿灰色格纹背带裙，左边的Bella穿深蓝风衣，只有Alice在挥手。

- **0.8B** (7.63s) The right side of the image features Alice wearing a gray checkered skirt, while the left side shows Bella in a navy blue trench coat. Only Alice is waving.
- **2B** (5.22s) Alice stands on the right wearing a gray plaid skirt with suspenders, Bella stands on the left in a navy blue trench coat, and only Alice waves her hand.

## 3. 她左手拿红伞，右手抱着一本蓝色的书，正面全身，鞋子完整入镜。

- **0.8B** (3.47s) A woman stands facing forward, holding a red umbrella in her left hand and a blue book in her right hand. Her full body is visible, and her shoes are fully captured in the frame.
- **2B** (4.65s) A full-body front view of a woman holding a red umbrella in her left hand and a blue book in her right hand, with her shoes clearly visible.

## 4. 不要看镜头，闭着眼微笑，背景不要有文字。

- **0.8B** (7.71s) Do not look at the camera, smile with closed eyes, and the background should not contain any text.
- **2B** (4.97s) A person with closed eyes and a gentle smile, facing away from the camera, with no text in the background.

## 5. 窗外在下雪，室内是暖黄色灯光，女孩坐在窗边看书，桌上有一杯热茶。

- **0.8B** (3.01s) Snow falls outside while warm yellow lights illuminate the room; a girl sits by the window reading, with a steaming cup of tea on the table.
- **2B** (4.81s) Snow falls outside the window while warm yellow indoor lighting illuminates the room. A girl sits by the window reading a book, with a steaming cup of hot tea on the table beside her.

## 6. 不是夜晚，而是清晨，空荡荡的站台上只有一只黑猫，没有人。

- **0.8B** (4.6s) A lone black cat stands alone on a deserted platform at dawn, no one present.
- **2B** (4.75s) A wide shot of an empty morning train station platform, bathed in soft morning light. A solitary black cat sits alone on the concrete floor, facing slightly left. No people are visible anywhere on the platform.

## 7. Alice把白花递给Bella，Bella双手接过，Cara在后面拍照。

- **0.8B** (3.04s) Alice hands a white flower to Bella, who takes it with both hands while Cara takes a photo behind them.
- **2B** (5.68s) Alice hands a white flower to Bella, who accepts it with both hands. Cara takes a photo behind them.

## 8. 保留蓝色长发和黑色发带，把校服换成白色连衣裙，背景改为海边。

- **0.8B** (4.23s) A character with long blue hair and a black hairband is wearing a white dress instead of a school uniform. The background depicts a seaside scene.
- **2B** (4.35s) A girl with long blue hair and a black headband stands on a beach, wearing a white dress instead of a school uniform.
