# gridpop-motion-poster（端内固定脚本版）

> **单张照片 → 3D 透视撞色数字网格 + 48 格像素矩阵与吸管采色 + 钢笔矢量轮廓 + 40+ 多光标协同拼图还原与双微距特写卡 + 128 BPM 电子节拍 → 19.5 秒 60fps 全高清动态海报视频（MP4），终帧定格 100% 完整原图**

专为**只能执行包内固定脚本、不临时写改代码、禁止运行时外网请求**的端内沙箱 Agent 环境设计。

---

## 核心特性

1. **单命令固定脚本直出 MP4（无需抠图、不调用生图模型、零现场写代码）**：
   - 宿主 Agent 看图构造轻量 JSON（自动规划撞色网格主题、焦点坐标与简练潮酷标题），只需执行**一条固定命令** `scripts/render.py --out <dir> --config-json '<JSON>'`，即可一次性产出 **60fps H.264+AAC MP4 成片**（含同步 128 BPM 立体声音轨）、**6 帧关键画面质检图**，以及**零外链离线 HyperFrames Canvas2D 工程包**（备选渲染路径）。
2. **6 幕紧密踩点视觉结构（约 19.5 秒，60fps）**：
   - **01 // GRID LOCK（0.0–1.4s）**：3D 透视撞色网格展开，多光标拖出阶梯像素画框与焦段锁定框；
   - **02 // PIXEL MATRIX（1.4–4.6s）**：48 格像素色块随节拍快速铺底，吸管光标提取画面真实 5 色色卡条；
   - **03 // VECTOR MESH（4.6–8.0s）**：钢笔工具沿高对比结构描摹纯净矢量线稿与红色 6 点追踪参考线；
   - **04A–C // 三波多光标协同细化 + 双微距特写卡（8.0–15.2s）**：背景→中景→主体核心三波次由粗到细四叉树精准还原，中段同步弹出两张红框 `2.2×–2.4×` 局部微距放大卡；
   - **05 // CLARITY FLASH（15.2–17.2s）**：光影终扫退去全部红线、标尺角标、阶梯边与放大卡，还原 100% 无损原图像素并打字机呈现画报标题；
   - **06 // LOOKBOOK READY（17.2–19.5s）**：快门定格、光标优雅滑离画布，留足约 2.0 秒纯享完整原图。
3. **100% 离线零外链与智能构图适配**：
   - 自动按原图横竖比匹配 `1080×1920`（9:16 竖屏）、`1080×1080`（1:1 方屏）或 `1920×1080`（16:9 横屏）；
   - 包内 `assets/fonts/` 直接内置 2 款 SIL OFL 1.1 开源字体（`JetBrainsMono-Bold.ttf`、`SpaceGrotesk-Bold.ttf`），零外网请求。

---

## 目录结构

```text
gridpop-motion-poster/
├── SKILL.md                             # 端内 Agent 执行规范与质量门槛
├── LICENSE                              # MIT 开源许可证
├── README.md                            # 项目说明
├── requirements.txt                     # Python 基础依赖 (Pillow, NumPy)
├── assets/
│   ├── fonts/                           # 内置 SIL OFL 1.1 开源字体与 OFL.txt
│   └── js/
│       └── gridpop-engine.js            # 纯离线 Canvas2D 确定性渲染内核（备选 HyperFrames 路径）
├── references/
│   ├── input.md                         # JSON 参数、宿主工具映射与固定命令
│   └── visual-architecture.md           # 6 幕节奏、撞色配色与音轨结构规范
└── scripts/
    ├── gridpop_engine.py                # 纯 Python 6 幕抗锯齿确定性帧渲染内核
    └── render.py                        # 单命令固定合成脚本（直出 MP4 + 6 帧质检图 + 离线工程包）
```

## 开源许可

MIT License，详见 [LICENSE](LICENSE)。
