> 文档状态：设计资料，包含历史方案与待验证目标。当前实现为 HTTP 轮询、捏合确认；以仓库 README 和代码为准。性能数字与整机效果需实测验证。

# 【02 软件环境与通信层专项文档】系统进程架构、通信协议与 Mock 验证

> [!NOTE]
> **本层职责**：搭建跨平台（Windows 赛前验证 + Ubuntu ARM64 赛时开发板）的软件运行底座，并通过低延迟的本地 `WebSocket` 数据总线，把后端的“视觉空间感知”与前端的“全息 3D 渲染”彻底解耦。
> **为什么这一层极其重要**：因为解耦之后，**写前端特效的人（或 AI）根本不需要管摄像头怎么写，写摄像头手势的人（或 AI）也根本不需要管象棋特效怎么画**！只要双方遵守本层的 JSON 通信协议，两边写完一拼就能直接跑通！

---

## 一、 软件层包含哪些具体部分？

本层采用 **“双进程松耦合架构（Python 视觉进程 + Chromium 浏览器渲染进程）”**，共包含 3 个核心部分：

```mermaid
flowchart LR
    subgraph BackEnd["进程 1：Python 视觉与空间感知后端 (Backend)"]
        CV["OpenCV 视频采集\n(对接 01 硬件层)"]
        MP["MediaPipe / BPU 手势推理\n(承载 03 模型层)"]
        HM["Homography 坐标变换\n(承载 04 空间层)"]
        WS_S["WebSocket Server\n(ws://localhost:8765)"]
        CV --> MP --> HM --> WS_S
    end

    subgraph FrontEnd["进程 2：浏览器全屏渲染前端 (Frontend)"]
        WS_C["WebSocket Client"]
        GAME["中国象棋规则与 7 大兵种特效引擎\n(承载 05 前端层)"]
        AUDIO["WebAudio 实时音效合成器"]
        WS_C --> GAME --> AUDIO
    end

    WS_S == "30Hz 实时 JSON 数据流\n(坐标 + 蓄力进度 + CLICK事件)" ==> WS_C
```

1. **部分 2.1：Python 视觉与服务运行环境**
   * 负责驱动摄像头、运行【03 模型层】和【04 空间层】，并开启本地 WebSocket 广播服务。
2. **部分 2.2：浏览器全屏 WebGL/Canvas 渲染环境**
   * 负责运行【05 前端渲染层】的单文件 `.html`，利用显卡/GPU 硬件加速渲染纯黑全息 3D 棋盘、粒子特效，并通过 `WebAudio API` 合成炮击与斩杀音效。
3. **部分 2.3：前后端实时 IPC 通信协议（WebSocket JSON Bridge）**
   * 定义后端向前端每帧推送的数据结构、状态机事件名称与重连机制。

---

## 二、 软件环境怎么安装、怎么配置、协议怎么定义？

### 1. 一键安装软件环境（Windows 电脑与开发板通用）

打开终端（PowerShell 或 Ubuntu Terminal），仅需安装以下 4 个纯 Python 标准包，无需配置复杂的 C++ 编译环境或庞大的游戏引擎：

```bash
# 创建并激活虚拟环境（可选但推荐）
python -m venv lightbulb_env
# Windows 激活：
.\lightbulb_env\Scripts\activate
# Ubuntu (RDK X5) 激活：
# source lightbulb_env/bin/activate

# 一键安装 4 个核心依赖库
pip install opencv-python numpy mediapipe websockets
```
*(注：如果在国内网络下载慢，加上 `-i https://pypi.tuna.tsinghua.edu.cn/simple` 秒装)*

### 2. 前后端 WebSocket 标准通信协议规范（锁死此格式）

* **服务端地址**：`ws://127.0.0.1:8765`（若采用“RDK X5 跑视觉 + 笔记本跑投影”的双机局域网模式，则改为 `ws://<RDK_X5_IP>:8765`）。
* **推送频率**：与摄像头帧率同步（`25 ~ 30 FPS`，即每 `33ms` 发送一帧 JSON）。
* **数据包 JSON 字段严格定义**：

```json
{
  "timestamp": 1732350000.123,
  "detected": true,
  "u": 0.452,
  "v": 0.681,
  "col": 4,
  "row": 6,
  "snapped": true,
  "dwell_progress": 0.75,
  "gesture": "POINTING",
  "event": "HOVER",
  "face_offset_x": 0.0,
  "face_offset_y": 0.0
}
```

