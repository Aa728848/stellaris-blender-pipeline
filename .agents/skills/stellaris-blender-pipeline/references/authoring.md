# Blender 制作与验收手册

> 在 `pdxflow` 没有现成创作命令时，用 Blender 脚本或界面完成模型、材质、绑定、权重、动画和定位器，再把结果送入确定性导出。本文的约束来自当前原生导出器、源模型 worker 和已跑通的合成资产；先按领域检查，再写代码。

## 交付路线与脚本纪律

1. 在 `artifacts/<任务>/authoring/` 新建工作目录，保留脚本、参数、输入清单、中间 `.blend/.fbx` 与日志；源文件只读。
2. 用隔离 Blender 运行：`blender --background --factory-startup --python script.py -- <args>`。依赖 `bpy`/`mathutils`；不要依赖用户已启用插件、未保存界面状态或硬编码临时路径。
3. 优先小步验证：先确认对象/骨架/材质/动作名，再制作；导出中间 FBX 到新路径。只有标准 FBX/OBJ 被 `source` 直接接受，`.blend` 用于审阅或再次导出，不能直接当配方输入。
4. 中间 FBX 必须重新 `source probe`：导入后的材质名、armature、Action 名、Empty 与脚本视图中的名称可能不同（例如 FBX 动作可能成为 `Rig|Rig|Recoil_Action`）。按报告写配方，不按预期写。
5. 构建输出使用新的 `--out-dir`。`source build` 失败会保留现场；修复脚本后另建新输出目录，不手删或复用旧目录。

推荐交接：**Blender 脚本/界面制作 → 新 FBX → `source probe` → 配方 → `source build` → 再导入/CWTools → 人工观感与实机**。已有 Stellaris `.mesh` 的修复仍走 `blender inspect/rebuild`。

## 模型与几何

- 原生导出只考虑 mesh，且对象至少有一个材质槽带 `material["shader"]` 才会进入 PDX 导出。`source build` 会为所有导入网格按配方映射材质；未映射的已有材质直接失败，不会悄悄跳过。
- 清理辅助对象、重复实例和不该交付的几何。静态 `source` 导入的每个 mesh 都会参与导出；不要把构造用线框、碰撞代理、刀模或隐藏的原型一并留在 FBX。
- 检查 UV 层真实存在且有有效坐标、面没有退化、法线/切线预览正确、对象父子与变换是想要的尺度。导出可能三角化并按材质/UV/法线接缝拆顶点，再导入顶点/面数不必等于源 Blender 计数；比较几何语义与渲染，不要只追数字相等。
- 源配方 `scale` 写入生成的 pdxmesh/entity 定义，不会缩放源几何或骨架。需要改变建模尺寸/枢轴时在 Blender 中完成并重新验收，不能只填一个 scale 当作几何已调整。

## 材质与贴图

原生导出器 `get_material_textures` 的真实规则：

- 材质必须带自定义属性 `mat["shader"] = "<受支持名称>"`。没有该属性的槽在直接原生导出时被跳过；使用 `source build` 则由配方显式映射目标材质。
- 从连接到 `Material Output > Surface` 的 shader 根开始，沿 **Base Color → `diff`、Roughness → `spec`、Normal → `n`** 的已链接输入向上找第一条 Image Texture，并记录图像 basename。没有有效 Material Output 或 Surface shader 会失败；找不到某通道只告警并省略该贴图。
- 因此不要只在 Blender 视口看到图就认为已接入导出。最终材质优先交给 `source build` 或 `blender rebuild` 的 profile-aware 构图与报告。脚本直接造材质时保留上述节点链和属性，并用原生导出/再导入验证图像 basename 与 `exists`。

通道与 profile 决策：

| 原始输入 | 正确路线 | 常见错误 |
| --- | --- | --- |
| 普通 sRGB 漫反射/Albedo | 配方 `diffuse` → DXT5、全 mip | 把灰度金属度/粗糙度当做普通漫反射直接转换 |
| 标准切线 RGB 法线，可选灰度自发光 | 配方 `normal.source`、`normal.emissive` → PDX `G=0.5+0.5nx`、`A=0.5-0.5ny`、`B=自发光` | 把已经打包的 PDX 法线再次 pack；自行翻转 Y 后不确认 |
| roughness、metalness、faction mask、specular strength | 配方 `specular` 对应字段 → PDX `R=mask、G=sqrt(strength)、B=1-sqrt(1-metal)、A=1-roughness` | 把 B 当金属度原值、把 A 当粗糙度；或把已打包 DDS 再打包 |
| additive / portrait | 只给 `diffuse`；plain portrait 标记为近似预览 | 给它们塞 normal/spec，或当作 PBR 精确等价 |

- 只用 `shader-info` 列出的验证 profile。未知 shader 默认 `strict` 拒绝；不要自行降为 `keep`，除非用户明确接受并记录。未列 flow/UV 动画/HueShift/dissolve 等不假装已模拟。
- `PdxMeshShip*` 的 Roughness/Metallic/Specular 是近似节点，法线 B 是 emissive mask；发射视觉不是完整游戏光照。预览正确不等于引擎逐像素等价。
- 多材质对象允许按面分配槽，但每个实际使用的源材质都必须有映射。`default_material` 只给没有槽/空槽的网格，不覆盖已有但未列出的源材质名。

