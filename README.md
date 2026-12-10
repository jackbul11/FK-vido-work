# FK-vido-work — 竖屏豪宅/高端房产 IP 自动化精剪工作流

面向高端房产与豪宅资产口播 IP（冰冰）的 Python + FFmpeg (`h264_nvenc` GPU 加速) 自动化短视频剪辑工程，支持 `1080×1920 @ 60fps` 电影级竖屏成片渲染、毫秒级 BGM 鼓点卡点、动态侧链混音、IP 上下运动轨迹构图、同色系 3D LUT 调色与 CC0 实录音效合成。

---

## 目录结构

```text
.
├── scripts/
│   ├── build_audio.py               # 12.mp4 音轨合成与 Freesound CC0 实录音效混音
│   ├── make_procedural_brolls.py    # 程序化空镜背景与撕纸画中画遮罩生成
│   ├── render_video.py              # 12.mp4 18镜自动成片渲染（1080x1920 60fps）
│   ├── build_audio_9301.py          # IMG_9301 精确时间轴、24.22s 卡点与无干扰中段 BGM 混音
│   └── render_video_9301.py         # IMG_9301 17镜精剪渲染（IP上下轨迹 + 64³ 3D LUT 同色系调色）
├── .agents/skills/
│   ├── luxury-ip-edit/              # 静奢竖屏 IP 剪辑模版 Skill（规范 + 分析/质检/60fps 渲染引擎）
│   └── sound/                       # Freesound 音效检索与下载 Skill
├── sfx/
│   └── typewriter_times.txt         # 打字机关键帧时刻表（配套 CC0 mp3 音效由本地放置）
├── 参考/
│   ├── 参考-封面.jpg                 # 视觉风格参考封面
│   └── 参考.srt                      # 参考视频字幕结构
├── 12月8日.srt                       # 12.mp4 原始字幕
├── .gitignore                       # 默认忽略大体积音视频与字体二进制文件
└── README.md
```

> **关于大体积媒体资源**：依据 `.gitignore` 规则，仓库仅版本控制脚本、字幕、配置与 Skill，不提交 `*.mp4`、`*.mov`、`*.mp3`、`*.wav`、`*.ttf` 等大体积本地媒体资产。本地运行前需按下方路径准备原片与素材。

---

## 核心特性

### 1. `IMG_9301` 静奢森系精剪管线（`build_audio_9301.py` + `render_video_9301.py`）
- **黄金钩子与 `24.22s` 毫秒级卡点**：从原片精选前 3 句留人开场，自动计算 `BGM/开头.mp3` 起始偏移，确保尾音落定瞬间精确踩中 `24.22s` 骤停气口，并衔接 6 镜头纯实拍素材鼓点蒙太奇。
- **纯器乐无干扰中段 BGM**：在同拍点无缝交叉淡化跳过 `BGM/中段.mp3` 中的英文人声段，结合人声活动包络实现呼吸感动态侧链避让。
- **IP 三态垂直运镜体系**：
  - **状态 A（上方放大）**：强互动句与核心金句时，IP 平滑上移并放大至 `1.16x–1.26x` 占据视觉中心；
  - **状态 B（下沉伴随）**：事实拆解、数据对比、动态双曲线与选项卡段落，IP 平滑缩降至下方圆角视窗，将视觉中心锁定在上方内容区；
  - **状态 C（全屏空镜）**：实拍航拍空镜（`素材/`）与 Nano Banana 同色系生成空镜无缝穿插，自动隐藏 NG 剪辑点与侧脸帧，营造留白呼吸感。
- **同色系 3D LUT 肤色保护调色**：构建 `64×64×64` 3D LUT，对户外草木选择性转调为低饱和「静奢黛青 · 墨玉森绿」同色系，同时完整保留人物自然肤色与唇色，并对全部城市/别墅实拍空镜统一色彩基调。

### 2. `12.mp4` 18 镜精剪管线（`build_audio.py` + `make_procedural_brolls.py` + `render_video.py`）
- 涵盖撕纸画中画（Torn-paper PiP）、逐字打字机动态字幕（同步 300+ 真实机械键盘击键音效）、透明磨砂信息卡片、程序化 3D 数据矩阵与暖色虚化光斑背景。

### 3. `luxury-ip-edit` 可复用剪辑模版 Skill（`.agents/skills/luxury-ip-edit/`）
- 将上述全部剪辑规范（1~3 句留人钩子精准卡 `开头.mp3` `24.22s`、6 镜头实拍蒙太奇、去英文人声中段 BGM、IP 上下三态运镜与互动句大图、同色系 3D LUT 调色、先出脚本确认再渲染、30 帧视觉质检）固化为工作区 Skill。
- 内置通用辅助脚本与引擎模块：
  - `scripts/analyze_footage.py`：一键探测原片、提取 10ms 级停顿分句、导出听写音频切片与 2 秒眼神接触表；
  - `scripts/engine.py`：可复用的 60fps 渲染引擎（含 `sage-emerald` / `mocha-gold` 两套同色系 64³ 3D LUT、ROI 合成、`State A↔B` 平滑垂直运镜、亚像素 Ken Burns）；
  - `scripts/qa_storyboard.py`：一键生成 30 帧成片抽帧质检表。
- **新视频一句话复用**：把新原片放进根目录，直接对 Agent 说「按 `luxury-ip-edit` 模版剪 `IMG_XXXX.MOV`，先出分镜脚本」即可自动按标准执行。

### 4. Freesound CC0 实录音效 Skill（`.agents/skills/sound/`）
- 内置音效检索脚本，可依据下载量、评分、时长与 CC0 授权筛选并下载转场 Whoosh、低频 Impact、翻页声、UI 提示音等真实录音素材至 `sfx/`。

---

## 运行环境与依赖

- **操作系统**：Windows（支持 NVIDIA GPU `h264_nvenc` 硬件编码；无 NVIDIA 显卡可将编码参数调整为 `libx264`）
- **外部工具**：`FFmpeg` / `FFprobe`（脚本默认路径 `D:\tool\autocut\ffmpeg.exe`，可按本机路径在脚本顶部修改 `FFMPEG` 常量）
- **Python 3.10+** 依赖包：
  ```powershell
  pip install numpy opencv-python pillow
  ```
- **本地资产准备**（置于项目根目录，不入库）：
  - 原片：`IMG_9301.MOV` / `12.mp4`
  - 字体：`南西油墨宋.ttf`（正文呼吸字幕默认使用 Windows 自带 `C:\Windows\Fonts\STZHONGS.TTF`）
  - 配乐：`BGM/开头.mp3`、`BGM/中段.mp3`、`BGM/中段1.mp3`
  - 空镜素材：`素材/*.mp4`
  - 实录音效：`sfx/fs_*.mp3`

---

## 快速使用

### 渲染 `IMG_9301` 成片

1. **生成精准时间轴与母带音轨**（输出 `timeline_9301.json` 与 `master_9301.wav`）：
   ```powershell
   python scripts/build_audio_9301.py
   ```
2. **预转码 60fps CFR 中间件并渲染 17 镜 1080×1920 成片**（输出 `IMG_9301_成片.mp4`）：
   ```powershell
   python scripts/render_video_9301.py
   ```

### 渲染 `12.mp4` 成片

```powershell
python scripts/make_procedural_brolls.py
python scripts/build_audio.py
python scripts/render_video.py
```

---

## 仓库地址

- GitHub: https://github.com/jackbul11/FK-vido-work.git
