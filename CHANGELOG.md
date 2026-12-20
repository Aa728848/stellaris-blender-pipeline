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
| **0.3.3** | 粒子轴向复核 | 逆向源码+CWTools 核对并修正力场向量/yaw、盒发射器轴分配与三轴自转映射 |
| **0.3.2** | Blender 制作手册 | 直接告诉执行模型材质、绑定、权重、动画、定位器的导出约束与验收字段 |
| **0.3.1** | AI 在环工作流 | AI 可自主写 Blender 脚本制作模型/绑定/动画，pdxflow 验收，人工接受 |
| **0.3.0** | 普通模型导入 | OBJ/FBX + 原始贴图 → PDX DDS、材质、定位器、已有绑定/动画、原生导出与暂存 mod |
| **0.2.3** | 开发约定 | 新增公开 `AGENTS.md`：资产契约、验证矩阵、发布顺序与文档样式 |
| **0.2.2** | 文档与视觉入口 | 双语首页改版；插件长文迁入独立文档；全部文档统一页头与导航 |
| **0.2.1** | AI Skill 工作流 | 安装、贴图、模型、动画、定位器、蒙皮与绑定按需读取 |
| **0.2.0** | 首个公开硬化版本 | 真实 shader 通道、候选评审门禁、蒙皮夹具、动画通道保真 |

## 0.3.3 — 2026-12-20

> 完成粒子 TODO 的四项轴向复核：依据 Stellaris 4.6 反编译、CWTools 粒子模拟与回归修正预览，不改源资产或写入游戏文件。

### 修正

- **盒发射器**：`box_emitter_x` 改为散开在世界 Z、`y` → Y、`z` → X（与 CWTools `initialPosition` 一致）。反编译 `BoxEmitter` 表明三路是对称零中心变化量，所以单轴正负号不改变分布，真正错的是旧实现的 X/Z 分配。
- **力场**：`PdxForce` 解析 `position`/`direction` 时资产→世界 `(z,y,-x)`，并绕世界 +Y 应用 `force.yaw` 到两者；标量与 numpy 模拟使用转换后的值，不再直接使用资产原始轴或忽略 yaw。
- **自转**：独立纯模块 `pdx_particles/coordinates.py` 统一标量/numpy 预览；`rotation_speed_pitch` 绕 Blender X，`rotation_speed_yaw` 按引擎 +Y→Blender +Z（修掉旧 Blender +Y），`roll`/基础 `rotation_speed` 保持绕面片法线的面内角。
- **导出复查**：确认原生模型导出仍用 `SPACE_MATRIX`/`swap_coord_space` 写二进制 `(Gx,Gy,-Gz)`，粒子 `game_to_blender` 仅供预览且没有遗漏的粒子导出器；审查结论写入 TODO 与使用注意事项。

### 验证摘要

| 验证项 | 结果 |
| --- | --- |
| 主机全套 + 新增粒子测试 | 33 tests passed；解析力场+yaw、标量/向量加速、box 三轴、pitch/yaw 标量+numpy、roll 面内角 |
| CWTools / 逆向依据 | CWTools `assetVectorToWorld`、`rotateYawVector`、`initialPosition`、`writeBillboardAxis`；`stellaris_4.6_source.cpp` 的 `BoxEmitter` 及其随机采样回调、`FetchEmitterData` |
| Blender 原基线（Blender 5.3.1） | `tools/qualify.py`：release 16 passed / 0 failed，animation 56 passed / 0 failed；没有启动游戏做实机观感 A-B |

### 未包含

- 不改写 CWTools 上游或逆向库；不声称任意粒子效果与游戏逐帧一致。
- 预览仍是近似模拟，新增测试只固定已核对的轴向、符号与数值关系。

## 0.3.2 — 2026-12-20

> Skill 内容升级，运行算法不变：把泛化的角色说明改写成面向执行模型的 Blender 制作与验收手册，让每一步有可检查的技术依据。

### Skill 与制作手册

