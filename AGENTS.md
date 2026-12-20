# AGENTS.md — stellaris-blender-pipeline 开发约定

本文件约束在本仓库工作的 AI 与维护者。开始修改前读完本文件；涉及具体格式时再读对应文档。命令从本仓库根目录运行，父仓库内路径是 `submodules/stellaris-blender-pipeline/`。

## 1. 项目是什么

- 本仓库是 Axis-qc `io_pdx_mesh_for_blender` 的 GPL-3.0-or-later 分叉，包含可交互的 Blender 插件与独立的 `pdxflow` Python/Blender/ImageMagick 自动化层。后者既处理已有 Stellaris 资产，也能从普通 OBJ/FBX 与未处理贴图按声明式配方制作并暂存新模型。
- `pdxflow` 以独立 GitHub tag / Release 发布，不是 `cwtools-mcp` 的 npm 包、工具注册项或 VSIX 依赖，不把长流程塞进 MCP 或扩展。CWTools 扩展负责交互预览与静态检查。
- 实现原则：先读取事实 → 在显式新目录生成 → 用门禁拒绝不可靠结果 → 重新导入/解析验收 → 如实报告已验证与未验证范围。
- AI Skill 是工作入口与 AI 在环协议，不是另一个执行引擎：AI 可以自主编写 Blender 代码完成创作，原生命令和独立测试才是项目能力证据；不要只改 Skill 文案就声称新增了内置能力。
- AI 在环分工：用户给方向/保留审美与风险接受；AI 负责理解、探测、配方与 `bpy` 制作、读证据与有界修复；pdxflow 负责确定性转换/导出/暂存/验收。制作细节与对外说明见 `docs/ai-workflow.md`，不要把“pdxflow 未内置”误写成“AI 不可以做”。

## 2. 目录与事实来源

| 路径 | 职责 |
| --- | --- |
| `pdx_blender/blender_import_export.py` | 上游导入/导出核心、动画通道元数据、材质识别与定位器处理 |
| `pdxflow/shaders.py` | 经验证的 shader profile、预览保真标签、strict/keep 策略 |
| `pdxflow/dds.py` | DDS 读写、法线/高光打包与解码、占位候选 |
| `pdxflow/generative.py` | 可选外部图像提供方协议、技术 QA、评审与晋升门禁 |
| `pdxflow/source_pipeline.py` | OBJ/FBX 配方校验、raw 贴图处理、源构建编排、定义与暂存、再导入验收 |
| `pdxflow/blender_worker.py` | 隔离 Blender 进程内的材质图、检查、夹具和导出动作 |
| `pdxflow/cli.py` | 所有公开命令、参数与报告入口 |
| `pdxflow/cwtools.py` | 定位父仓库并调用 CWTools 无界面解析器 |
| `tests/test_pdxflow.py` | 主机单测，含通道、Skill 与文档打包检查 |
| `tests/test_source_pipeline.py` | 配方契约与真实 OBJ/FBX 源模型回归（Blender/ImageMagick 缺失时明确跳过） |
| `tools/qualify.py` | 插件原基线 release/animation 回归 |
| `docs/pipeline.md` | `pdxflow` 命令、公式、边界、实测与发布说明的权威详表 |
| `docs/source-ingestion.md` | OBJ/FBX 配方的输入、处理、定位器/绑定/动画传递、输出与未保证范围 |
| `docs/blender-addon.md` / `.en.md` | 插件完整功能、修复、粒子预览与已知限制 |
| `使用注意事项.md` | 操作经验、排错与验收陷阱 |
| `.agents/skills/stellaris-blender-pipeline/` | 直接面向执行模型的 Skill 主入口及安装、贴图/shader、模型/动画/蒙皮、Blender 制作与验收手册 |
| `docs/ai-workflow.md` | AI、用户与确定性工具的职责、闭环、边界与示例 |
| `artifacts/` | 被忽略的本机验收证据；不得提交或自动上传第三方 mod 素材 |

同一事实只保留一个权威位置：行为/通道/实测在 `docs/pipeline.md`，版本历史在 `CHANGELOG.md`，操作习惯在 `使用注意事项.md`，AI 分流在 Skill；其他文档链接过去，不复制第二份会漂移的长表。

## 3. 环境与日常改动流程

