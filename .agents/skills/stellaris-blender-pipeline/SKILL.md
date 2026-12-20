---
name: stellaris-blender-pipeline
description: Use for Stellaris .mesh/.anim/.gfx/.asset assets, PDX DDS textures, Blender material rebuilds, locator/animation export, or staged mod qualification with pdxflow.
---

# Stellaris Blender 资产流水线

将用户的自然语言资产请求落为 `pdxflow` 命令；不手工改游戏二进制，不把预览或测试描述成游戏内验收。

## 开始前

1. 明确输入 mod、目标 `gfx`/`.mesh`/`.anim` 与期望输出；缺少美术选择才询问，技术事实自行检查。
2. 用 `todo_write` 列出盘点→贴图→材质/绑定/动画/locator→导出→预览→暂存→验收。读取 [流水线与边界](../../../docs/pipeline.md)。
3. 保留源 mod 只读；所有输出放新目录（本地约定 `artifacts/`，已被忽略）。若目标与输入重叠，停止并改用独立暂存。

## 执行顺序

1. `python -m pdxflow doctor`；基线回归用 `python tools/qualify.py`，主机单测用 `python -m unittest discover -s tests -v`。
2. `inspect-gfx`、`inspect-asset` 得事实。缺失、歧义、未引用分别报告；不得把歧义当通过。
3. 手绘贴图：PNG/TGA → `textures convert`。标准法线/粗糙度/金属度 → `pack-normal`/`pack-specular` → DDS。缺图时 `textures candidates` 只会生成明确标记的占位图；若用户要成品美术，先给出候选 PNG 并视觉复核，再打包，不得擅自覆盖。
4. `blender inspect` 检查材质图像、rig、动作与 locator。`blender rebuild` 对指定 `--pdxmesh` 重建并导出到新目录；`--allow-ambiguous` 必须记录警告；缺失引用默认拒绝。用 `--save-blend` 保存可审阅场景。
5. `render-preview` 生成 Blender 近似预览；视觉查看成图。这只是 Blender 预览。
6. `cwtools-check` 用真正 CWTools 解析器读取导出网格/动画；非静态动画加 `--compare-anim` 核对采样、时长、骨名和四元数符号等价后的数值误差。
7. 需要交付独立资产时：`manifest` → 审核/调整前缀与动画/状态 → `build-package` 或 `stage-mod`。暂存新命名不得与源冲突；保存来源哈希、复制依赖和归档。对暂存目录再跑 `inspect-gfx`、`inspect-asset` 与 `blender inspect`。
8. 最终验收列出：通过项、数值证据、产物绝对路径、仍待人工（真实游戏/艺术选择）。只有完成目标才向用户作最终交付。

## 红线

- 不安装到用户 Blender 配置，不覆盖源 `.mesh/.gfx/.asset/.dds`，不递归删除；临时目录由系统保留或按具体文件清理。
- 不将 AI/程序生成的占位图称为最终贴图；不跳过缺失/歧义/DDS 截断门禁。
- 不把 Blender EEVEE 近似或 CWTools headless 解析说成 Stellaris 实机验证；不捏造未运行的测试。