验收：阅读 `blender.source_materials`（或 rebuild 的 `applied/kept/untouched`）及 `reimport.scene.meshes[].materials[]`；确认 shader、图像 basename、`exists=true`、尺寸；再检查预览。`untouched` 不是已完成重建，`kept` 是明确保留的未验证 shader。

## 绑定与权重

原生导出 `get_mesh_skin_info` 的真实规则：

- 骨骼写出从 `rig.data.bones[0]` 开始递归其 children；带 `PDX_IGNOREJOINT` 标记的骨被排除。存在多个根、游离骨或非后代骨时，它们不在该导出骨架中。让所有参与绑定的骨位于一个以首骨为根的层级，或明确先整理骨架，不能只按视口看起来连上判断。
- 只读取网格上的 **第一个 Armature modifier**，目标就是导出的 rig。每个顶点权重按 vertex group 名称匹配导出骨名。**任何非零权重组若匹配不到导出骨，原生导出直接报错**；零权重被忽略。删除辅助/临时顶点组或确保它们为零，不要把非变形辅助骨随便混进顶点组。
- `PDX_MAXSKININFS = 4`。某顶点超过四个非零影响时，导出器按权重取前四并只对保留项重新归一化，同时写 warning；这可能改变变形。**不超过四个影响时导出器不会替你归一化**——制作脚本必须保证每顶点非零权重和约为 1，且没有未加权顶点。
- 纯刚体零件可一线骨权重 1；柔性区域使用可控的 1–4 骨混合。自动热权重对重叠壳、非流形、分离内构可能失败或泄漏，使用前检查所有顶点；不要为了让统计变绿而把所有顶点粗暴赋给根骨，角色会失去变形。

脚本检查建议：在导出前逐顶点断言 `0 < nonzero_count <= 4`、权重和接近 1、组名全部属于目标导出骨；确认 armature modifier 数量/目标正确、rest pose 正确。不要应用 Armature modifier 来“固定”模型，那会破坏蒙皮。

交接验收：在 `source build` 报告看源 `blender.source_scene.meshes[].skinning` 与 `reimport.scene.meshes[].skinning`：`armature_modifiers=1`、`unweighted_vertices=0`、`weighted_vertices` 等于顶点数、`max_weighted_influences<=4`、顶点组名与骨一致。注意原生导出会按接缝拆顶点，再导入顶点数增加是正常的；关键是拆出的所有顶点仍加权且骨数正确。最后由人工观察弯曲/旋转时是否穿插、塌陷或错骨。

## 动画

原生 `export_animfile` 与 `source` worker 的真实行为：

- 导出取 **active object 对应的 armature**，沿同一首骨层级取导出骨，逐整数帧采样 `[frame_start, frame_end]`。`source` worker 会选配方指定/唯一 rig、赋 `rig.animation_data.action = Action`、设置 active，再按配方 `fps` 设置 scene render fps；不支持分数帧范围。
- Blender 4.4+ 分层 Action 赋给 rig 时必须有兼容的 action slot。导入 FBX 自带的活动 Action 可用，但脚本应检查 `rig.animation_data.action`、实际 Action 名与槽，再把动作交给 FBX。不要只创建了一个没有绑定到目标 rig 的 Action 就结束。
- 关键帧优先写在姿势骨（如 `pose.bones["gun"].rotation_quaternion` 或 `rotation_euler`），让 evaluated pose 在整段连续运动。原生导出只采样骨的父相对变换，不把任意对象级动画、材质动画或自定义属性动画变成骨骼通道；rig 对象保持稳定，移动意图写进根骨。约束/驱动器可能被采样但未广泛验证，优先显式关键帧并在目标范围检查。
- 通道不是“每个骨都写全”。导出比较采样值：平移/四元数变化超过约 `1e-6`、缩放超过约 `1e-5`，或 rig 带有原生导入保存的通道标志时才写 `t/q/s`。常量骨通道为空可以正常；应动的骨却是空通道，先检查是否驱动了正确骨/槽/帧范围。四元数按符号等价比较。
- fps 决定时长：新 FBX 动画经配方构建时必须在顶层填与实际制作相符的整数 `fps`（1..240）。直接走原生 `export_animfile` 时取 scene fps；从原 PDX 动画导入的 rig 可能带 `io_pdx_anim_fps`，导出器优先保留该值并在 scene 改动时告警，不要通过随意改场景 fps 来“修”已导入动画时长。

FBX 交接要点：动作要真正导出进 FBX；测试夹具使用 `bake_anim=True`、`bake_anim_use_all_actions=True`、`bake_anim_use_nla_strips=False`、`bake_anim_force_startend_keying=True` 并重新 probe 验证。导入后的 Action 名与帧范围以 `scene.actions[]` 为准；配方 `animations[].action` 用精确实际名，`frame_start/frame_end` 可选但遇到范围补齐/裁剪时显式填写。不要只凭脚本里的 Action 名填配方。