- 主机：Python 3.13、`requirements.txt` 的 Pillow/NumPy、ImageMagick（含 DDS coder）。自动化 worker 实测 Blender 5.3.1；插件自身基线是 Blender 5.2.2 LTS，两者不要混写。
- 先看 `git status --short`，保留无关修改；不要覆盖别人的工作树。
- 修改前：
  1. 用 `rg`/读取工具找到实现、测试和 owning 文档；不要凭记忆写参数。
  2. 对行为边界写清可观察输入/输出和失败路径。
  3. 小步修改；新的公开行为同时更新测试、CLI 帮助、Skill 或对应文档。
- 日常检查：

```powershell
python -m py_compile pdxflow/*.py tests/test_pdxflow.py pdx_blender/blender_import_export.py
python -m unittest discover -s tests -v
python -m pdxflow doctor
```

- 改了 `pdx_blender` 导入/导出、材质图或 worker 场景行为后跑 `python tools/qualify.py`（可用 `--blender`、`--game`、`--suites` 覆盖环境）；真实资产再经 CLI 导出并用 `cwtools-check` 验证。只改文档/版本时不必重跑 Blender 基线，报告已跑的检查和跳过原因即可。
- 不为了“看起来通过”调整阈值、跳测试、改源资产或把失败写警告。临时输出放明确新目录，`artifacts/` 已被忽略。
- 不执行递归删除（`rm -rf`、`Remove-Item -Recurse` 等）；只删明确文件，避免跟随 junction/符号链接误删工作区或依赖。

## 4. 不可破坏的资产契约

### 4.1 写入与源数据

- 源 `.mesh/.anim/.gfx/.asset/.dds` 一律只读；生成、预览、DDS、暂存、报告写到新的 `--out-dir` 或 `artifacts/<任务>/`。
- `textures promote` 只打包到新目录，`installed=false`；不自动装 mod，不把生成的 PNG/占位 DDS 说成美术成品。
- 不提交、不默认附加到公开 Release：Xyston 等第三方贴图/模型、重建产物、本地暂存 zip、带凭据日志。Release 指向可复现源码；本机证据路径只作环境示例。

### 4.2 DDS 通道与 shader

- 通道结论以实际游戏 HLSL 与本仓库 `shader-info` 为准，不能从字段名猜。现行约定：
  - Normal：引擎读 `G=2nx-1`、`A=-(2ny-1)`、`B` 自发光；`pack-normal` 写 `G=0.5+0.5nx`、`A=0.5-0.5ny`，R 仅为兼容复制。已是 PDX 布局的图只 `convert`，不要二次打包。
  - Specular：R 阵营着色/掩码；`G` 是原始强度，引擎 `SpecRemapped=G²×0.4`；`B` 原始金属度再 `1-(1-B)²`；`A` 是 raw glossiness。打包写 `G=sqrt(s)`，缺省 `s=0.1` 对应约 `0.04 F0`、8 位 `G≈81`，绝不是“保留 255”。
- Blender Principled 只是近似：Roughness=`1-A`、Metallic=`1-(1-B)²`、Specular IOR Level 近似接 `G²×0.4`。不要把近似节点或截图称为引擎逐像素等价。
- `pdxflow/shaders.py` 的已验证名单是安全边界。PBR 的通道核实不等于运行时 rim light、伤害、隐形、阵营动画等已模拟；plain additive/portrait 标 `approximate_blend`，不是精确 shader。未列 flow、UV 动画、HueShift、dissolve、复杂服装/头发等待验证效果。
- `strict` 是默认：所选设置中出现未验证 shader 就拒绝，不默默套 `PdxMeshShip`。只有用户明确接受保留范围才传 `--unsupported-shader-policy keep`；受支持材质仍重建，报告区分 `applied/kept/untouched`。

### 4.3 外部生成候选

- 仓库不捆绑模型、权重、API key 或网络生成服务；`textures generate` 仅调用用户指定的外部提供方。请求提示必须保留 normal RRxG、specular PDX RGBA 的编码要求。
- 技术 QA 只检查 PNG/RGBA/尺寸/非退化/统计/hash；它不是审美或语义正确认证。只有明确 `approved=true`、reviewer 与 notes 非空、PNG hash 未变的候选才可 `textures promote`。评审是自述记录，不伪造用户批准。

