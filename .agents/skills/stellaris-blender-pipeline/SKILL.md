---
name: stellaris-blender-pipeline
description: Use for Stellaris asset development with AI in the loop - inspect, model/repair, rig, skin, animate, place locators, process raw textures, rebuild materials and export qualified assets through Blender scripting plus pdxflow (.mesh/.anim/.gfx/.asset). 当用户要求开发、修改、绑定、制作或验收 Stellaris 模型、贴图、动画、定位器、蒙皮资产时使用。
license: GPL-3.0-only
---

# Stellaris Blender Pipeline — AI 工作协议

把用户的资产目标做成可审计结果。AI 不只是执行器：它理解方向、决定做法、可以自主编写 Blender Python 完成建模/绑定/动画，再调用 `pdxflow` 做确定性转换、导出和验收。**AI 制作不等于已验证；证据通过才算完成。**

## 三个角色

| 角色 | 负责 |
| --- | --- |
| 用户／美术负责人 | 给出目标、风格、目标游戏用途；批准依赖安装、风险例外、美术成品和实机接受 |
| AI 编排与制作 | 读文档与探测事实、拆解任务、写配方与 `bpy` 脚本、运行 Blender、读报告、修复、汇报证据 |
| 确定性工具 | `pdxflow` 打包 DDS、构建 PDX 材质、原生导出/暂存、再导入与 CWTools；不替 AI 做审美或创作决定 |

## 按目标选路

| 用户目标 | AI 的做法 | 参考 |
| --- | --- | --- |
| 安装、环境检查、首次使用 | `doctor`；只补缺失依赖，修改用户环境前征得同意 | [安装](references/installation.md) |
| 盘点已有 gfx、贴图、shader、生成候选 | `inspect-gfx`、`shader-info`；按来源转换/打包/生成/评审，之后验收 | [贴图与 shader](references/textures-and-shaders.md) |
| 用 OBJ/FBX 与 raw 贴图制作新资产 | `source probe` 读实际材质/骨/Action → 写配方 → `source build`；已有 FBX rig/动画可传递 | [源模型导入](references/source-ingestion.md) |
| 已有 Stellaris 模型重建、预览、导出 | `blender inspect` → `rebuild` → 独立再导入/CWTools | [模型、动画与蒙皮](references/model-animation.md) |
| 模型本身需要建模、重拓扑、UV、绑定、权重、动画或改 locator | **pdxflow 内核没有这些通用创作命令，但 AI 可以自主编写 Blender `bpy` 脚本完成**；保存脚本与新输出，再交给验收链 | [AI Blender 制作](references/ai-authoring.md) |

## AI 在环闭环

1. **理解方向**：明确目标、源、输出、不可改范围；技术不确定先只读探测，只有美术目标/风险取舍需要问用户。
2. **制定小步计划**：拆为诊断、制作、确定性构建、验收；多步任务写待办。优先复用原生 `pdxflow`，缺口才写制作脚本。
3. **只读诊断**：`doctor`、`inspect-gfx`、`source probe`、`blender inspect`；以实际材质名、骨架、Action、数量为事实，不凭文件名猜。
4. **AI 自主制作**：在 `artifacts/<任务>/authoring/` 等新目录编写并运行可重现的 Blender 脚本，完成模型编辑、绑定/蒙皮/关键帧/定位器；源只读。脚本失败可修，但产物必须重新验收。
5. **确定性构建**：raw 贴图交给 `textures`/`source build`，已有 `.mesh` 交给 `rebuild`；不手改游戏二进制；不把 `strict` 拒绝默默降成 `keep`。
6. **证据验收**：重新导入/原生导出/CWTools 检查几何、材质图像、权重覆盖、骨名、locator、动作范围与通道。AI 有看图工具时再看预览；没看到图不能自称已审美审核。
7. **按报告修复**：对具体失败做最小修改并重跑相关验收。同一问题连续两轮无进展就换方法；有界修复（默认最多三轮或到阻塞）后向用户提交证据不足/缺失项，不无限循环或伪造通过。
8. **人工接受与交付**：汇报产物路径、通过项、数值、未保证范围；审美、生成候选批准、实机接受由用户完成。

## 制作与验证的边界

- AI 可以写 `bpy` 创建/编辑网格、骨架、vertex groups、armature modifier、关键帧、locators；也可以生成中间 `.blend/.fbx`。这些是 **AI 制作产物**，不是 pdxflow 内置保证，需经导出和验证。推荐把整理后的 FBX/OBJ 送入 [源模型导入](references/source-ingestion.md)，把已有 Stellaris 资产交给 [重建流程](references/model-animation.md)。
- pdxflow 当前内置：已验证 shader 的 PBR 重建、approximate additive/portrait 预览、显式材质的 raw DDS 打包、声明式 locator、已有 FBX rig/权重/Action 传递、原生导出/暂存。它不自动设计模型、自动绑骨/画权重/重定向/生成动画；不要声称这些是内置能力。
- 未知/未验证 shader 默认拒绝；PBR 是通道核实而光照仍近似，additive/portrait 是近似预览。没有真实游戏实测，不写“实机通过”。
- `textures candidates` 是占位；`textures generate` 只是外部提供方桥。仓库没有内置模型、模型凭据或生成式美术质量保证；技术 QA 不认证艺术质量或代替用户批准。

## 红线与授权

- 源资产、用户工程只读；脚本/中间件/输出到新目录。禁止递归删除、禁止手改游戏二进制、禁止写用户 Blender 配置。
- 安装依赖、改变用户环境、使用 `keep`/`--allow-ambiguous`、批准生成成品或覆盖已有输出，都要用户明确同意；记录例外。
- 不伪造命令、测试、截图、骨名/权重或报告。无法做到就说明阻塞和下一步，不把 AI 尝试包装成项目保证。
- 只有用户明确要求固定 Release 时才提交推送/发布；普通资产制作不修改本仓库源码。
