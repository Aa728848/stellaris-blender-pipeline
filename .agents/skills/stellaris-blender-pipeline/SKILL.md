---
name: stellaris-blender-pipeline
description: Use for Stellaris asset production with pdxflow - model import/export/rebuild, DDS textures and shader channels, animation round trips, locators, skin-weight inspection, rigging checks and staged mod qualification (.mesh/.anim/.gfx/.asset). 当用户要求盘点、制作、重建、导出或验收 Stellaris 模型、贴图、动画、定位器、蒙皮或绑定资产时使用。
license: GPL-3.0-only
---

# Stellaris Blender 资产流水线

把用户的自然语言资产请求变成可审计的 `pdxflow` 命令。用户只说目标，AI 负责确认文件、运行只读诊断、选择流程、执行工具和报告证据；不手工改二进制，不把预览、夹具或占位图说成游戏成品。

## 先判断任务属于哪条流程

| 用户目标 | 先做什么 | 能交付什么 | 详细流程 |
| --- | --- | --- | --- |
| 安装、环境报错、第一次使用 | `python -m pdxflow doctor` | 缺失依赖/路径清单与可运行环境 | [安装与启动](references/installation.md) |
| 模型、贴图、shader、缺失图或生成候选 | `inspect-gfx` → `shader-info` | 缺口报告、正确编码 DDS、待审 PNG 或已晋升 DDS | [贴图与 shader](references/textures-and-shaders.md) |
| 用 OBJ/FBX 与原始贴图制作新模型、传入已有 rig/动画 | `source probe` → 配方 → `source build` | PDX DDS、原生 `.mesh/.anim`、定义、暂存 mod 与再导入报告 | [源模型导入](references/source-ingestion.md) |
| 已有 Stellaris 模型导入、材质重建、预览、导出 | `blender inspect` → `blender rebuild` | 独立 `.blend`、预览、`.mesh`、报告 | [模型、动画与蒙皮](references/model-animation.md) |
| 动画往返、时长、关键帧、通道 | `blender inspect --anim` 或 `rebuild --anim` → `cwtools-check --compare-anim` | 数值与通道布局对照报告 | [动画、定位器与蒙皮](references/model-animation.md) |
| 定位器、骨架、蒙皮权重、材质槽 | 先只读 `blender inspect` | 现有绑定/权重/挂点的体检与原生往返证据 | [动画、定位器与蒙皮](references/model-animation.md) |
| 做成独立 mod、打包、最终验收 | `manifest` / `stage-mod` → 再盘点 | 新命名、自包含暂存目录和验收清单 | [模型、动画与蒙皮](references/model-animation.md) |

## 每次任务的工作方式

1. **先收集事实**：确认 mod 根、游戏根、目标 `.gfx`/`.asset`/`.mesh`/`.anim`；没给目标时先做只读盘点，不猜文件。多步任务维护待办：诊断 → 资产处理 → 预览/评审 → 导出 → 验收。
2. **环境已配置就直接工作**：先跑 `python -m pdxflow doctor`；用户只是问概念时不安装东西。缺依赖或路径时读安装参考，需要修改用户环境（pip 安装、系统软件、环境变量）先取得同意。
3. **只读打开，写入另开目录**：源 mod 永不覆盖；输出放新的 `artifacts/<任务>/` 或用户指定目录。执行会生成或覆盖文件的命令前，说明输入、明确输出目录与限制；不递归删除，不自动安装到 Blender 配置。
4. **按范围加载说明**：主文件只做分流；安装问题读安装参考，贴图与 shader 读贴图参考，模型/动画/绑定读资产参考；普通 OBJ/FBX 新建资产读源模型导入参考。通道公式、发布记录与未验证边界以[流水线文档](../../../docs/pipeline.md)为准，不凭记忆发明参数。
5. **失败要解释并停下**：strict 拒绝未验证 shader、缺失贴图、DDS 截断、歧义、哈希变更或评审缺失都是门禁结果，不改旗标硬绕。只有用户明确接受相应风险时才选 `keep` 或 `--allow-ambiguous`，并把例外写入报告。
6. **验收再交付**：报告通过了什么、数值/路径证据是什么、哪些只是 Blender/CWTools 验收、哪些仍需真实游戏或美术决定。不要只回复“完成了”。

## 能力边界（对用户如实说明）

- `blender inspect` 与原生导入/导出支持现有模型、UV、材质图像、骨架、权重、动作和 locator 的检查与往返；`rebuild` 负责 profile-aware 预览材质与导出，不是通用 Blender 建模器。
- **自动创建 rig、重新绑定、权重绘制、任意拓扑或复杂多材质创作，当前没有专用 pdxflow 命令。** 可以体检现有资产、指出缺失权重或槽位并验证用户/Blender 修改后的原生导出，但不能声称 AI 已自动完成这些编辑。
- 普通 OBJ/FBX 新资产可走 `source probe` → 配方 → `source build`：处理 raw 贴图为 PDX DDS、显式映射已有材质、添加声明式 locator、传递已有 FBX 骨架/蒙皮/动作并生成暂存 mod。不会凭空给 OBJ 绑定，也不保证任意 FBX rig/动画或游戏侧定义直接可用。
- PBR 通道按核实的 HLSL，但 Blender 光照仍是近似；`PdxMeshAlphaAdditive`/`PdxMeshPortrait` 是标记为 `approximate_blend` 的预览，其他未列 shader 默认拒绝或只在 keep 下保留原材质。
- `textures candidates` 是占位；`textures generate` 只连接外部提供方并做技术 QA。没有内置模型、模型凭据或生成式美术质量保证；评审记录是用户提供的批准依据。

## 简短触发示例

- “先只读盘点这个 mod 缺哪些贴图，哪些 shader 不能重建。” → 安装参考只在实际报错时读；运行盘点并解释缺失/歧义。
- “把法线和粗糙度图做成 PDX DDS，但不要动我的源文件。” → 先确认编码，不把已经打包的图二次打包。
- “导入这个舰船，重建能重建的材质，保存预览和导出。” → strict 默认；若拒绝，报告涉及哪些设置再询问是否接受 keep，不默默降低门禁。
- “核对这次重导出的动画有没有变时长或丢定位器。” → 数值、通道布局、locator 名与数量分别报告，不等同于字节比较。
- “我有一个 OBJ/FBX 和原始贴图，想做成游戏模型。” → 先探测实际材质、骨架与动作；不自动给无骨架 OBJ 绑定，按显式配方处理贴图、材质、locator、已有 rig/动画并构建暂存 mod。

## 红线

- 不伪造命令输出、测试结果、游戏内观感或美术认可。
- 不把 AI 生成/占位 PNG 当最终贴图，不绕过批准、哈希或 DDS 门禁。
- 不把多材质蒙皮夹具结果扩大为任意商业模型保证；不承诺未实测的动画二进制逐字节一致。
- 临时安装/环境修改需授权；不写用户 Blender 配置，不动源资产，不递归删除。