### 4.4 Blender worker 与模型编辑

- 新进程 `--factory-startup --background` 隔离运行；不装插件到用户 Blender 配置，不写用户配置；临时模块加载/日志按 worker 管理。
- 预览材质保留导出器需要的 `shader`、图像节点与自定义属性。gfx 设置名与二进制 shape tag 不一致时，只在该导入 shader 唯一对应一条设置才回退；多个候选绝不猜。
- `blender inspect` 报告用于事实：网格/顶点/面、UV/材质图像、armature/骨名、locale、每网格材质槽与权重覆盖。通用建模、重拓扑、创建/修改 rig、权重绘制、重绑定或改已有 locator 不是 pdxflow 原生命令；但 AI 可以自主编写 Blender `bpy` 脚本完成（`source` 也按配方为新资产创建 locator）。必须把这类产物标为 AI 制作，不能暗示是工具内置保证；脚本/中间产物放新目录并经过导出与人工验收。
- `qualify_multi_material_skin` 是 test-only 夹具入口：真实头像 rig 拆第二材质槽证明原生导出/再导入保留 12 槽和权重。不得把它宣传成任意复杂模型都能自动编辑。

### 4.5 OBJ/FBX 源模型配方

- `source probe` 只读报告实际材质名、armature/骨、Action 与 EMPTY；`source build --recipe` 只写新/空输出目录，支持 `.obj`、`.fbx`。未知字段、危险标识符、缺文件/映射、未知 shader、错误 profile 槽位、缺 fps 或不存在动作/骨都拒绝。
- 配方显式映射：raw diffuse 用 `convert`；标准切线 RGB normal(+可选 emissive) 用 `pack_normal`；粗糙度/金属度/faction mask/specular strength 用 `pack_specular`。PBR 可接受 normal/specular，plain additive/portrait 只接受且必须给 diffuse；不要把最终 PDX normal/spec 再喂给 raw 打包器。
- Worker 用 stock Blender 导入，将源材质槽替换为 profile-aware PDX 材质；定位器坐标是 Blender 世界坐标，可静态或绑定已有骨；FBX 已有 armature、vertex groups、weights、Armature modifier 与 Action 由原生导出，不自动补骨架/权重/动画。`ignore_source_empties` 才丢弃源 EMPTY。
- `source build` 生成 `mod/`、新前缀 `.gfx/.asset`、`manifest.json`、报告并可归档；独立 Blender 再导入校验几何/材质/权重/locator/首条动画，可选 CWTools。当前实测为合成纹理 OBJ（静态/2 locator）和 Blender 生成二骨蒙皮+旋转动作 FBX；不得扩大为任意 DCC rig/动画兼容或游戏侧注册已验收。真实游戏中的 entity/pdxmesh 接线、灯光观感与动作仍需人工接受。

### 4.6 动画通道保真

- 导入保存原通道标志到 rig 自定义属性 `io_pdx_anim_channels`（JSON）；导出仅在源标志存在或采样数值明显变化时写轨。t/q 容差 `1e-6`，s 容差 `1e-5`；四元数比较考虑符号等价。不要无故放宽阈值把真实运动抹掉。
- 验收同时看通道布局与语义数值：实测 Xyston closing 恢复 `joint6:q`、7,335 字节与源同大小，旋转最大误差约 `8.94e-8`；但仍有浮点/四元数序列化差异，不承诺二进制逐字节一致。修改后重跑真实往返与 CWTools。
- 未验证的骨骼数量、重名骨、约束、密集关键帧、手写动画可能不同；没有新证据不要扩大保证。

### 4.7 CWTools 与验收声明

- `cwtools-check` 复用父仓库 `client/webview/pdxMeshParser.ts` 无界面解析；可自动定位子模块相对父路径，独立检出用 `PDXFLOW_CWTOOLS_ROOT`/`--cwtools-root`。它不启动 MCP 服务。
- 区分四类证据：主机单测、Blender 往返/预览、CWTools 解析与合成夹具、真实游戏观感。没有实际启动游戏并提供结果时，永远不写“实机通过”。
- 新增真实资产证据要保留可复查的数值、样本范围、源是否只读和产物目录；文档结论与工作树证据必须一致。

