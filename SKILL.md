---
name: gridpop-motion-poster
description: 将单张人物写真、潮流穿搭或生活照片制作成约 19.5 秒 60fps 全高清动态海报视频（MP4）。融合 3D 透视撞色网格、阶梯像素画框、48 格像素矩阵与五色吸管调色条、钢笔矢量轮廓、多光标协同拼图还原以及双微距局部特写卡，搭配 128 BPM 电子节拍与快门音效，终帧完整清晰定格 100% 原图。无需抠图、不调用生图模型、不联网拉取外链，宿主看图填 JSON，包内固定脚本单命令直出 MP4 与 6 帧质检图。
license: "MIT"
---

# 数字网格多光标拼图动态海报（端内固定脚本版）

**看图规划参数 JSON → 投放原图与 Skill 包 → 固定脚本单命令合成 MP4 与 6 帧质检图 → 私下看图验收 → 发布唯一 MP4 视频卡片。**

原图像素 100% 忠实保留，不重绘人脸或主体结构，也**不需要调用抠图工具或生图模型**。普通任务仅需 **1 次固定合成命令**：包内固定脚本自动完成原图 EXIF 校正、智能高对比撞色主题匹配、6 幕多光标拼图动画渲染、44.1kHz 立体声 128 BPM 同步音轨合成、60fps H.264+AAC MP4 编码及 6 帧关键画面质检图导出，同时附带零外链离线 HyperFrames 工程包作为备选。不联网拉取字体或外部脚本，不写临时代码，不修改包内任何文件。

## 执行

1. **看图并规划轻量视觉参数 JSON。** 观察用户照片的主体构图、色系氛围与人物面部位置，按 [输入与运行说明](references/input.md) 与 [六幕视觉与音轨规范](references/visual-architecture.md) 确定：
   - **视觉版式 `mode`**：默认 `"gridpop"`（数字网格潮酷画报）；用户偏好拍立得边框时填 `"polaroid"`，偏好纯净无边框画幅时填 `"pure"`。
   - **撞色网格主题 `theme`**：默认 `"auto"`（引擎按原图主色调自动挑选高对比撞色背景）；用户指定颜色时可选 `"lilac"`（电光紫）、`"lemon"`（柠檬黄）、`"mint"`（薄荷绿）、`"noir"`（暗夜黑）。
   - **声音模式 `audio`**：默认 `"electro"`（128 BPM 电子节拍 + 机械按键与快门音效）；用户打算自行配 BGM 时填 `"sfx"`（纯交互音效），需要静音填 `"mute"`。
   - **画幅比例 `aspect`**：默认 `"auto"`（竖图自动 `1080×1920`，方图 `1080×1080`，横图 `1920×1080`）；用户明确指定时可填 `"9:16"`、`"1:1"` 或 `"16:9"`。
   - **核心焦点 `focal_point`（可选但推荐）**：若照片中人物脸部或视觉核心明显偏离居中，填入归一化坐标 `{"nx": 0.0~1.0, "ny": 0.0~1.0}`（例如人物笑脸在偏右上位置可填 `{"nx": 0.68, "ny": 0.34}`），让主微距特写卡精准锁定核心五官。
   - **画报标题 `title`（可选）**：简练 2～4 个英文大词或短语（如 `"LOOK 01 // GOLDEN HOUR"`），不编造水印、真实姓名或视频编码字样；省略时自动生成。