| 字段名 | 类型 | 取值范围 / 含义说明 | 生产方 | 消费方 |
| :--- | :--- | :--- | :--- | :--- |
| `detected` | Boolean | `true` 表示当前桌面上方检测到手；`false` 表示手已移开（前端隐藏手指准星）。 | 03 模型层 | 05 前端层 |
| `u`, `v` | Float | `0.0 ~ 1.0`，食指指尖经过 Homography 转换并平滑滤波后的**桌面棋盘归一化连续坐标**（用于在桌面上丝滑绘制跟随手指的光标圆环）。 | 04 空间层 | 05 前端层 |
| `col`, `row` | Integer | `col` $\in [0..8]$（从左到右 9 条竖线），`row` $\in [0..9]$（从上到下 10 条横线，0~4 为黑方，5~9 为红方）。代表当前指尖**最近吸附的棋盘交叉点**。 | 04 空间层 | 05 前端层 |
| `snapped` | Boolean | `true` 表示指尖距离棋盘交叉点小于吸附半径（已锁定该格）；`false` 表示指尖在格与格之间的空白处移动。 | 04 空间层 | 05 前端层 |
| `dwell_progress` | Float | `0.0 ~ 1.0`，手指在同一个 `(col, row)` 格子上的**悬停蓄力进度**（前端据此在棋子外圈画出 $0^\circ \sim 360^\circ$ 的环形充能进度条！）。 | 03 模型层 | 05 前端层 |
| `event` | String | `"NONE"`（手不在）、`"HOVER"`（移动/蓄力中）、**`"CLICK"`（当帧触发点击！前端立刻执行选中该格棋子、走子或发射炮击斩杀！）** | 03 模型层 | 05 前端层 |
| `face_offset_x/y` | Float | `-1.0 ~ 1.0`（可选），玩家人脸偏离中心的位置，用于驱动前端 C 位裸眼 3D 视差偏移。 | 03 模型层 | 05 前端层 |

---

## 三、 当前阶段的软件层独立 MVP 验证方法（Mock 测试法）

在还没有写摄像头和手势代码之前，怎么验证【02 软件通信层】已经通了？
我们写一个 **30 行的“假手势模拟器（Mock Server）”**，不用摄像头，直接用脚本每隔 2 秒模拟发送一次“手指移动到红炮 `(col: 1, row: 7)` 并点击，再移动到中路 `(col: 4, row: 7)` 并点击”的 JSON 消息！

###交给执行 AI 生成的本层 MVP 验证脚本：`test_02_mock_ws_server.py`

```python
import asyncio, json, time, math
import websockets

async def mock_hand_stream(websocket):
    print("✅ 前端网页已连接 WebSocket！开始模拟手指隔空走棋（当头炮）...")
    t0 = time.time()
    # 模拟动作序列：(目标col, 目标row, 停留秒数)
    script = [(1, 7, 1.5), (4, 7, 1.5), (7, 2, 1.5), (4, 2, 1.5)]
    step_idx = 0
    step_start = time.time()

    while True:
        col, row, duration = script[step_idx % len(script)]
        elapsed = time.time() - step_start
        progress = min(1.0, elapsed / 0.8)
        event = "HOVER"
        if elapsed >= 0.8 and elapsed < 0.85:
            event = "CLICK"  # 蓄力满 0.8 秒触发一次点击
        if elapsed >= duration:
            step_idx += 1
            step_start = time.time()

        msg = {
            "timestamp": time.time(),
            "detected": True,
            "u": col / 8.0,
            "v": row / 9.0,
            "col": col,
            "row": row,
            "snapped": True,
            "dwell_progress": progress,
            "gesture": "POINTING",
            "event": event,
            "face_offset_x": math.sin(time.time()) * 0.3,
            "face_offset_y": 0.0
        }
        await websocket.send(json.dumps(msg))
        await asyncio.sleep(1 / 30.0)

async def main():
    async with websockets.serve(mock_hand_stream, "127.0.0.1", 8765):
        print("🚀 Mock WebSocket 服务已启动：ws://127.0.0.1:8765")
        await asyncio.Future()

if __name__ == "__main__":
    asyncio.run(main())
```

* **本层 MVP 验证达标标准**：运行 `python test_02_mock_ws_server.py`，同时在浏览器打开【05 前端层】网页，能看到网页左上角显示 `🟢 WebSocket 已连接`，且**不碰鼠标，网页里的全息棋盘自己每隔 1.5 秒就会有一个蓄力光圈移到“炮”上转满一圈，自动选中炮并架起当头炮**！

---

## 四、 后期如何与其他层级结合调试？

* **向下合并【03 模型层】与【04 空间层】**：当 `test_02_mock_ws_server.py` 与前端网页联调通过后，只需把上面脚本里的“假坐标生成循环”替换为真实的 `摄像头读取 -> 03模型层提取指尖 -> 04空间层转换坐标`，前端网页一行代码都不用改，瞬间就从“自动演示”变成了“真手操控”！
* **向上支撑【06 系统闭环层】**：提供断线自动重连机制（前端 `WebSocket onclose` 时每隔 1 秒自动尝试重连 `ws://127.0.0.1:8765`），保证比赛现场即使重启了 Python 视觉脚本，前端投影画面也不会黑屏或卡死。
