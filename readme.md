<div align="center">

# Stellaris Blender Pipeline

**从 OBJ/FBX 和原始贴图出发，或用已有 Blender 资产，把每个模型做成可验证的群星资产。**

贴图打包、材质、定位器、已有绑定与动画、原生导出和暂存验收，一条有据可查的流程。

[![简体中文](https://img.shields.io/badge/lang-%E7%AE%80%E4%BD%93%E4%B8%AD%E6%96%87-red.svg)](readme.md)
[![English](https://img.shields.io/badge/lang-English-blue.svg)](readme.en.md)
[![release](https://img.shields.io/github/v/release/Aa728848/stellaris-blender-pipeline?style=flat&label=release&color=E0A84B)](https://github.com/Aa728848/stellaris-blender-pipeline/releases)
[![license](https://img.shields.io/badge/license-GPL--3.0--or--later-57B8A8.svg)](license.txt)
[![Blender](https://img.shields.io/badge/Blender-5.2.2%20LTS%20%7C%205.3.1-F5792A.svg)](docs/blender-addon.md)
[![Python](https://img.shields.io/badge/Python-3.13-3776AB.svg)](docs/pipeline.md)

<img src="docs/assets/pdxflow-overview.svg" alt="Stellaris Blender Pipeline: inspect, process, gate, export, verify" width="100%" />

</div>

## 一个工作流，三类参与者

| 入口 | 适合做什么 |
| --- | --- |
| **Blender 插件** `io_pdx_mesh for Blender` | 在侧栏浏览游戏与 mod 资产，导入、编辑并导出模型、骨骼动画、定位器和粒子预览。 |
| **自动化层** `pdxflow` | 接收 OBJ/FBX 与原始贴图，按显式配方处理 DDS、材质、定位器、已有 rig/动画并生成暂存 mod；也盘点或重建已有 Stellaris 资产，调用 CWTools 再验收。 |
| **AI 在环工作流** | 用户给方向和接受标准；AI 可自主写 Blender 脚本建模、绑定、绘制权重、制作动画，pdxflow 负责确定性转换、导出与证据，人工保留审美与实机接受。 |

## 安装

### AI 自动化层

从 [Releases](https://github.com/Aa728848/stellaris-blender-pipeline/releases) 下载源码归档，准备 Python 3.13、Pillow、NumPy、Blender 与带 DDS 编码器的 ImageMagick。

```powershell
pip install -r requirements.txt
python -m pdxflow doctor
```

也可以把环境检查和安装交给 AI：先读 [安装参考](.agents/skills/stellaris-blender-pipeline/references/installation.md)，缺什么补什么。

### Blender 插件

在 Blender 的 `编辑 > 偏好设置 > 获取扩展 > 从磁盘安装...` 选择仓库根目录（含 `blender_manifest.toml`），启用后重启。详细安装位置、版本要求与功能见 [Blender 插件详解](docs/blender-addon.md)。

## 让 AI 来使用

> 使用 stellaris-blender-pipeline 技能，先只读盘点这个 gfx 的缺失贴图、shader、动画和蒙皮情况，不要修改源 mod。

AI 会按[技能入口](.agents/skills/stellaris-blender-pipeline/SKILL.md)选择路线；写入只发生在新输出目录。未验证的 shader、缺失引用、未批准候选和未加权顶点不会被悄悄当作通过。

## 为什么可以信

- **从原始模型开始也能验收。** 带原始贴图的 OBJ 生成新暂存 mod；带二骨蒙皮和动画的 FBX 导出后再导入，保留权重、动画通道与定位器，并由 CWTools 解析；原有舰船、加法光和头像重建也通过真实往返。
- **近似会明确标注。** PBR 通道按原版 HLSL 核对；加法光、头像和 Blender 光照仍明确标为近似。未知 shader 默认拒绝。
- **证据可复查。** 主机测试、数值误差、蒙皮夹具和尚未完成的游戏内验收都记录在[流水线文档](docs/pipeline.md)与[变更日志](CHANGELOG.md)。

## 文档

| 文档 | 说明 |
| --- | --- |
| [pdxflow 流水线](docs/pipeline.md) | 命令地图、通道公式、shader profile、生成候选门禁、发布与实测边界 |
| [AI 在环工作流](docs/ai-workflow.md) | AI 自主 Blender 制作、确定性验收、有界修复与人工接受的职责和闭环 |
| [从 OBJ / FBX 制作资产](docs/source-ingestion.md) | 配方字段、原始贴图处理、材质/定位器/绑定的映射、输出与实机边界 |
| [Blender 插件详解](docs/blender-addon.md) | 模型与粒子预览、动画/定位器修复、已知限制、版本与致谢 |
| [使用注意事项](使用注意事项.md) | 导出勾选、骨名、坐标轴、帧率、粒子字段与游戏内排查 |
| [AI Skill](.agents/skills/stellaris-blender-pipeline/SKILL.md) | AI 的任务分流、安装/贴图/模型动画流程与红线 |
| [验收基线](docs/qualification.md) | 插件原有 Blender release/animation 回归范围 |
| [开发约定](AGENTS.md) | 全流程开发、验证、发布和文档样式规范 |
| [更新日志](CHANGELOG.md) | 各版本新增、修正与未包含范围 |

## 许可与致谢

本项目沿用上游 [io_pdx_mesh](https://github.com/ross-g/io_pdx_mesh) 的 GPL-3.0-or-later 许可，见 [license.txt](license.txt)。感谢 El Tyranos 与 CK3 Community Flavor Pack，以及 JetBrains 提供的开源 PyCharm 授权。
