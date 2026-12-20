<div align="center">

# AI 在环的资产开发工作流

**用户给方向和接受标准，AI 自主制作与修复，确定性工具守住证据。**

[![Home](https://img.shields.io/badge/home-stellaris--blender--pipeline-E0A84B.svg)](../readme.md)
[![Skill](https://img.shields.io/badge/read-AI%20Skill-57B8A8.svg)](../.agents/skills/stellaris-blender-pipeline/SKILL.md)
[![Source](https://img.shields.io/badge/from-OBJ%20%2F%20FBX-E0A84B.svg)](source-ingestion.md)

</div>

> 项目不是把 AI 限制在固定命令菜单里，而是让 AI 可以自主使用 Blender 代码完成创作，再把结果交给确定性流水线验收。工具内置能力、AI 制作产物和人工接受必须分开陈述。

## 职责

| 谁 | 负责什么 |
| --- | --- |
| 用户／美术负责人 | 目标与方向、接受风险例外、批准成品与最终游戏内表现 |
| AI | 探测事实、拆解任务、写配方和 `bpy` 脚本、运行 Blender、读报告、定位并修复问题 |
| `pdxflow` | DDS 转换/打包、受验证材质、原生导出、格式定义、暂存、再导入/CWTools；不替用户做审美决定 |

## 工作循环

1. **方向（用户）**：说明源资产、目标、用途、风格与不能改的范围。不需要逐行指定 Blender API。
2. **理解与诊断（AI）**：运行 `doctor`、`inspect-gfx`、`source probe` 或 `blender inspect`；事实来自文件，不来自猜测。
3. **制作（AI，自主）**：有原生命令就用；例如配方 locator、贴图打包与导出。缺少建模、重拓扑、绑定、权重、动画、重定向命令时，AI 自主写 Blender Python 或使用可用 Blender 工具完成，保存可复现脚本和中间产物到新目录。
4. **确定性构建（工具）**：`source build` 或 `blender rebuild` 处理材质/通道/原生导出/定义/暂存；严格门禁失败就报告，不默默降级。
5. **验收（工具 + AI 读证据）**：再导入/CWTools 报告几何、权重覆盖、骨名、locator、动画；AI 可看预览时评估明显外观问题。脚本退出 0 不等于资产正确。
6. **修复（AI，有界）**：针对失败做最小修改再验收；同一问题两轮无进展换方法，三轮或接近阻塞时提交现场与缺失项。
7. **接受（用户）**：审美与游戏内变形/灯光/动作只能由真实观感和实际游戏测试接受；AI 汇报已验证与本轮未验证。

## 哪些是原生能力，哪些由 AI 创作

| 工作 | 归属 | 交付证据 |
| --- | --- | --- |
| Raw 贴图 → PDX DDS、候选门禁 | pdxflow 原生 | DDS 格式/mip/哈希、通道报告 |
| 受支持材质重建、原生导出、stage | pdxflow 原生 | 独立再导入、CWTools、暂存清单 |
| 显式材质映射、声明式 locator、传递已有 FBX rig/权重/Action | pdxflow `source build` 原生 | 配方与实际导入名称、权重/locator/动画报告 |
| 新制造型、修改拓扑/UV、建立或修改骨架、分配权重、制作/重定向动画 | **AI 通过 Blender 创作，当前非内置命令** | AI 脚本/中间 FBX + pdxflow 再导入与人工变形验收 |

AI Skill 的渐进入口在 [SKILL.md](../.agents/skills/stellaris-blender-pipeline/SKILL.md)，制作细则在 [AI Blender 制作](../.agents/skills/stellaris-blender-pipeline/references/ai-authoring.md)。原生支持的配方字段与命令见[源模型导入](source-ingestion.md)和 [pdxflow 流水线](pipeline.md)。

## 示例：从方向到可复查产物

> 用户：“这是一个无骨架 OBJ 和原始贴图，做成能在游戏里转动炮管的测试模型。”

- AI 先说明 OBJ 没有 rig，需要自己制作绑定；源文件保持只读。
- AI 检查数据，写脚本导入 Blender，建立炮塔/炮管骨架、设置顶点组和权重、制作炮管转动 Action，导出中间 FBX 到 `artifacts/<任务>/authoring/`。这些是 AI 制作结果，尚未被项目保证。
- AI `source probe` 中间 FBX，按实际材质名、Action 名与骨名写配方；`source build` 自动处理贴图、PDX 材质、locator、导出 `.mesh/.anim`、生成暂存 mod 并再导入。
- 再导入若发现未加权顶点或动画骨名不匹配，AI 回到脚本修复并重跑。最终报告：加权顶点数/最大影响、骨名、action 范围、locator、DDS 与本轮未做的实机验收。