- 重写主 `SKILL.md` 为直接操作语气：删除重复的“AI 可以/不可以”元叙述，保留目标路由、工作循环、领域前置检查和红线。
- 将 `references/ai-authoring.md` 更名为 `references/authoring.md` 并扩写为《Blender 制作与验收手册》，规则逐项对照原生导出器、worker 和已验证合成 OBJ/FBX。
- **模型/材质**：原生导出只取带 `material["shader"]` 的网格；材质纹理沿 Material Output 的 Base Color/Roughness/Normal 链追踪到首个 Image Texture。写明 raw normal/spec 不二次打包、profile 限制、图像 basename、节点链与多材质映射检查。
- **绑定/权重**：导出骨从 `rig.data.bones[0]` 首根递归；只读取第一个 Armature modifier；非零权重组不匹配导出骨直接报错。明确 `PDX_MAXSKININFS=4`，超过四项才裁剪并重归一化，四项以内导出器**不自动归一化**，须由制作脚本保证每顶点有权重且和约为1。
- **动画**：active rig 的 Action 按整数闭帧逐帧采样，关键帧写姿势骨；说明分层 Action slot、整段范围、fps 来源、`t/q/s` 变化阈值与常量通道为空，以及自动再导入只验第一条、多动画要逐条验证。
- **定位器**：原生导出枚举所有 `obj.data is None` 的 Empty；辅助 Empty 会多出挂点。说明 `ignore_source_empties`、真实骨父级、世界坐标/四元数、骨局部偏移、缩放 `tx` 的引擎 TODO 与名称冲突。
- 增加“读懂报告再修”字段表、常见症状定位与交付要求，覆盖 `source probe`、`source-build-report.json`、`reimport`、CWTools 各自能证明与不能证明的内容。

### 验证摘要

| 验证项 | 结果 |
| --- | --- |
| 主机单测与文档打包 | 27 tests passed；新增断言固定权重上限/归一化边界、首根骨与首 modifier、材质节点链、动画采样、Empty/定位器规则及手册链接 |
| 实际资产算法 | 本次仅 Skill/文档/版本；未修改导出器或 pdxflow 算法，未重跑 Blender 基线 |

### 明确未包含

- 规则来自当前源码与合成夹具验证，不把未实测的任意商业 rig、约束/驱动器、多层动画或引擎 `tx` 行为写成保证。
- 没有因补写说明而新增自动建模/绑骨算法；AI 仍按手册自主制作并由确定性工具验收。

## 0.3.1 — 2026-12-20

> 工作流与 Skill 优化，不新增运行能力：让 AI 从命令执行者升级为可自主使用 Blender 代码的制作者，项目负责确定性证据与人工决策边界。

### Skill 与协作协议

- 重写主 `SKILL.md`：定义用户、AI、确定性工具三个角色；按目标路由原生 `pdxflow` 或 AI Blender 制作；八步闭环覆盖诊断、脚本制作、构建、证据验收、有界修复与人工接受。
- 新增 `references/authoring.md`：明确 AI 可以自主编写 `bpy` 完成建模、拓扑/UV、建骨架、绑骨、分配权重、动画/重定向与 locator，而不是因没有内置 CLI 就拒绝；脚本与中间文件保留在新目录。
- 区分 AI 制作与项目保证：脚本退出 0 不等于资产正确；仍须经过导出、再导入/CWTools 或人工变形观察。审美、风险例外、生成候选批准和实机接受归用户。
- 统一 `model-animation.md`、`source-ingestion.md` 和 `AGENTS.md`：pdxflow 不内置通用建模/绑定创作，但 AI 可以尝试，不得写成禁止，也不得写成内置保证。
- 新增公开 [AI 在环工作流](docs/ai-workflow.md)，给出职责表、闭环、原生能力与 AI 创作边界及从方向到可复查产物的例子；中英文首页和文档索引同步。

### 验证摘要

| 验证项 | 结果 |
| --- | --- |
| 主机单测与文档打包 | 27 tests passed；校验新增职责、授权边界、证据要求与全部相对链接 |
| 实际资产算法 | 本次为文档/Skill/版本变更，未修改 pdxflow/Blender 导出算法，未重跑 Blender 基线或重新生成资产 |

