<div align="center">

# 从 OBJ / FBX 制作 Stellaris 资产

**把普通模型、未处理贴图和已有绑定接入同一条可审计流水线。**

源模型探测 · 声明式配方 · PDX DDS · 原生 Blender 导出 · 独立暂存

[![Home](https://img.shields.io/badge/home-stellaris--blender--pipeline-E0A84B.svg)](../readme.md)
[![Pipeline](https://img.shields.io/badge/read-pdxflow%20guide-57B8A8.svg)](pipeline.md)
[![Skill](https://img.shields.io/badge/AI-ready%20Skill-E0A84B.svg)](../.agents/skills/stellaris-blender-pipeline/references/source-ingestion.md)

</div>

> `pdxflow source` 从 OBJ/FBX 开始制作新的暂存 mod。它不会猜材质、绑定或动画的语义：能从源文件读出的给事实，必须由作者决定的内容写进配方。

## 本页导读

| 章节 | 内容 |
| --- | --- |
| 支持范围 | 哪些输入、处理与导出已有实现，哪些仍不自动完成 |
| 三步工作流 | 探测源文件、填写配方、构建暂存 mod |
| 配方字段 | 模型、材质、贴图、定位器、骨架与动画映射 |
| 输出与验收 | 目录结构、报告、公开回归证据与实机边界 |

## 支持范围

| 环节 | 已实现 | 明确边界 |
| --- | --- | --- |
| 源模型 | Blender 5.3 原生导入 `.obj`、`.fbx`；`source probe` 报告网格、材质名、骨骼、动作及 EMPTY | 不读取 `.blend` 创作工程、glTF 等作为配方输入；OBJ 只提供静态几何/材质名 |
| 未处理贴图 | 配方声明 raw diffuse/normal/specular 后自动转 PDX DDS：sRGB 漫反射 DXT5、法线重排、粗糙度/金属度/掩码/高光强度打包 | 不自动识别哪个 PNG 是粗糙度；合并 ORM 需先拆；不自动翻法线方向；不是所有原始贴图都是成品质量 |
| 材质 | 按源材质名映射到受验证 shader profile，生成与现有 worker 一致的预览图；缺材质槽可指定默认目标 | 未列 shader 拒绝，不静默套船体；additive/portrait 仍只是标记的近似的预览 |
| 定位器 | 配方按 Blender 世界坐标新增静态或绑定骨骼的 locator；原生导出/再导入保留名称、位置、父骨 | 自动坐标估计不存在；FBX 导入的全部 Empty 默认也会成为 locator，可用 `ignore_source_empties` 丢弃后显式重建 |
| 绑定与蒙皮 | 已有 FBX armature、顶点组、权重、Armature modifier 由 Blender 原生导出；报告每网格覆盖率 | **不会自动建骨架、蒙皮、补权重、改骨名或重定向**；没有 rig 的 OBJ 只能静态导出 |
| 动画 | 配方把 FBX 导入后的 Action 映射为 `.anim`；可指定帧区间、fps、状态；导出后重新导入并可用 CWTools 解析 | 只转换真实存在的 Action，不生成/修复动画；未验证全部 FBX 绑定/约束/分层 Action；不是自动适配游戏动画类型 |
| 定义与集成 | 生成新前缀的 `.gfx/.asset/.mesh/.anim/.dds`、`descriptor.mod`、哈希清单，可选 zip | 是自包含暂存 mod，不自动安装；真实舰船生成类型、位置、AI、武器槽等游戏侧接线仍需按目标配置并实机验收 |

## 三步工作流

### 1. 探测源模型

```powershell
python -m pdxflow source probe --input path/to/model.fbx --out artifacts/source/probe.json
```

报告中的材质名、armature 对象名、Action 名和 EMPTY 是写配方的依据。OBJ 没有骨架/动作时报告为空，不应凭空填一个不存在的 Action。

### 2. 编写配方

配方是 UTF-8 JSON；路径相对配方文件。下面是一个带未处理贴图、骨骼 locator 与已有 FBX 动作的完整例子：

```json
{
  "schema": 1,
  "title": "My Source Hull",
  "prefix": "my_source_hull",
  "input": "model.fbx",
  "scale": 1.0,
  "armature": "Rig",
  "fps": 30,
  "materials": [{
    "source": "Hull_Source",
    "name": "Hull",
    "shader": "PdxMeshShip",
    "diffuse": "raw/Albedo.png",
    "normal": { "source": "raw/Normal_RGB.png", "emissive": "raw/Emissive.png" },
    "specular": {
      "roughness": "raw/Roughness.png", "metalness": "raw/Metalness.png",
      "faction_mask": "raw/Faction.png", "specular_strength": "raw/Strength.png"
    }
  }],
  "locators": [
    { "name": "muzzle_glow", "position": [0.25, 0.1, 0.75], "rotation_wxyz": [0.92388, 0, 0.382683, 0], "bone": "gun" },
    { "name": "vent", "position": [0, -0.3, 0] }
  ],
  "animations": [{ "name": "recoil", "action": "Rig|Rig|Recoil_Action" }]
}
```

`source probe` 返回的 FBX Action 名可能包含导入器生成的竖线前缀，必须使用实际名字。例子只声明需要的字段；省略动画时可删 `armature/fps/animations`。

### 3. 构建并验收

```powershell
python -m pdxflow source build --recipe artifacts/source/recipe.json --out-dir artifacts/source/built --archive --save-blend --cwtools-root C:/Users/A/Documents/cwtools-vscode
```

- `--out-dir` 必须是新目录或空目录；源模型、贴图、Mtl 等不被修改。失败时保留日志/阶段报告而不假报成功。
- `--archive` 在输出目录生成 `mod.zip`；`--save-blend` 保存导入、赋材质和导出后的场景用于审阅；`--cwtools-root` 可选，指定后同时运行 CWTools 解析验收。
- 默认构建会独立启动第二个 Blender 进程重新导入暂存后的 `.mesh`（如有动画同时导入第一条 `.anim`）；报告含 `reimport.scene`、蒙皮统计、材质图像是否存在与动画导入范围。

## 配方字段

| 字段 | 规则 |
| --- | --- |
| `schema` / `prefix` | 必填；`schema` 为 `1`，`prefix` 是安全标识符；目标 pdxmesh 为 `<prefix>_mesh`、entity 为 `<prefix>_entity` |
| `input` / `format` | 必填 OBJ 或 FBX 路径；`format` 可省，若填写必须与后缀相符 |
| `title` / `scale` | 可选；scale 正数并写入生成的 pdxmesh/entity 定义，不改源几何 |
| `materials[].source/name/shader` | source 是实际导入材质名；name 是目标安全标识与 DDS 命名片段；shader 必须在验证 profile 内 |
| `materials[].diffuse` | 可选 raw sRGB PNG 等；经 ImageMagick 转 BC3/DXT5、全 mip 链 |
| `materials[].normal` | 可省；直接写路径或 `{source,emissive}`；标准切线 RGB → PDX G/A 法线，emissive 灰度写 B（没有时 B=0） |
| `materials[].specular` | 可省；对象至少给一个 `roughness/metalness/faction_mask/specular_strength` 灰度路径；缺失字段按打包器默认（粗糙0、金属0、faction0、strength对应G≈81） |
| `default_material` | 可选，需等于某个 `materials[].name`；只用于源网格没有材质或空槽。已有但未映射的材质名直接报错 |
| `locators[]` | 可选；`name` 唯一，`position=[x,y,z]` 是 Blender 世界坐标，`rotation_wxyz` 可选四元数，`bone` 可选已有骨名并按刚体绑定；名称冲突/骨不存在拒绝 |
| `armature` | 可选；只有一个骨架时可省；多个或需要动画时必须指定对象名 |
| `animations[]` | 可选；每项 `name`、`action`，可选 `frame_start/frame_end` 整数闭区间；存在动画时顶层 `fps` 必填整数 1..240 |
| `states[]` | 可选；`name`、`animation`（引用 animations.name）、`looping` 默认 true；省略时每个动画生成同名 looping state |
| `ignore_source_empties` | 可选 boolean 默认 false；true 时丢弃 FBX 导入的 EMPTY，再只创建配方 locators |

非 PBR profile（plain additive/portrait）只接受 `diffuse`，且必须提供；传入 normal/specular 会拒绝。未知字段、重复来源、缺文件、危险标识符、缺少 fps 等都在写文件前报错。

## 输出与可复查证据

成功输出目录包含 `mod/` 暂存 mod、`mod/descriptor.mod`、生成的 `gfx/models/<prefix>/<prefix>.gfx/.asset/.mesh`、`textures/*.dds`、按需的 `*.anim`、`manifest.json`、原始 `recipe.plan.json`、`source-build-report.json`（及可选 `.blend`、`mod.zip`）。`work/` 保存中间原生导出、处理的 DDS 与动画，用于核对；不写源 mod。

公开回归由 `tests/test_source_pipeline.py` 覆盖，环境具备 Blender 5.3.1 与 ImageMagick 时真实执行，否则跳过并明确给出原因：

| 夹具 | 实测结果 |
| --- | --- |
| 合成 OBJ + 未处理 RGBA/灰度 PNG | 真实 Blender 导入材质 `Hull_Source`；打包 diffuse/normal/specular 3 张 BC3 DXT5 全 mip；原生导出后独立再导入 4 顶点/2 三角面/1 材质；2 个 locator 位置保留；CWTools 读到 1 shape、2 triangles、2 locators |
| 合成二骨 FBX + 蒙皮 + 旋转动作 | Blender 生成 8 顶点、全部加权、2 个 vertex groups 的 rigged FBX；源 Action 实际名为 `Rig|Rig|Recoil_Action`；配方映射后原生导出再导入 24 顶点/12 三角面/全部加权、2 骨、最多1影响；`muzzle_glow` 绑定 `gun`、`vent` 静态，位置保留；recoil 为 31 samples、30 fps、`gun:q`；CWTools 读到 2 bones、2 locators、12 triangles 与同一动画概要 |

这些是合成夹具的可重复证据，不是对任意商业 FBX、全部 DCC 导出器、复杂骨架约束/动画层或真实游戏生成的保证。实机仍需验证新 entity/pdxmesh 的定义接线、朝向/尺度、材质观感、动作与挂点。

## 与其他流程的关系

- 已有 Stellaris `.mesh` 的检查、修复、profile 重建和往返继续使用 [`blender inspect/rebuild`](pipeline.md)。`source` 面向普通外部源模型创建新资产。
- 外部生成式候选仍走 `textures generate/promote`。`source` 配方直接接收未处理 raw PNG；若已有最终 PDX normal/specular DDS，当前不能作为预打包输入直接塞入，需保留 raw 源图，避免二次打包。
- AI 的渐进操作参考见 [source-ingestion Skill](../.agents/skills/stellaris-blender-pipeline/references/source-ingestion.md)。
