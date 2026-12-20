# 模型、动画、定位器、骨架与蒙皮流程

目标是把“导入 → 诊断 → 重建/导出 → 再验收”做成可审计流程。视图只是 Blender 近似，原生二进制最终仍需真实游戏观感验收。模型或动画二进制不由 AI 手改；所有输出到新目录，源文件只读。

## 能力先分清

| 资产环节 | `pdxflow` 当前可以确定性完成 | 当前不应当声称能自动完成 |
| --- | --- | --- |
| 模型导入 | 隔离 Blender 5.3.1 导入 `.mesh`，盘点网格/顶点/面/UV/材质/骨架/动作/挂点 | 任意 Blender 手工建模、重拓扑、雕刻 |
| 材质重建 | 按 gfx 与已验证 profile 重建预览节点；strict/keep 风险门禁 | 所有 shader 引擎等价、自动美术修图 |
| 模型导出 | 原生 `export_meshfile` 生成新 `.mesh`，报告和 CWTools 再解析 | 未实测的任意复杂资产兼容性保证 |
| 动画 | 导入 `.anim`、保留源通道标志、原生重导出、对照时长/采样/骨名/数值 | 未实测剪辑的逐字节一致、自动修复错误动画 |
| 定位器 | 只读清单，名字/数量核对；原生导入导出保留已有 locator | 没有新增、删除、移动或重命名 locator 的专用编辑命令 |
| 骨架与绑定 | 检查现有 armature、骨数、修改器、顶点组与每网格权重覆盖；原生往返验证 | 没有自动建骨架、蒙皮绑定、重新父级或权重绘制命令 |
| 多材质 | 检查材质槽、重建受支持材质；真实夹具证明原生导出/再导入可保留多槽与权重 | 没有通用材质槽/面分配编辑器；夹具不是任意复杂编辑保证 |
| 暂存 | 生成新命名定义、自包含 staging、复制已验证资源、哈希清单 | 自动安装/启用 mod 或代替游戏验收 |

## 1. 只读体检（任何模型任务先做）

```powershell
python -m pdxflow doctor
python -m pdxflow blender inspect --mesh <FILE.mesh> --anim <FILE.anim> --mod-root <MOD_ROOT> --game-root <GAME_ROOT> --out artifacts/inspect/report.json
```

没有动画就省略 `--anim`。报告中的 `scene` 是事实来源：网格/顶点/面、材质 shader 与图像是否存在、armature 与骨名、locator 名称/数量、动作范围。每个网格的 `skinning` 包含 armature 修改器数、顶点组数、有权重/无权重顶点数、最大影响数、材质槽数。先向用户报告异常（图像缺失、unweighted、未验证 shader），再选下一步。

如果缺的是 gfx 引用的贴图，先回[贴图流程](textures-and-shaders.md)。`rebuild` 要求贴图完整解析，不能把缺图当成功。

## 2. 模型导入、重建、预览与导出

```powershell
python -m pdxflow blender rebuild --mesh <FILE.mesh> --gfx <FILE.gfx> --pdxmesh <NAME> --mod-root <MOD_ROOT> --game-root <GAME_ROOT> --out-dir artifacts/model --save-blend
python -m pdxflow render-preview --blend artifacts/model/<saved>.blend --out artifacts/model/preview.png --report artifacts/model/render-report.json
```

- 默认 strict。先读报告和日志，再汇报哪些材质 applied、profile/fidelity 是什么、输出在哪。发生未验证 shader 拒绝时解释具体设置；`--unsupported-shader-policy keep` 需用户明确同意，keep 只是保留未知材质原样，不是“全部重建成功”。
- 同名不同内容 DDS 默认拒绝；只有用户决定并同意后才加 `--allow-ambiguous`，报告必须保留歧义及副本来源。
- `--save-blend` 生成可审阅场景，`render-preview` 无界面渲染近似图。AI 能看图时检查轮廓、缺失材质/明显错色，不能从缩略图保证引擎灯光数值。
- 导出是原生 `.mesh`。再跑 `blender inspect`（独立输出目录）和 `cwtools-check`，比较形状/子网格/三角面/材质图像/骨架/locators；数值相等或作者确认之前不称保真完成。

## 3. 动画往返与保真

```powershell
python -m pdxflow blender rebuild --mesh <FILE.mesh> --gfx <FILE.gfx> --pdxmesh <NAME> --mod-root <MOD_ROOT> --game-root <GAME_ROOT> --anim <SOURCE.anim> --out-dir artifacts/anim
python -m pdxflow cwtools-check --mesh artifacts/anim/<OUT>.mesh --anim artifacts/anim/<OUT>.anim --compare-anim <SOURCE.anim> --out artifacts/anim/cwtools.json
```

汇报采样数、fps、骨名、各骨 animated channels、四元数符号归一后的分量误差、平移/缩放误差、是否新增恒定通道。源仅有 `joint6:q` 而输出写成 `joint6:qs` 是布局差异，即使数值接近也要报告。当前 importer/exporter 保存源标志并忽略分解噪声，但浮点序列化/四元数符号仍可造成字节差异；不要把等大小当作字节一致。

## 4. 定位器

`blender inspect` 已列现有 locator；原生导出后独立再导入核对名字/数量，CWTools 报告也给出 locators。可交付的是清单、导出保留证据或缺失/漂移诊断。用户要“把挂点移到某骨/新增炮口”时说明当前没有专用编辑命令；可在 Blender 手工修改后用原生导出并重新验收，不要用脚本直接改二进制或宣称自动编辑已实现。

## 5. 蒙皮与绑定

- **诊断现有绑定**：检查 armature 数量/骨数、每网格 armature modifier、顶点组数、加权/未加权顶点、最大影响数。真实原版头像回归中 11 个网格均有 armature modifier 和权重，30 骨，最多 4 个影响；这仅是该资产结果。
- **多材质槽**：报告每网格材质槽/材质列表，检查各槽 shader 和图像是否存在。原生导出再导入可验证槽位、权重、材质是否正确保留。公开回归的多材质蒙皮是“真实头像 rig + 程序拆出第二个材质槽”的夹具：11 网格、12 槽、12 skinned submeshes，不代表任意绑定/权重都能自动制作。
- **请求自动绑定/改权重/重定向**：pdxflow 内核没有这些创作命令，AI 不必因此拒绝任务。可以读[AI Blender 制作](ai-authoring.md)，自主编写 `bpy` 脚本创建/修改骨架、顶点组、权重或动作，写出中间 FBX/.blend，再经源导入/原生导出验收。脚本产物属于 AI 制作而非内置保证；AI 不伪造权重结果，也不能把 CWTools 能解析当作游戏内变形正确。

## 6. 独立交付与最终验收

需要做成新独立 mod 时按 `python -m pdxflow manifest --help`、`build-package --help`、`stage-mod --help` 确认参数；概念流程是盘点 → 确定唯一新前缀/状态引用 → `manifest` → 审核映射 → `build-package`/`stage-mod` 到新目录 → 盘点暂存区、Blender 再导入、CWTools。不要覆盖源 gfx 名称，不把本地含第三方素材的大 zip 自动上传为公开 release asset。

最终交付用简短清单：处理范围、产物绝对路径、通过的主机/Blender/CWTools 检查、数值证据、警告/例外，以及仍需作者决定或真实游戏验收的事项。完整发布边界见[流水线说明](../../../../docs/pipeline.md)。
