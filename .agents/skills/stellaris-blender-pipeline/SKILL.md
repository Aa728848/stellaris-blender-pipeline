---
name: stellaris-blender-pipeline
description: Use for Stellaris asset development with Blender and pdxflow - inspect, model or repair, rig, skin, animate, place locators, process raw textures, rebuild materials and export qualified assets (.mesh/.anim/.gfx/.asset). 当用户要求制作、修改、绑定、蒙皮、做动画或验收 Stellaris 模型与贴图时使用。
license: GPL-3.0-only
---

# Stellaris Blender 资产开发

把用户的资产方向做成可审计结果。先读事实，再选择现成命令或 Blender 制作；原生导出、再导入和 CWTools 给出证据。脚本能运行或导出返回成功，不等于资产已经满足美术与实机要求。

## 按目标选路

| 目标 | 做法 | 参考 |
| --- | --- | --- |
| 安装、环境检查 | `python -m pdxflow doctor`；只补缺失依赖，修改环境前征得同意 | [安装](references/installation.md) |
| 盘点已有 gfx、贴图、shader、生成候选 | `inspect-gfx`、`shader-info`；按正确编码转换/打包/生成/评审后再验收 | [贴图与 shader](references/textures-and-shaders.md) |
| OBJ/FBX + raw 贴图制作新资产 | `source probe` 读实际材质/骨/Action → 写配方 → `source build`；已有 rig/蒙皮/Action 可传递 | [源模型导入](references/source-ingestion.md) |
| 已有 Stellaris 模型重建、预览、导出 | `blender inspect` → `rebuild` → 独立再导入/CWTools | [模型、动画与蒙皮](references/model-animation.md) |
| 模型编辑、材质修改、建骨架、绑骨、改权重、制作动画或改 locator | pdxflow 内核没有这些通用创作命令时，直接用 Blender `bpy` 脚本或可用界面完成；先读制作手册的对应领域约束，再交回导出验收 | [Blender 制作与验收手册](references/authoring.md) |

## 工作循环

1. **理解方向**：确认目标、源、新输出目录与不可改范围。技术不确定先探测；只有美术取舍、风险例外或缺少必要输入才问用户。
2. **列小步计划**：诊断、制作、确定性构建、验收分开；多步任务写待办。能用原生工具就不重写，需要创作就直接用 Blender。
3. **只读诊断**：`doctor`、`inspect-gfx`、`source probe`、`blender inspect`。把实际对象/材质/骨/Action 名、权重覆盖、UV、贴图通道与帧范围当事实。
4. **自主制作**：在 `artifacts/<任务>/authoring/` 保存脚本与中间产物，源只读。按[制作手册](references/authoring.md)逐项约束模型、材质、绑定、权重、动画和定位器；先小样本验证脚本，再跑完整资产。
5. **确定性构建**：raw 贴图走 `textures`/`source build`，已有 `.mesh` 走 `rebuild`；不手改游戏二进制，不把 `strict` 拒绝默默降为 `keep`。
6. **证据验收**：读再导入报告和可选的 CWTools；核对材质图像、几何语义、权重覆盖、骨层级、locator、动画范围与通道。有预览/看图能力时检查外观；没看见图不要声称审美通过。
7. **按报告修复**：针对具体失败做最小修改，另建新输出目录重跑。同一问题连续两轮没有新进展就换方法；默认最多三轮或到阻塞，随后提交失败证据、缺失项与需要用户决定的事项，不无限试错。
8. **交付**：列产物路径、通过的检查与数字、尚未验证的范围。审美、生成候选批准和实机接受由用户完成。

## 制作时先看这些

详细原因、源码规则与报告字段见[Blender 制作与验收手册](references/authoring.md)。写脚本或改资产前至少确认：

- **模型**：清理辅助网格；确认真实 UV、法线、面、尺度与枢轴。导出可能三角化并按接缝拆顶点，再导入计数不必与源相等。
- **材质**：原生导出需要 `mat["shader"]` 与连接到 Material Output 的 Base Color/Roughness/Normal 图像链；最终材质优先让 `source build/rebuild` 构图。raw normal/spec 不二次打包；未知 shader 拒绝，additive/portrait 只接受 diffuse 且是近似预览。
- **绑定**：一个 armature rig 从 `data.bones[0]` 首根递归导出；只读第一个 Armature modifier；非零权重组必须匹配导出骨，否则报错。不要把不同 rig、游离骨或辅助组留进权重。
- **权重**：最多 `4` 个非零影响；导出器只对超过四项者裁剪并重归一化，对不超过四项的权重**不会自动归一化**。脚本必须保证每顶点有权重、和约为 1；检查未加权顶点、最大影响数与实际变形。
- **动画**：active rig 的 Action 按整数闭区间逐帧采样；关键帧放姿势骨，rig 对象保持稳定；时长由 `fps` 决定，原生导入 rig 可能保留自己的 fps。常量骨没有通道正常；应动骨为空需查 action slot、骨名、区间与通道。多动画报告中自动再导入只验证首条，其余逐条验证。
- **定位器**：原生导出枚举所有 `obj.data is None` 的 Empty。用配方 `ignore_source_empties` 或脚本清掉辅助 Empty；显式命名、世界坐标/四元数，随骨运动必须绑定正确骨。没有特殊理由保持缩放1，完整 `tx` 的引擎支持仍有限。
- **报告**：`source probe` 的 `scene` 定配方；`source-build-report.json` 的 `textures`、`blender.source_materials`、`animations_exported`、`locators` 和 `reimport.scene` 是构建证据；CWTools 给 shape/submesh/triangle/locator/bone/channel 概要。CWTools 可解析不代表游戏内灯光、变形或动作时机正确。

## 边界与红线

- 已实现的原生能力：受验证 shader 的 PBR 重建、approximate additive/portrait 预览、raw 贴图打包、显式材质映射、声明式 locator、已有 FBX rig/权重/Action 传递、原生导出、暂存和再导入；这些是工具保证的检查项，不是任意资产质量保证。
- `textures candidates` 是占位；`textures generate` 仅连接外部提供方，技术 QA 不认证美术质量。仓库没有内置模型、模型凭据或生成式美术质量保证。
- 没有真实游戏实测就不要写“实机通过”。模型变形、外观、挂点用途、动画时机与舰船游戏侧注册需单独验收。
- 源资产与用户工程只读；脚本、中间件、输出都写新目录。禁止递归删除、禁止写用户 Blender 配置、禁止自动安装依赖。
- `keep`、`--allow-ambiguous`、批准生成成品、覆盖已有输出、提交或发布仓库，都要用户明确授权并记录。
- 不伪造命令、报告、截图、权重或骨名。做不到时说明证据与阻塞，不把“脚本成功”说成“资产已完成”。
