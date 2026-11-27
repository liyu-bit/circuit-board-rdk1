---
AIGC:
    Label: "1"
    ContentProducer: 001191440300708461136T1XGW3
    ProduceID: 50ba561e1d202ea2c153a4da706120de_cc48513cea4911f1a20652540072b1e8
    ReservedCode1: mtnLAS59a1qZGadG3QEs21lYFRmcUe8Klsmhye0/nSFqlhZ7WOYq/1FGEzeQs7fJ7Fmd1glujerp6iAucsD21IK+A74+mUUkZyZRdNpeZt/gq+BJDz4uvowxU87xFPbQZwAhDB8RMs2w6rkW4AAdbkPSBQTwrKHmy9XXMAa1qpaEtX4PDGyoMFyO8Pk=
    ContentPropagator: 001191440300708461136T1XGW3
    PropagateID: 50ba561e1d202ea2c153a4da706120de_cc48513cea4911f1a20652540072b1e8
    ReservedCode2: mtnLAS59a1qZGadG3QEs21lYFRmcUe8Klsmhye0/nSFqlhZ7WOYq/1FGEzeQs7fJ7Fmd1glujerp6iAucsD21IK+A74+mUUkZyZRdNpeZt/gq+BJDz4uvowxU87xFPbQZwAhDB8RMs2w6rkW4AAdbkPSBQTwrKHmy9XXMAa1qpaEtX4PDGyoMFyO8Pk=
---

# 阶段地图：仓库怎么读

本仓库按**参赛时间轴**组织，而不是按代码模块组织。原因很简单：这是一个 3 天现场黑客松的参赛留档，评审看的是"你怎么想到、怎么收敛、现场做了什么"，代码只是其中一环。

## 目录约定

```
README.md                 入口：项目是什么、现在到哪一步
docs/
  00_stage_map.md         本文件：仓库结构与命名规则
  01_preparation/         赛前：选题、取舍、方向决策、MVP 验证
  02_onsite/              现场：每天的构建日志与关键节点
  03_post/                赛后：复盘与后续计划（现场结束后填写）
  tech/                   技术方案：分层架构、接口设计、标定与渲染
research/                 赛前研究原始材料（研究报告、往届项目库）
assets/
  images/                 图片素材
  videos/                 压缩后的演示视频
local_media/              本地大体积素材，不入库
src/ tools/ scripts/      可运行代码与脚本
```

## 命名规则

- 目录：`{两位阶段号}_{英文语义}`，阶段号只增不改。
- 文档：`{段内编号}_{英文语义}.md`，同一阶段内编号连续。
- 原始材料：`{主题}_{类型}_v{版本}.{扩展名}`，全小写、全英文，版本从 `v1` 起。
- 素材文件：前缀只有三种，永不混用 —— `pre-event-`（赛前）、`onsite-`（现场）、`concept-`（概念预演）。

## 提交信息

统一为 `{阶段}: {动词} {对象}`，例如 `preparation: add topic research report`、`onsite: log day1 hardware bring-up`。

现场作品冻结时打 tag `onsite-freeze-v1`，冻结后不再改动现场产物。

## 阅读顺序建议

只想快速了解项目 → 读 README。
想知道为什么选这个题 → `docs/01_preparation/04_direction_decision.md`。
想知道技术怎么实现 → `docs/tech/00_master_overview.md` 起。
想知道现场做了什么 → `docs/02_onsite/10_build_log.md`。

## 证据状态

本仓库的文档分两类：**已发生的**（赛前研究、赛前 MVP 验证，有材料可查）和**计划中的**（现场与赛后文档，现场结束前为占位）。计划性内容一律不写完成时态。
*（内容由AI生成，仅供参考）*
