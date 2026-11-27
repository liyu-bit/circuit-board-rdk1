# 全息桌游主机

> **全息桌游，重新定义线下相聚。**

线下聚会时，人们坐在同一张桌边，却常常各自看着手机。我们想做一台像台灯一样放在桌上的 AI 桌游主机，让大家通过共同的桌面游戏重新面对面互动。

主机计划结合顶部投影、视觉摄像头与端侧计算，将普通桌面变成多人共享的互动游戏空间。本次黑客松以中国象棋为首个验证场景：玩家用手势选子、落子，棋局通过桌面视觉效果和音效回应。

![全息桌游主机概念图](assets/images/hologram-tabletop-concept.jpg)

> 图片为产品体验概念设计。裸眼桌面投影整机仍在开发计划中。

## 项目进度

| 阶段 | 当前情况 |
| --- | --- |
| 视觉与空间感知 | 已完成电脑端摄像头采集、MediaPipe 手部关键点识别和四点 Homography 标定原型 |
| 象棋交互 | 已有浏览器棋盘原型，支持鼠标操作及摄像头指尖跟随、捏合确认的电脑端联调 |
| 前后端通信 | 当前原型使用本地 HTTP 服务与浏览器轮询；WebSocket 是设计文档中的目标方案 |
| 产品视觉 | 已有概念图、效果短片和完整产品场景预演 |
| 投影整机 | 投影仪光学标定、RDK X5 端侧部署和实体结构集成属于本次黑客松计划，尚待现场验证 |

### 电脑端手势象棋联调录像

[观看赛前软件 MVP 测试视频](assets/videos/pre-event-pc-mvp-calibration-pinch-chess.mp4)

这段约 4 分 35 秒的录像记录了投影硬件接入前的电脑端测试：通过 Iriun 摄像头观察桌面，在网页中标定桌面区域，识别手部指尖位置，并用食指指向、拇指捏合完成选子、落子及红黑轮流操作。它展示的是**屏幕棋盘与真实桌面手势联调**；录像中还没有向桌面投影棋盘，也没有验证 RDK X5 整机。

### 产品效果预演

视觉概念预演：[观看完整产品场景预演（145 秒）](assets/videos/concept-full-product-preview-145s.mp4) · [观看全息对战效果短片（10 秒）](assets/videos/concept-hologram-battle-10s.mp4)

以上为视觉概念预演，用于展示目标体验，不代表当前硬件实拍效果。

## 本次黑客松计划

1. 连接摄像头、投影仪和计算平台，完成桌面投射与摄像头视野标定。
2. 联调手势识别、空间映射、棋盘交互和音效反馈，重点优化误触与响应速度。
3. 完善现场对弈体验和演示流程；时间允许时再尝试棱镜悬浮效果或语音交互。

## 系统流程

```text
桌面摄像头 → 手部关键点识别 → 四点空间标定 → 棋盘位置映射
                                              ↓
桌面投影 ← 浏览器象棋画面 ← 本地 HTTP 桥接服务 ← 手势与落子状态
```

现阶段浏览器棋盘显示在电脑屏幕上。接入投影仪并完成真实桌面映射，是下一阶段的工作。

## 快速开始

### 直接体验棋盘

用浏览器打开 [`src/stage5_hologram_chess.html`](src/stage5_hologram_chess.html)，可以用鼠标体验棋盘、基础走棋交互、动画和音效。当前前端是 Canvas 2D 实现，画面中的立体感由视觉效果模拟。

### 运行摄像头手势联调

环境：Windows、Python、可用摄像头；当前代码使用 MediaPipe solutions.hands 接口，需安装兼容该接口的版本。

```bash
pip install -r requirements.txt
python -B src/hand_chess_bridge.py
```

也可以运行 [`scripts/run_hand_chess.bat`](scripts/run_hand_chess.bat)。启动后打开 `http://127.0.0.1:8765`，按页面步骤开启摄像头、标定桌面四角并开始操作。当前摄像头选择默认面向 Iriun 设备索引；不同电脑可能需要调整设备索引。

运行不打开摄像头的基础检查（需 Node.js）：

```bash
python -B src/test_hand_chess.py
```

## 仓库导航

```text
src/          浏览器象棋、手势服务、输入适配与测试
tools/        摄像头检查和空间标定工具
scripts/      Windows 启动脚本
docs/         阶段记录、分层架构与接口设计（详见 docs/00_stage_map.md）
assets/       概念图与压缩后的演示视频（images/ 、videos/）
research/     赛前研究材料（选题研究报告、往届项目库）
local_media/  本地视觉预演原片、Blender 工程和过程素材（不入库）
```

仓库按**参赛时间轴**组织，先读 [`docs/00_stage_map.md`](docs/00_stage_map.md) 了解目录与命名规则。赛前研究与取舍记录在 `docs/01_preparation/`，赛前原始材料在 `research/`，现场记录在 `docs/02_onsite/`。

架构文档从 [`docs/tech/00_master_overview.md`](docs/tech/00_master_overview.md) 开始。详细文档包含不同阶段的方案设想；实际实现状态以代码和上方“项目进度”为准。文档本机链接已改为相对链接。

## 开发依赖

Python 依赖见 [`requirements.txt`](requirements.txt)。启动手势服务需要摄像头，并会载入 MediaPipe；只体验浏览器象棋不需要安装 Python 依赖。