2. **投放真实原图与 Skill 包。**
   - 调用 `sandbox_upload_files` 将用户原图投放到 `/workspace`（如 `"work_gridpop/source.jpg"`），后续一律使用上传返回的真实工作区相对路径。
   - 调用 `sandbox_upload_skills` 将完整 Skill 包投放到当前沙箱（已有有效投放路径时直接复用）。不得把素材代号（如 `user_image_xxx`）、`hostpath` 或 URL 当作沙箱本地路径。工具映射见 [宿主工具与路径](references/input.md#宿主工具与路径)。

3. **执行唯一固定合成命令。** 只替换包路径、输出目录和 JSON 参数；工作目录固定为 `/workspace`（`cwd` 填 `"."`）：

```text
python3 '<包路径>/scripts/render.py' --out '<工作区内本次输出目录>' --config-json '<本次任务的 JSON 对象>'
```

   - **硬性执行边界**：不要另开命令写 JSON 文件、写 HTML、探测依赖、联网装包、读取脚本源码或自写截图脚本；不要写内联 Python、临时适配器或修改包内任何文件。
   - 整个 JSON 必须作为 `--config-json` 的单个参数传入；Bash 外层用单引号包裹，JSON 内部若含单引号 `'` 则在 Shell 层写为 `'\''`。

4. **按 stdout JSON 状态续接。**
   - `status: "success"`：单命令已直接产出最终 60fps MP4（`artifact.relative_path`）与 6 帧关键画面质检图（`qa.keyframes_relative_path`），直接进入第 5 步验收发布。
   - `status: "needs_hyperframes_render"`（仅当沙箱缺少本地视频编码器，或显式设置 `"renderer": "hyperframes"` 时触发）：脚本已完成零外链离线工程包（`bundle.relative_path`，根目录含 `index.html` 与 `assets/js/gridpop-engine.js`）及 6 帧质检图；先按第 5 步私下查看质检图，通过后调用 `render_hyperframes_video` 按 `render_params` 提交渲染并等待最终 MP4 路径后再发布。
   - `status: "failed"`：依据 `error.code` 与 `error.remedy` 最多进行 **1 次**有明确依据的 JSON 参数修正后重跑同一命令，不循环重试。

5. **私下看图质检并发布唯一 MP4。**
   - **私下看图**：调用 `sandbox_download_files`，**只传 `file_paths`**（包含 `qa.keyframes_relative_path`，**省略 `publish_file_paths`**），检查 6 个关键时间点（Act 1 网格锁定 → Act 2 像素矩阵 → Act 3 矢量轮廓 → Act 4B 微距放大卡 → Act 5 光影终扫 → Act 6 完整原图定格）的合成效果。
   - **发布视频卡片**：通过下方质量门槛后，调用 `sandbox_download_files`，将最终 MP4 的工作区相对路径（`artifact.relative_path`）**同时原样填入 `file_paths` 和 `publish_file_paths`**，并等待异步发布终态成功。
   - **交付禁令**：严禁使用 `send_markdown_card` 发布、补发或代替视频成片；严禁将 `qa_keyframes.png`、`bundle/index.html`、`assets/audio.wav` 或 `report.json` 混入 `publish_file_paths` 交付给用户。仅安装 Skill 或缺少原图素材时不执行合成。

## 质量门槛

- **原像素 100% 忠实还原**：照片主体、五官、服饰、文字与色彩在最终定格帧（Act 6）100% 清晰无损呈现，不重绘、不裁切主体关键部位、无任何残留红线、放大框、阶梯边或光标遮挡。
- **6 幕视觉与节拍完整**：3D 透视撞色网格、阶梯像素画框、48 格像素矩阵与 5 色吸管条、钢笔矢量轮廓、40+ 光标三波细化与双微距放大卡按确定性时间轴紧密推进，并与 128 BPM 同步音轨严丝合缝。
- **零外链纯离线交付**：全部开源字体、渲染脚本与音轨均内置或离线生成，`checks.external_network_urls` 为 `0`。
- **单命令高效出片**：全程不调用抠图或生图模型，不在沙箱内额外编写临时代码。

## 对客沟通与停止准则

- 严格遵守宿主 System Prompt：全程使用简体中文；每次发起 Skill / Tool 调用前先输出简短自然的中文过渡句（不含省略号 `...` / `…`）；不向用户暴露内部素材代号、沙箱路径、工具名称、错误码或脚本细节。
- 最终 MP4 通过 `sandbox_download_files` 确认发布成功后，以 `🎥 ` 开头简短收尾（15～38 字，说明成片已生成并承接画面的撞色风格或主体特征），随后结束本轮，不再追加多余调用。
- 修正一次后仍失败、视觉质检不合格或发布受阻时，立即停止，不发布缺陷视频，并用自然简洁的中文如实说明当前状态。