### 明确未包含

- 这版没有新增 AI 服务、内置建模/绑定算法或自动审批；LLM 的脚本能力取决于运行环境。项目只提供工作协议、现成确定性工具与验收证据。
- 没有用真实第三方模型运行 AI 自主制作脚本，故不承诺任意资产一次成功或游戏内表现。

## 0.3.0 — 2026-12-20

> 新资产制作能力：把普通 OBJ/FBX 与未处理贴图接入同一条可审计流水线。仍以独立源码/Release 发布，不属于 cwtools-mcp。

### 源模型与配方

- 新增 `pdxflow source probe --input MODEL.obj|MODEL.fbx`：隔离 Blender 5.3.1 只读报告网格、实际材质名、armature/骨、Action 与 EMPTY。
- 新增 `pdxflow source build --recipe recipe.json --out-dir NEW_DIR [--archive] [--save-blend] [--cwtools-root ROOT]`；JSON 配方显式声明输入、prefix、实际源材质到受验证 shader 的映射、raw 贴图、locator、armature、Action 与可选 states/fps，严格拒绝未知字段、错槽位、缺文件/映射/fps。
- raw diffuse 自动转 BC3/DXT5 全 mip；标准切线 RGB normal（可选灰度 emissive）重排为 PDX G/A/B；roughness/metalness/faction mask/specular strength 打包为 PDX R/G/B/A。additive/portrait 仅接受且必须提供 diffuse，不乱套 PBR。
- 普通源网格材质槽替换为 profile-aware 预览图；可新增静态或绑定已有骨的 locator（Blender 世界坐标，名称冲突/缺骨拒绝）；`ignore_source_empties` 可丢弃 FBX 自带 Empty。
- FBX 已有的 armature、vertex groups、weights、Armature modifier 与 Action 经 Blender 原生导出；不自动创建绑定、补权重、生成或修复动画。
- 生成新前缀的 `mod/`、`.gfx/.asset/.mesh/.anim/.dds`、`descriptor.mod`、manifest、处理与哈希报告，可选 zip；独立再导入验证，指定 CWTools root 时同步解析。暂存不等于安装或游戏内实机通过。

### 验证摘要

| 验证项 | 结果 |
| --- | --- |
| 主机 + 真实源集成 | 26 tests passed（真实 OBJ/FBX 两项需要 Blender 5.3.1 与 ImageMagick，本地实际执行不跳过） |
| 合成 OBJ + 7 张 raw PNG | 1 材质生成 diffuse/normal/specular 三张 BC3 DXT5 全 mip；导出再导入 4 顶点/2 三角面/1 材质；2 locator 保留；CWTools 1 shape、2 triangles、2 locators |
| 合成二骨蒙皮 + 旋转 FBX | 导入 8 顶点全部加权、2 骨；导出再导入 24 顶点/12 三角面、全部加权、最多1影响；`muzzle_glow` 绑定 `gun`、`vent` 静态，位置保留；recoil 31 samples、30 fps、`gun:q`；CWTools 2 bones、2 locators、12 triangles、同动画概要 |
| 原 Blender 基线 | `python tools/qualify.py`：release 16 passed / 0 failed、animation 56 passed / 0 failed；CLI FBX 构建加 `--cwtools-root` 实测 `cwtools_ok=true` |

### 明确未包含

- 不会从无骨架 OBJ 自动生成 rig/权重，不保证任意 FBX 约束、分层 Action、多骨架、多动画切换或商业 DCC 兼容。
- 生成的是通用新前缀暂存定义；没有宣称已经完成真实 Stellaris 舰船注册、槽位、AI、灯光观感或实机动画验收。
- 不直接接受已打包 PDX normal/specular DDS 作为 raw 输入；不会二次解包或自动翻法线方向；不做通用建模/拓扑修复。

详见 [OBJ/FBX 源模型导入](docs/source-ingestion.md) 与 [流水线说明](docs/pipeline.md)。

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
