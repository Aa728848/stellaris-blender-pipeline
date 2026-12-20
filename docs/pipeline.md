<div align="center">

# pdxflow 流水线

**把 Stellaris 资产管理变成可检查、可复查、可验收的流程。**

独立 GPL 自动化层 · Python · Blender · ImageMagick · CWTools verification

[![Home](https://img.shields.io/badge/home-stellaris--blender--pipeline-E0A84B.svg)](../readme.md)
[![Release](https://img.shields.io/github/v/release/Aa728848/stellaris-blender-pipeline?style=flat&label=release&color=57B8A8)](https://github.com/Aa728848/stellaris-blender-pipeline/releases)
[![AI Skill](https://img.shields.io/badge/AI-ready%20Skill-E0A84B.svg)](../.agents/skills/stellaris-blender-pipeline/SKILL.md)

</div>

`pdxflow` 是构建在 Axis-qc `io_pdx_mesh_for_blender` 基线内的 GPL-3.0 自动化层，版本独立于 `cwtools-vscode` 与 `cwtools-mcp`。它把盘点、贴图处理、风险门禁、Blender 操作、暂存和验收拆成可单独运行、可留证据的命令。

程序负责文件校验、写入边界和验收；美术方向、最终审美与游戏内接受仍由作者判断。AI 可按[操作 Skill](../.agents/skills/stellaris-blender-pipeline/SKILL.md)渐进读取对应流程。

## 本页导读

| 你想了解 | 对应章节 |
| --- | --- |
| AI 可以自主做什么、工具保证什么、谁做最终接受 | 先看 [AI 在环工作流](ai-workflow.md)；下面是 pdxflow 的确定性命令与验证边界 |
| 如何把普通 OBJ/FBX 与原始贴图做成暂存 mod | 先看独立的[源模型导入](source-ingestion.md)，再按本页通道与验收边界核对 |
| 如何发布、安装，和 CWTools/MCP 是什么关系 | 发布、安装与 CWTools 的关系 |
| 有哪些命令、能自动做什么 | 命令地图 |
| 法线、高光、金属度和自发光怎么编码 | 已核实的通道约定 |
| 哪些 shader 能重建，失败为什么会停 | Shader profile 与安全门禁 |
| 生成候选怎样评审和晋升 | 可插拔生成候选与评审门禁 |
| 哪些结论经过真实资产验证 | 真实回归证据 |
| 哪些还没有保证 | 仍需人工/后续验收 |


## 发布、安装与 CWTools 的关系

- 项目以子模块 `cwtools-vscode/submodules/stellaris-blender-pipeline` 开发，以本仓库自己的 GitHub tag / Release 发布。它不是 `cwtools-mcp` 的 npm 包、工具注册项或 VSIX 依赖，也不由 Marketplace 发布。
- 从 Release 的源码归档解压后，在本目录运行即可；需要 Python 3.13、`pip install -r requirements.txt`（Pillow、NumPy）、Blender 5.3.1 和带 DDS coder 的 ImageMagick。也可在父仓库初始化子模块并进入 `submodules/stellaris-blender-pipeline/`。
- CWTools VS Code 扩展继续负责 `.mesh/.anim` 的交互预览与静态检查。`pdxflow cwtools-check` 复用父仓库 `client/webview/pdxMeshParser.ts` 的无界面解析器交叉验收；只有这条验收命令需要 CWTools 工作区，其他盘点/打包/Blender 命令不依赖 MCP 服务。父仓库自动定位失败时设 `PDXFLOW_CWTOOLS_ROOT` 或传 `--cwtools-root`。

```powershell
python -m pdxflow --version
python -m pdxflow doctor
python -m unittest discover -s tests -v
$env:PDXFLOW_GAME_ROOT = 'D:/Steam/steamapps/common/Stellaris'
$env:PDXFLOW_BLENDER = 'D:/Steam/steamapps/common/Blender/blender.exe'
```

## 命令地图

| 阶段 | 命令 | 确定性结果 |
| --- | --- | --- |
| 资产盘点 | `python -m pdxflow inspect-gfx --gfx FILE --mod-root MOD --out report.json` | 网格、材质映射、贴图分层解析、DDS 头/长度/哈希、缺失与歧义、未引用本地贴图 |
| 定义盘点 | `python -m pdxflow inspect-asset --asset FILE --mod-root MOD --out report.json` | entity/state/animation 引用与 locator 清单 |
| 整目录盘点 | `python -m pdxflow inspect-bundle --directory DIR --mod-root MOD --out-dir DIR` | 每个 gfx/asset 的独立报告和摘要 |
| 普通模型探测 | `python -m pdxflow source probe --input MODEL.obj|MODEL.fbx --out report.json` | 源网格、材质名、armature/骨、Action 与 Empty；不写资产 |
| 从源模型构建 | `python -m pdxflow source build --recipe recipe.json --out-dir OUT [--archive] [--save-blend]` | raw 贴图转 PDX DDS，显式映射材质/定位器/已有 rig 与动画，原生导出、定义、暂存、再导入报告；见[源模型导入](source-ingestion.md) |
| shader 约定 | `python -m pdxflow shader-info [--shader PdxMeshShip] [--out FILE]` | 已验证 profile、通道公式、预览近似与未模拟的运行时效果 |
| 手工贴图转换 | `python -m pdxflow textures convert --input art.png --output Out.dds --format dxt5 --report r.json` | 压缩格式与完整 mip 链；编码结果不符即拒绝 |
| 内置占位候选 | `python -m pdxflow textures candidates --gfx FILE --mod-root MOD --out-dir candidates` | 仅生成到显式候选目录的占位 DDS 和来源报告；不是成品美术，不改 mod |
| 外部美术候选 | `python -m pdxflow textures generate --gfx FILE --mod-root MOD --out-dir gen --provider-cmd 'python provider.py' [--prompt-file brief.txt]` | 调用可选外部提供方生成 RGBA PNG；技术 QA 后停在待评审，不写 DDS |
| 评审后晋升 | `python -m pdxflow textures promote --generation-report gen/generation-report.json --reviews reviews.json --out-dir approved` | 只把哈希未变且明确批准、有评审人和记录的候选压为 DDS 到新目录；不安装 |
| 法线重排 | `python -m pdxflow textures pack-normal --input normal_rgb.png --emissive mask.png --output Normal.dds` | 标准 RGB 切线法线 → PDX `G,A` 法线 + `B` 自发光掩码 |
| 高光打包 | `python -m pdxflow textures pack-specular --roughness r.png --metalness m.png --faction-mask f.png [--specular-strength s.png] --output Spec.dds` | 粗糙度/金属度/阵营掩码/高光强度 → 真实 `A,B,R,G` 约定 |
| 导入检查 | `python -m pdxflow blender inspect --mesh FILE [--anim FILE] --mod-root MOD --out report.json` | 隔离 Blender 导入：网格、材质图像、骨架、locator、动作范围、每网格权重覆盖 |
| 材质重建与导出 | `python -m pdxflow blender rebuild --mesh FILE --gfx FILE --pdxmesh NAME --mod-root MOD [--anim FILE] --out-dir OUT [--unsupported-shader-policy strict|keep] [--allow-ambiguous] [--save-blend]` | profile-aware 预览材质、原生 `.mesh/.anim`、日志和报告；默认拒绝未验证 shader |
| 预览图 | `python -m pdxflow render-preview --blend scene.blend --out preview.png --report r.json` | 无界面 Eevee/备用渲染器、自动包围盒相机和三点光 |
| 定义生成 | `manifest` → `build-package` | 唯一命名的 `.gfx/.asset` 与冲突保护 |
| 暂存 mod | `stage-mod --manifest m.json --mesh-source MESH --texture-map tx.json --animation-map an.json --out-dir stage --archive` | 自包含目录、`descriptor.mod`、来源/哈希清单和可选 zip |
| CWTools 验收 | `cwtools-check --mesh OUT.mesh [--anim OUT.anim] [--compare-anim SOURCE.anim] --out cwtools.json` | 调用 CWTools 预览的 `parsePdxMesh/parsePdxAnim`，报告几何与动画数值、通道布局 |

## 已核实的通道约定

依据本机 Stellaris 4.6.2 原文安装的 `gfx/fx/pdxmesh_ship.fxh`、`gfx/fx/pdxmesh.shader` 与 `gfx/fx/standardfuncsgfx.fxh`；`shader-info` 输出可机读的同一契约。

- **法线 `Normal.dds`**：引擎 `UnpackRRxGNormal` 取 `G=2nx-1`、`A=-(2ny-1)`、`B` 为自发光掩码，重建 `nz=sqrt(saturate(1-nx²-ny²))`；`R` 不参与这个法线解码。`pack-normal` 因此写 `G_pdx=0.5nx+0.5`、`A_pdx=0.5-0.5ny`、`B`=自发光，`R` 复制 `G` 仅作兼容。若美术给的是已打包 PDX 贴图，应直接 `convert` 而不要二次打包。
- **高光 `Specular.dds`**：`R` 是阵营着色/自发光掩码，`G` 驱动引擎 `SpecRemapped=G²×0.4` 的介质高光强度，`B` 是原始金属度再映射 `MetalnessRemapped=1-(1-B)²`，`A` 是引擎原始 glossiness（不是 roughness）。
- `pack-specular` 写 `R=faction mask`、`A=1-roughness`、`B=1-sqrt(1-metalness)`、`G=sqrt(s)`，其中 `s` 是归一化到引擎最大 0.4 F0 的高光强度，来自灰度 `--specular-strength`。不给该图时取 `s=0.1`（物理介质约 0.04 F0），8 位 `G≈81`。早期文档的“G 保留为 255”已被一手 HLSL 否定，不再使用。
- **Blender 预览**：Normal 按上式重建切线法线；Roughness←`1-A`；Metallic←`1-(1-B)²`；Specular IOR Level 近似连接 `G²×0.4`；Emission←漫反射颜色乘自发光掩码。`PdxMeshShip` 的 `B` 自发光、`PdxMeshShipDiffuseEmissive` 用 `R` 再乘阵营掩码，`PdxMeshStandard` 纯基础路径不把 `B` 当自发光。Blender 的 Principled 混合与引擎 `MetalnessToSpec`、环境反射、光照不是同一实现，数值节点不代表逐像素等价。

## Shader profile 与安全门禁

| profile | 覆盖名称 | 预览语义与诚实边界 |
| --- | --- | --- |
| verified PBR | `PdxMeshShip`、`PdxMeshShipSkinned`、`PdxMeshShipDiffuseEmissive`、`PdxMeshShipDiffuseEmissiveSkinned`、`PdxMeshStandard`、`PdxMeshStandardSkinned` | 通道和重映射按一手 HLSL；`channels_verified` 只指通道契约。运行时rim light、伤害、隐形、阵营颜色/贴花动画等不模拟；Blender光照仍近似 |
| additive | `PdxMeshAlphaAdditive`、`PdxMeshAlphaAdditiveSkinned` | `approximate_blend`：只绑定漫反射，RGBA 混合近似的自发光/透明预览；dissolve、UV动画、bloom不是精确输出 |
| portrait | `PdxMeshPortrait`、`PdxMeshPortraitSkinned` | `approximate_blend`：偏无光照的 diffuse×alpha 近似；头发、服装、HueShift、自定义图层不模拟 |

默认 `strict`：只要所选 meshsettings 中出现未验证名称，就在启动 Blender/写出前拒绝，不把船舶通道套到其他 shader。显式 `--unsupported-shader-policy keep` 仅保留不支持的导入原材质，受支持材质仍按各自 profile 重建；报告分别列出 `applied`、`kept`、`untouched` 及近似说明。名称匹配不到嵌入 shape tag 时，只在该导入 shader 唯一对应一条设置时回退，绝不在多个候选间猜。其他 shader/组合仍属未验证范围。

## 可插拔生成候选与评审门禁

内置 `textures candidates` 仍是中性占位 DDS，不声称成品艺术。`textures generate` 是可选的**外部提供方协议**，不捆绑模型、模型权重、API key 或网络调用；没有真实生成模型运行时属于部署者提供的外部能力。

1. 命令盘点缺失贴图，为每个目标写 `requests/<id>.json`，包含 slot、target、setting、尺寸、`output_path` 和按 slot 写明的编码要求（diffuse sRGB；normal 必须直接输出 PDX RRxG；specular 必须直接输出 PDX `R,G,B,A`，不是通用 metallic-roughness）。把请求路径追加到 `--provider-cmd` 后启动独立进程。命令可用 Windows 风格引号或 JSON 字符串数组消歧；仅显式传参时调用，超时/非零退出/未产出均记失败。
2. 提供方只写请求指定的新 PNG。流程要求真实 PNG、8-bit RGBA、尺寸完全一致、图像不能近于纯色（RGB 最大通道标准差至少 0.25），记录 RGB/alpha/亮度统计与 SHA-256；失败或退化输出不进入评审队列。技术 QA 不 certifying 美术质量。
3. 成功只得到 `generation-report.json` 中 `generated_pending_review`，不生成也不安装 DDS。评审记录格式：`{"schema":1,"decisions":[{"target_name":"Hull.dds","approved":true,"reviewer":"作者或评审者","notes":"具体评审意见"}]}`。审批是自述记录，不是密码学身份或质量证明。
4. `textures promote` 只处理明确 `approved=true`、评审人和 notes 非空且 PNG 哈希仍匹配的候选，压缩为指定 DDS（默认 BC3/DXT5 全 mip 链）到显式新目录，报告 `approved_candidate_packaged_not_installed`、评审者/记录与 DDS 哈希；未审、拒绝、变更或缺失的候选跳过。程序从不把候选装进源 mod。
5. 晋升后的 DDS 仍需 `inspect-gfx`、暂存/安装评审和真实游戏接受。已有测试只证明外部命令桥、失败/纯色拦截、审核/晋升门禁；测试用合成梯度 PNG 提供方，不是生成模型，未做真实 AI 模型质量、风格一致性或实机验收。

## 源模型导入（0.3.0）

`source probe/build` 把普通 OBJ/FBX 与未处理贴图接入：配方显式映射材质、处理 PDX DDS、添加 locator、传递已有 FBX rig/蒙皮/Action，原生导出后生成 `.gfx/.asset` 并暂存、再导入。详细字段、验证数字与边界见[源模型导入](source-ingestion.md)。这项能力不替代现有 `.mesh` 重建，也不自动创建绑定或保证真实游戏注册/观感通过。

## 真实回归证据（0.2.0 硬化）

样本只读，输出都在被忽略的 `artifacts/`，未随 release 上传含第三方内容的 zip。

- **主机**：`python -m unittest discover -s tests -v` → 19 passed；覆盖 G 打包/解码、profile 与 strict/keep、外部提供方协议/退化输出/批准后 DDS 晋升、原有 DDS/清单/暂存等。
- **原基线**：`python tools/qualify.py` → Blender 5.3.1 release 16/0、animation 56/0。
- **真实 Xyston 关闭动画**：438 samples、15.01714 fps、3 骨；重导出后 `joint4/joint5` 无动画标志、`joint6:q`，新增合成 scale 轨道已消除。输出与源同为 7,335 字节；四元数符号归一后最大旋转分量误差 `8.94e-8`、平移 `5.00e-16`、缩放 `5.96e-8`，CWTools 解析通过。大小与通道布局相同不宣称字节相同：比较仍有浮点/四元数归一化差异，因此验收比较语义数值及布局。
- **真实 Xyston 舰船**：默认 strict 下 40 个材质全为 `PdxMeshShip`/`channels_verified`，原生导出再经 CWTools 得 40 shapes、29 locators；G 已进入材质节点并写入报告。
- **真实原版加法光**：`system_lightning_locations.mesh` 以 `PdxMeshAlphaAdditive`、`approximate_blend` 重建 applied 1，贴图路径解析到 512×512；原生导出 CWTools 解析通过。这验证了新 profile 的桥接与导出，不是加色亮度或游戏内观感验收。
- **真实原版头像**：`portrait_extradimensional_01_mesh` strict 因未验证的 `PdxMeshPortraitAnimateUV`、`PdxMeshAlphaAdditiveAnimateUV` 设置直接拒绝并无输出；keep 重建 8 个 `PdxMeshPortrait` 并保留 3 个未知原材质，CWTools 解析通过。
- **蒙皮与多材质复杂编辑夹具**：在上述真实头像的 30 骨 rig 上，将一个真实蒙皮网格按面拆到第二个复制的 PDX 材质槽，再原生导出、独立重导入：11 网格、1,602 顶点、560 面、12 材质槽、30 骨；被拆分正文网格 255 顶点/85 面、两个槽（42+43 面）、全部顶点有权重、每顶点最多 4 个影响，全部 11 网格均有蒙皮权重；CWTools 得 11 shapes、12 submeshes、12 skinned submeshes。这是程序构造的多材质夹具，不是对任意商业模型、全部拓扑/骨骼继承限制或游戏内编辑器的保证。
- **初轮 Xyston 盘点/暂存**仍有效：3 个 pdxmesh、41 条设置、38 个唯一贴图引用、0 缺失；三组同名不同内容高光副本仍需作者决定；初轮真实重建与约 55.5 MB zip 仅为本地证据，不随公开 release 分发。

## 仍需人工/后续验收

1. 在真实 Stellaris 启动并启用暂存 mod 后验收灯光、自发光、透明混合、法线方向、动画时机与各 shader 观感。本轮是 HLSL/源码约定核对、Blender 导入导出与预览、CWTools 解析和暂存/数值验证，没有宣称已进入游戏，也未做 CWTools VS Code UI 截图。
2. Xyston 中三组同名不同内容 DDS 需作者取舍；工具不删除或覆盖。
3. 未列 profile 的专用通道语义继续拒绝或保留，不声称已覆盖全引擎 shader；additive/portrait 是明确标记的近似预览。
4. 生成式美术质量仍需真实外部模型/作者评审；随附验证只覆盖可插拔流程及合成技术测试，没有模型质量实测，也不保证审核一定能发现语义错误。
5. 动画归一化已在实测剪辑上消除多余通道；其他骨骼数量、关键帧密度、浮点布局、重名骨/约束或手写新动画仍需逐资产数值验收，不承诺二进制逐字节一致。