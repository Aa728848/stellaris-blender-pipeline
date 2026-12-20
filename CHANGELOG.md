<div align="center">

# 更新日志

**每次发布，都把新增能力、验证证据与未包含范围写清楚。**

[![Home](https://img.shields.io/badge/home-stellaris--blender--pipeline-E0A84B.svg)](readme.md)
[![Release](https://img.shields.io/github/v/release/Aa728848/stellaris-blender-pipeline?style=flat&label=latest%20release&color=57B8A8)](https://github.com/Aa728848/stellaris-blender-pipeline/releases)
[![Pipeline](https://img.shields.io/badge/read-pdxflow%20guide-57B8A8.svg)](docs/pipeline.md)

</div>

> 本页只记录版本变化。完整契约、实测数值与边界见 [pdxflow 流水线](docs/pipeline.md)；详细使用说明见 [文档目录](readme.md#文档)。

## 版本一览

| 版本 | 主题 | 要点 |
| --- | --- | --- |
| **0.2.3** | 开发约定 | 新增公开 `AGENTS.md`：资产契约、验证矩阵、发布顺序与文档样式 |
| **0.2.2** | 文档与视觉入口 | 双语首页改版；插件长文迁入独立文档；全部文档统一页头与导航 |
| **0.2.1** | AI Skill 工作流 | 安装、贴图、模型、动画、定位器、蒙皮与绑定按需读取 |
| **0.2.0** | 首个公开硬化版本 | 真实 shader 通道、候选评审门禁、蒙皮夹具、动画通道保真 |

## 0.2.3 — 2026-12-20

> 开发者文档版本，不改变资产处理算法或命令行为。

### 开发约定

- 新增并公开跟踪根目录 [AGENTS.md](AGENTS.md)，覆盖项目独立发布边界、目录与事实来源、日常改动与验证矩阵、独立发布与父仓库顺序。
- 固化资产契约：PDX 通道公式、shader strict/keep 与近似标签、外部候选评审、Blender worker、动画通道保真、多材质蒙皮夹具与验收声明边界。
- 记录 AI Skill 的渐进结构，以及 0.2.2 确定的文档样式：居中双语首页与徽章、原创 SVG、专门文档页头与导读、分组更新日志、链接和渲染检查。
- 中英文首页的文档表增加开发约定入口；移除 `.gitignore` 对根 `AGENTS.md` 的忽略。

### 验证

- 新增开发指南回归，检查关键契约、样式规则、相对链接及不再被忽略；主机测试 **23 passed**。

## 0.2.2 — 2026-12-20

> 文档体验版本，不改变资产处理算法或命令行为。

### 首页与插件说明

- 中英文首页改为居中标题、主题徽章、流程总览图和简短入口；安装只保留最短路径，能力与验证结论压缩成可扫读的表格/短句。
- 将原首页中逐条排列的 Blender 插件改动、资源浏览器、粒子预览细节和已知限制迁入独立文档，保留中文版与英文版。
- 新增原创流程总览图，展示“盘点 → 处理 → 门禁 → 导出 → 验收”，不引入第三方截图素材。

### 全套文档

- [pdxflow 流水线](docs/pipeline.md) 与[验收基线](docs/qualification.md)统一为居中页头、短摘要和本页导读。
- [使用注意事项](使用注意事项.md)按“模型/骨架/动画”“粒子模拟”“界面控制”“验收清理”分组，原始技术细节保留。
- 更新日志改为版本总览加分组条目；验证结果用表格呈现，未包含范围单独列出。

### 验证

- 文档打包检查覆盖两语言首页、全部主要文档和总览图：相对链接存在，SVG 是有效 XML。
- 主机测试 **22 passed**；本版本只改文档、版本号和检查，没有改 Blender/Python 资产逻辑。

## 0.2.1 — 2026-12-20

> AI 使用体验版本，不改资产处理算法。

- 将 `stellaris-blender-pipeline` Skill 扩为按需读取的操作手册：主文件负责任务分流、授权与红线，独立参考覆盖安装/环境、贴图与 shader、模型/动画/定位器/蒙皮绑定。用户可以直接用自然语言把整套 CLI 流程交给 AI。
- 明确能力边界：现有模型、材质、动画、定位器、骨架/权重可体检与原生往返验证；没有自动建骨架、权重绘制、重绑定或 locator 编辑命令，不能把体检说成自动制作。
- 新增 Skill 打包单测，验证入口元数据、任务覆盖、参考相对链接与关键限制陈述；当时主机测试 21 passed。

## 0.2.0 — 2026-12-20

> 首个公开发布的硬化版本。pdxflow 是 GPL-3.0 的独立 Python/Blender/ImageMagick 流水线，不是 `cwtools-mcp` 的 Node 工具，也不打包进 CWTools VSIX。

### 通道与 shader

- 以 Stellaris 4.6.2 原版 HLSL 核实通道。纠正高光 `G`：`G²×0.4` 为 engine specular F0；`pack-specular` 增加 `--specular-strength`，默认物理介质高光约 `0.04 F0`（`G≈81`）；`shader-info` 输出 profile 与预览边界。
- 显式 profile：PBR（Ship/Skinned/DiffuseEmissive、Standard/Skinned）使用核实通道；plain AlphaAdditive 与 Portrait 提供明确标记为近似的混合/透明预览。`rebuild` 默认 strict 拒绝未知 shader；显式 keep 保留未知原材质，受支持材质仍重建。

### 候选、蒙皮与动画

- 可选 `textures generate` 连接外部图像提供方，`textures promote` 只晋升哈希未变且明确批准、带有评审人和记录的候选；不捆绑任何模型或凭据，技术 QA 不冒充审美或实机验收。
- importer 保存源动画通道标志，exporter 只在原通道或真实数值变化时写轨。打开后重导出消除合成的恒定 scale 轨，同时保留真实关键帧和数值。
- Blender 检查报告加入每网格材质槽、骨骼修改器、有权重/无权重顶点及最大影响数；提供 test-only 多材质蒙皮夹具导出验证。
- 补齐发布、安装、CWTools/MCP 边界、外部候选协议与实测证据文档。

### 验证摘要

| 验证项 | 结果 |
| --- | --- |
| 主机与 Blender 基线 | 主机 19 passed；Blender release 16/0、animation 56/0 |
| 真实 Xyston closing | 438 samples、15.017143 fps；恢复 `joint6:q`，7,335 字节与源同大小；最大旋转误差 `8.94e-8`、平移 `5.00e-16`、缩放 `5.96e-8` |
| 真实原版加法光与头像 | 加法光重建 1 个 profile 并通过 CWTools；头像 strict 拒绝 3 条未验证设置，keep 重建 8 并保留 3，通过 CWTools |
| 真实头像 rig 的多材质蒙皮夹具 | 11 网格、1,602 顶点、560 面、12 材质槽；全网格有权重、最大 4 影响；CWTools 读到 12 skinned submeshes |

### 明确未包含

- 未启动 Stellaris 做游戏内观感验证；未验证全部引擎 shader、生成式艺术质量或任意复杂蒙皮编辑模型。
- 外部提供方测试只使用合成梯度 PNG 替身，不代表真实 AI 模型、质量或凭据配置已完成。
- 不随 release 分发第三方 mod 素材或大型本地验收 zip。

详见 [流水线说明与边界](docs/pipeline.md)。