## 5. 改动—验证矩阵

| 改动 | 最低验证 |
| --- | --- |
| 纯文档、徽章、Skill 或版本 | `python -m unittest discover -s tests -v`；链接/XML/版式检查由单测覆盖 |
| DDS/生成候选/CLI 主机逻辑 | 主机全套 + 受影响真实资产或合成集成；报告格式/错误路径 |
| shader/profile/worker 材质 | 主机全套 + 受影响真实原版/样本重建 + `cwtools-check`；声明保真等级 |
| `pdx_blender`、worker 材质或导出 | 主机全套 + `tools/qualify.py` release/animation + 真实动画/网格往返数值 |
| `source_pipeline` 配方/纹理/新资产导出 | 主机全套（含真实 OBJ/FBX 集成测试）+ CWTools 再解析；改动共享导出器也跑原 Blender 基线 |
| 发布 | 见下节；不发布未提交/未推送内容 |

测试新增应断言可见契约（通道数值、strict 拒绝、评审门禁、通道布局、文档相对链接等），避免只测实现细节。验收计数写入 `CHANGELOG.md`；本文件不固定测试数量。

## 6. 版本、提交与独立发布

1. 版本以 `pdxflow/__init__.py` 的 `__version__` 为准；同步在 `CHANGELOG.md` 顶部加新版本，按“新增/修正/验证/未包含”记录事实。README 版本徽章动态读取 Release，不手写重复版本号。
2. 确认 `git diff --check`、测试和文档链接通过；看最终 `git diff --stat` 与工作树状态，不夹带无关本地 artifacts。
3. 先子仓库：提交并推送 `origin main`，创建并推送 annotated tag `vX.Y.Z`，用 `gh release create ... --notes-file CHANGELOG.md --verify-tag` 发布，再用 `gh release view` 核对非 draft/prerelease、URL、target commit。
4. 再父仓库更新 gitlink 到已发布子提交，并更新 `.agents/notes/implemented/architecture/2026-12-20-stellaris-blender-pipeline-submodule.md` 的当前发布事实；父提交推送前必须子提交已公开。
5. 不把项目发布为 npm/cwtools-mcp/VSIX；需要附件时只附可复现源码或脱敏产物，第三方素材/大 zip 留本机。

## 7. 文档视觉与信息架构（所有用户文档适用）

