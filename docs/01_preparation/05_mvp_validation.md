---
AIGC:
    Label: "1"
    ContentProducer: 001191440300708461136T1XGW3
    ProduceID: 50ba561e1d202ea2c153a4da706120de_ce190c85ea4911f1a20652540072b1e8
    ReservedCode1: V+6+vcXKTG3oLUXLf3daE2Bf0A1C2DExE2Hxnt+0lEAkpzvAPl+S83WzAnVIHw0bhg91ERX1CwOGow6TrCx4S/1ZlO1kmRogQ9VjeEdmvu+mKar/8qR7i15No/Sl5ldKqy//i5J++y7RvWl6nHDTY66CNhvwVquEjcIB8uX+70fe4j9BE6RMxe40mQA=
    ContentPropagator: 001191440300708461136T1XGW3
    PropagateID: 50ba561e1d202ea2c153a4da706120de_ce190c85ea4911f1a20652540072b1e8
    ReservedCode2: V+6+vcXKTG3oLUXLf3daE2Bf0A1C2DExE2Hxnt+0lEAkpzvAPl+S83WzAnVIHw0bhg91ERX1CwOGow6TrCx4S/1ZlO1kmRogQ9VjeEdmvu+mKar/8qR7i15No/Sl5ldKqy//i5J++y7RvWl6nHDTY66CNhvwVquEjcIB8uX+70fe4j9BE6RMxe40mQA=
---

# 1.5 MVP 验证

## 原则：验证通过才建仓库

先证明技术链路在电脑端能跑通，再开始搭仓库。反过来说，如果这条链路在电脑上都跑不通，现场换平台只会更糟。

## 验证了什么

| 验证项 | 内容 | 结果 |
| --- | --- | --- |
| 摄像头取流与参数标定 | 采集相机内参、画面质量与帧率在可接受范围 | 通过 |
| 空间标定 | 建立桌面平面与摄像头坐标系的对齐关系，使虚拟棋盘的落点与实际桌面重合 | 通过 |
| 手势识别 | 手掌检测、指尖定位在桌面范围内可用 | 通过 |
| 捏合抓取 | 双指捏合判定为"抓起棋子"，松开判定为"放下" | 通过 |
| 前端渲染联动 | 手势事件驱动 3D 棋子在投影画面上实时移动 | 通过 |

## 验证产物

| 文件 | 说明 |
| --- | --- |
| `assets/videos/pre-event-pc-mvp-calibration-pinch-chess.mp4` | 赛前电脑端联调实录：标定 + 捏合抓取 + 渲染联动 |
| `docs/tech/lightbulb_chess_verification_spec.md` | 交互验证规格：判定条件与可接受误差 |
| `docs/tech/04_spatial_calibration_layer.md` | 标定层的方案与接口 |
| `docs/tech/05_frontend_rendering_layer.md` | 渲染层的方案与接口 |
| `src/` `tools/` `scripts/` | 标定、手势桥接、渲染原型的可运行代码 |

## 验证结论

链路在电脑端成立，可以进入现场阶段。**注意边界**：这验证的是软件链路的可行性，不等于在 RDK 上可行；平台迁移与性能适配属于现场工作。

## 证据状态

- 已发生：以上验证项在赛前均实际跑过，录像为本节主要证据。
- 待确认：验证时的帧率、延迟等量化指标未做系统测量，本仓库不引用未经测量的数字。
*（内容由AI生成，仅供参考）*