验收：`blender.animations_exported[]` 应有每个请求的 `frame_start/frame_end/samples/fps`，`samples=end-start+1`，输出文件存在且非空；`reimport.animation_import.frame_range` 验证首条动画可读，CWTools 给出 `fps/sampleCount/bones[].animatedChannels`。`source build` 的自动再导入与可选 CWTools 只读第一条动画，**多动画配方要逐个再导入/解析**，不能把首条通过扩大为全部通过。检查预期骨确实有通道且时间语义正确；解析通过不代表实机动作/朝向/时机正确。

## 定位器

原生导出 `exp_locs=True` 会枚举场景中 `obj.data is None` 的对象写出，即所有 Empty，不只是你在配方里命名的挂点。`get_locators_info` 按世界变换分解位置/旋转，带缩放时尝试写 `tx` 完整变换；但引擎对完整 `tx` 的支持仍有 TODO，不宜依赖任意缩放定位器。

- **推荐显式管理**：FBX 导入的辅助 Empty（导出器节点、旧挂点、相机目标等）会被导出。用配方 `ignore_source_empties: true` 清掉导入 EMPTY，再只在 `locators` 声明需要的挂点；或者先在 Blender 脚本里删除辅助 Empty，只留下确实要交付的 Empty。不要以为它们只是视口辅助。
- 配方 locator 的 `position=[x,y,z]`、`rotation_wxyz=[w,x,y,z]` 是 Blender 世界变换；写入后脚本/worker 再处理父骨。`bone` 必须存在于导出骨架。静态挂点不填骨；随炮塔/炮管运动必须绑定正确骨，仅把 Empty 放在骨附近不会跟随。
- 绑定骨时导出器用 `bone_pose_world^-1 @ locator_world` 保存常量骨局部偏移，再导入折回世界坐标；制作时仍建议在 rest pose 定义，避免当前帧形变影响理解。保持定位器缩放为 1（或先与用户确认并实测 `tx` 行为），名称唯一且不要与骨/对象重名。
- 原生导出在对象重名时名称可能变化；配方显式 locator 遇现有对象重名直接报错。不要用占位名 `Empty.001` 填配方，先给真实意图名称。

验收：`blender.locators.added[]` 是新增挂点；`blender.scene.locators[]` 是导出前场景全部 Empty；`reimport.scene.locators[]` 核对实际写出的名称、`position`、`parent_bone`（静态应为 null）。CWTools `locators` 只给数量，不能替代名称/父骨/位置检查。若多出辅助挂点，先清 Empty 或使用 `ignore_source_empties`。挂点随动正确性需要预览/实机确认。

## 读懂报告再修

| 位置/字段 | 含义 |
| --- | --- |
| `source probe`：`scene.meshes[].materials[]`、`armatures[].bones`、`actions[]`、`locators[]` | 导入后真实名称/父子/范围，配方的事实来源 |
| `source-build-report.json`：`textures[]`、`blender.source_materials[]`、`blender.locators`、`blender.animations_exported[]` | 贴图实际格式/mip/哈希；槽映射到 profile；新增挂点；每条动画的帧/采样/fps/字节 |
| `reimport.scene`：网格/UV/材质图像/权重/骨架/locators/actions，`reimport.animation_import` | 独立 Blender 再导入证据；解析不了即失败，但通过只覆盖报告测量项 |
| 可选 `cwtools`：`shapes/submeshes/triangles/locators/bones/animation` | CWTools 无界面解析；核对数量/通道，不替代美术或游戏测试 |

常见症状与优先检查：

| 症状 | 先检查 |
| --- | --- |
| 没有导出网格/材质丢失 | 对象是否 mesh；`mat["shader"]` 与输出节点链是否正确；配方源材质名是否等于 probe；是否误用 `default_material` 期望覆盖未映射已有材质 |
| 权重缺失/导出报 missing or excluded bone | 首个 Armature modifier；组名是否属于首根导出层级；是否残留非骨辅助组；权重和与最多四影响；是否误删/改名骨 |
| 导出多了 locator 或挂点不跟骨 | 场景辅助 EMPTY；`ignore_source_empties`；配方父骨名；是否只是空间位置接近但没设 `parent_type='BONE'` |
| 动画少骨/没有通道/时长异常 | active rig、action slot、关键帧路径、整数帧区间、fps 来源、常量通道、层级根；多动画是否逐条验证；FBX 是否真正带动作 |
| 再导入顶点数变多但外观正常 | 原生导出按 UV/材质/法线接缝拆顶点并三角化；比较总形状/材质/权重覆盖，不要求源/出顶点逐一相等 |

## 交付

说明实际做过什么：脚本与中间产物路径、使用的 recipe、暂存 mod、报告关键数字、失败的尝试如何修复、仍缺的证据。脚本退出或 CWTools 能解析只证明对应检查；人工观感、变形和实机行为单列。没有得到要求不要提交/发布仓库或自动安装 mod；保留失败现场，删除临时文件只按明确路径，绝不递归清理。