参考审美来自 [Nwflower/dsh-claude-style](https://github.com/Nwflower/dsh-claude-style) 的简洁居中式 README；这里只采用布局、层级与配色思路，不复制其品牌素材或截图。最近一次改版见 `CHANGELOG.md` 0.2.2。

### 7.1 根 README：短、居中、先给结论

- `readme.md` 与 `readme.en.md` 同步；结构是 `<div align="center">` 内放 H1、加粗单句价值、简短副标题、语言/Release/许可/版本徽章，再放原创 `docs/assets/pdxflow-overview.svg` 总览图。
- 徽章使用 shields.io flat 风格；主色沿用金色 `E0A84B`、青绿 `57B8A8`、红色中文链接。Release/version 动态徽章不手写；英文与中文互链。
- 首页只保留：三类参与者（Blender 插件、pdxflow 自动化、AI 在环工作流）职责表、最短安装（自动化 2 行命令 + 插件磁盘安装一句）、一个自然语言提示示例、3 条左右可验证亮点、文档索引表、简短许可致谢。
- 不在首页堆长段落、完整变更清单或粒子字段教程。详细内容移动到 `docs/`、`使用注意事项.md` 或 `CHANGELOG.md`，保留信息而不是为美观删事实。
- 英文首页同样精简；中文专文可在英文首页标明语言并链接，插件指南已有英文镜像时成对维护。

### 7.2 专门文档：同样有页头与导航

- 主要公开文档都以 `<div align="center">` 的 H1、加粗一句摘要、副标题、Home/相关指南/许可徽章开头；随后是一句引用式定位、`## 本页导读`/`At a glance`表，再进入正文。
- 长内容分组，短段落优先；并列事实/参数/验证结果用表格；步骤用编号，陷阱用短列表或引用。标题表达用户问题或主题，不只显示字段名堆叠。
- 细节位置：`docs/pipeline.md`（自动化权威详表）、`docs/ai-workflow.md`（AI 在环职责与制作协议）、`docs/source-ingestion.md`（OBJ/FBX 配方与证据）、`docs/blender-addon.md`/`.en.md`（插件完整说明）、`使用注意事项.md`（按模型动画/粒子/界面/验收分组）、`docs/qualification.md`（原始基线）。
- 保持已有事实与限制：压缩排版不能悄悄删去“未实测”“近似”“没有专用命令”等句子。当前主要公开文档为中文，插件指南双语；新增长篇面向用户文档尽量同步英文或明确语言。

### 7.3 CHANGELOG：先总览，再分组条目

- 顶层用居中 H1、短句、Home/Release/指南徽章；正文先 `## 版本一览` 表（版本/主题/要点），最新版本在上。
- 每个版本用 `## X.Y.Z — 日期` + 一句引用式定位；内部用 `###` 分组，如“首页与说明”“全套文档”“通道与 shader”“验证”。
- 验证摘要优先用表格呈现对象、结果、范围；未包含范围单独列出；旧版本保留历史事实，不把新计数倒填回旧版本。

### 7.4 图形与链接

- 总览图源在 `docs/assets/pdxflow-overview.svg`，仅用原创矢量图形/本机字体，不引入第三方截图。深蓝渐变 `#101827/#172338/#102b30`、金色 `#f6c453`、青绿 `#57d6c4`；五卡流程字数保持短且不碰箭头。
- 改 SVG 后用 XML 解析验证，并实际栅格化检查（本机 `magick -background none docs/assets/pdxflow-overview.svg artifacts/overview-preview.png` 后用看图工具检查）；渲染预览在忽略的 `artifacts/`，提交的是 SVG 源。
- 相对链接以所在文件为基准（`docs/` 内回首页用 `../readme.md`，回 Skill 用 `../.agents/...`）；移动章节时同步修链接。外链徽章/图片正常保留。
- 回归由 `DocumentationLayoutTests` 验证两语言 README、CHANGELOG、使用注意事项、流水线、AI 工作流、源模型导入、验收基线与双语插件指南的居中页头、shields 徽章、全部相对链接与 SVG XML 合法性；`SkillPackagingTests` 验证 Skill 引用与边界。改版式时同步更新测试。

## 8. Skill 维护

- 主入口 `.agents/skills/stellaris-blender-pipeline/SKILL.md` 只做分流、授权、通用工作方式和红线；详细流程放 `references/installation.md`、`textures-and-shaders.md`、`model-animation.md`、`source-ingestion.md`、`authoring.md`，按需加载。
- AI 创作（建模、绑定、权重、动画、重定向等）允许通过 Blender 代码进行；Skill 不得用“没有 CLI”劝退。要求先读 `authoring.md`，保留脚本、新目录中间产物，把结果送入原生导出与验收。AI 自身执行通过不等于资产已验收；审美、风险例外、实机和最终接受归用户。
- Skill 描述同时覆盖英文触发词与中文资产词（模型、贴图、动画、定位器、蒙皮、绑定）。新增命令先有真实 CLI 与测试，再写入 Skill；自动绑定、权重绘制、任意 locator 编辑属于 AI 可尝试的 Blender 制作，不得写成 pdxflow 内置或未经证据保证的结果。
- `references/authoring.md` 是面向执行模型的制作手册，使用直接操作语气，不重复“AI 可以/不可以”的元叙述。权限与项目能力边界放在主入口红线及公开工作流文档。
- 修改导出器的材质节点追踪、首根骨/权重处理、fps/通道规则、Empty/locator 导出或相关 worker 时，同步 `authoring.md` 的事实与 `tests/test_pdxflow.py` 的护栏断言。
- 移动参考文件或改相对路径后跑主机测试；Skill 是操作知识，不承诺自动授予终端、文件或安装权限。

## 9. 交付时怎么说

- 开头先说结果与版本/Release 链接，随后说明改变了什么、用户如何触发/使用。
- 只报告真正运行过的检查与数值；文档-only 版本明确说未改资产算法、未重跑不相关基线。列出仍待人工、游戏内或真实生成模型验收的边界。
- 不粘贴大段代码/日志；引用权威文档与可复查产物。不要用“完美支持全部”“生产级任意模型”等超出证据的措辞。
