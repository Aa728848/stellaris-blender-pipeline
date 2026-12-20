# Changelog

## 0.2.1 — 2026-12-20

AI 使用体验版本，不改资产处理算法。

- 将 `stellaris-blender-pipeline` Skill 扩为按需读取的操作手册：主文件负责任务分流、授权与红线，独立参考覆盖安装/环境、贴图与 shader、模型/动画/定位器/蒙皮绑定，用户可直接用自然语言把整套 CLI 流程交给 AI。
- 明确能力边界：现有模型、材质、动画、定位器、骨架/权重可体检与原生往返验证；没有自动建骨架、权重绘制、重绑定或 locator 编辑命令，不能把体检说成自动制作。
- 新增 Skill 打包单测，验证入口元数据、任务覆盖、参考相对链接与关键限制陈述。

## 0.2.0 — 2026-12-20

首个公开发布的硬化版本。pdxflow 继续作为 GPL-3.0 的独立 Python/Blender/ImageMagick 流水线发布，不是 cwtools-mcp 的 Node 工具，也不打包进 CWTools VSIX。

### 新增与修正

- 以 Stellaris 4.6.2 原文 HLSL 核实 shader 通道。纠正高光 `G` 语义：`G²×0.4` 为 engine specular F0；`pack-specular` 增加 `--specular-strength`，默认物理介质高光约 0.04 F0（G≈81）；`shader-info` 可查看 profile 与预览边界。
- 显式 profile：PBR（Ship/Skinned/DiffuseEmissive、Standard/Skinned）使用核实通道；plain AlphaAdditive 与 Portrait 提供明确标记为近似的混合/透明预览。`rebuild` 默认 strict 拒绝未知 shader；显式 keep 保留未知原材质，受支持材质仍重建。
- 可选 `textures generate` 外部图像提供方协议与 `textures promote` 哈希/明确批准门禁；技术 QA 不冒充审美或实机验收，默认不捆绑任何生成模型/凭据。
- importer 保存源动画通道标志，exporter 只在原通道或真实数值变化时写轨；打开后重导出消除合成的恒定 scale 轨，同时保留真实关键帧/数值。
- Blender 检查报告加入每网格材质槽、骨骼修改器、有权重/无权重顶点及最大影响数；提供 test-only 多材质蒙皮夹具导出验证。
- 补齐发布、安装、CWTools/MCP 边界、外部候选协议与实测证据文档。

### 验证摘要

- 主机 19 tests passed；Blender 基线 release 16/0、animation 56/0。
- 真实 Xyston closing：438 samples、15.017143 fps，导出恢复 `joint6:q`、7,335 字节与源同大小；数值误差旋转 `8.94e-8`、平移 `5.00e-16`、缩放 `5.96e-8`。是通道布局/数值等价，不声明字节逐字节一致。
- 真实原版加法光网格重建 1 profile 并通过 CWTools；真实原版头像 strict 拒绝 3 条未验证设置，keep 重建 8 并保留 3，通过 CWTools。
- 真实头像 30 骨 rig 的多材质蒙皮夹具：11 网格、1,602 顶点、560 面、12 材质槽；全网格有权重、最大 4 影响；CWTools 读到 12 skinned submeshes。

### 明确未包含

- 未启动 Stellaris 做游戏内观感验证；未验证全部引擎 shader、生成式艺术质量或任意复杂蒙皮编辑模型。
- 外部提供方测试只使用合成梯度 PNG 替身，不代表真实 AI 模型、质量或凭据配置已完成。
- 不随 release 分发第三方 mod 素材或大型本地验收 zip。

详见 [流水线说明与边界](docs/pipeline.md)。
