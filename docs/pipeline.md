# pdxflow：对话式 Stellaris Blender 资产流水线

`pdxflow` 是构建在本仓库（Axis-qc `io_pdx_mesh_for_blender` 基线）之上的确定性自动化层。它把盘点、贴图处理、风险门禁、Blender 操作、暂存和验收拆成可单独运行、可留证据的命令，供人或 AI 助手按 [操作 Skill](../.agents/skills/stellaris-blender-pipeline/SKILL.md) 调用。AI 负责澄清美术意图和评审候选图；最终文件写入、覆盖保护、导出和验收由程序完成。

## 快速开始

本仓库是 `cwtools-vscode` 的子模块，位于父仓库的 `submodules/stellaris-blender-pipeline/`；以下命令均在本子模块根目录运行。默认从父仓库 `client/webview/pdxMeshParser.ts` 复用 CWTools 的 `.mesh/.anim` 解析契约。需要 Python 3.13、`requirements.txt` 中的 Pillow/NumPy、Blender 5.3.1 及带 DDS 编码器的 ImageMagick。

```powershell
python -m pdxflow doctor
python -m unittest discover -s tests -v
$env:PDXFLOW_GAME_ROOT = 'D:/Steam/steamapps/common/Stellaris'
$env:PDXFLOW_BLENDER = 'D:/Steam/steamapps/common/Blender/blender.exe'
```

`PDXFLOW_GAME_ROOT`、`PDXFLOW_BLENDER` 可省略以使用本机默认值；也可逐命令传 `--game-root`、`--blender`。验收 CWTools 需要使用本机已有依赖的 CWTools 工作区，默认 `C:/Users/A/Documents/cwtools-vscode`，可用 `PDXFLOW_CWTOOLS_ROOT` 或 `--cwtools-root` 指定。

## 命令地图

| 阶段 | 命令 | 确定性结果 |
| --- | --- | --- |
| 资产盘点 | `python -m pdxflow inspect-gfx --gfx FILE --mod-root MOD --out report.json` | 网格、材质映射、贴图分层解析、DDS 头/长度/哈希、缺失与歧义、未引用本地贴图 |
| 定义盘点 | `python -m pdxflow inspect-asset --asset FILE --mod-root MOD --out report.json` | entity/state/animation 引用与 locator 清单 |
| 整目录盘点 | `python -m pdxflow inspect-bundle --directory DIR --mod-root MOD --out-dir DIR` | 每个 gfx/asset 的独立报告和摘要 |
| 手工贴图转换 | `python -m pdxflow textures convert --input art.png --output Out.dds --format dxt5 --report r.json` | 压缩格式与完整 mip 链；编码结果不符即拒绝 |
| 缺失贴图候选 | `python -m pdxflow textures candidates --gfx FILE --mod-root MOD --out-dir candidates` | 仅生成到显式候选目录的占位 DDS 和来源报告；不改 mod |
| 法线重排 | `python -m pdxflow textures pack-normal --input normal_rgb.png --emissive mask.png --output Normal.dds` | 标准 RGB 切线法线 → PDX `G,A` 法线 + `B` 自发光掩码 |
| 高光打包 | `python -m pdxflow textures pack-specular --roughness r.png --metalness m.png --faction-mask f.png --output Spec.dds` | 粗糙度/金属度/阵营掩码 → PDX `A,B,R` 通道 |
| 导入检查 | `python -m pdxflow blender inspect --mesh FILE --anim FILE --mod-root MOD --out report.json` | 隔离 Blender 5.3.1 导入：网格/顶点/面/UV/材质图像/骨架/locator/动作范围 |
| 材质重建与导出 | `python -m pdxflow blender rebuild --mesh FILE --gfx FILE --pdxmesh NAME --mod-root MOD --anim FILE --out-dir OUT [--allow-ambiguous] [--save-blend]` | 重建预览材质节点，原生导出 `.mesh/.anim`，保留报告和日志 |
| 预览图 | `python -m pdxflow render-preview --blend scene.blend --out preview.png --report r.json` | 无界面 Eevee/备用渲染器、自动包围盒相机和三点光 |
| 定义生成 | `python -m pdxflow manifest --gfx FILE --asset FILE --pdxmesh NAME --prefix new_prefix --out manifest.json` 后接 `build-package` | 唯一命名的 `.gfx/.asset` 与冲突保护 |
| 暂存 mod | `python -m pdxflow stage-mod --manifest m.json --mesh-source MESH --texture-map tx.json --animation-map an.json --out-dir stage --archive` | 自包含目录、`descriptor.mod`、来源/哈希清单和可选 zip |
| CWTools 验收 | `python -m pdxflow cwtools-check --mesh OUT.mesh --anim OUT.anim --compare-anim SOURCE.anim --out cwtools.json` | 直接调用 CWTools 预览使用的 `parsePdxMesh/parsePdxAnim`，输出几何统计与动画数值等价 |

`textures pack-normal` 的约定：对标准切线法线 `nx=2R-1, ny=2G-1`，写入 `G_pdx=0.5nx+0.5`、`A_pdx=0.5-0.5ny`，`B` 为自发光灰度，`R` 复制 `G`。`pack-specular` 写入 `R=faction mask`、`G=255`、`A=1-roughness`、`B=1-sqrt(1-metalness)`，与 `PdxMeshShip` 中 `metalness=1-(1-B)^2`、`roughness=1-A` 对应。若美术提供的是已打包 PDX 图，应直接转换而不要二次打包。

## Blender 与安全边界

- 每个 Blender 作业都是 `--factory-startup --background` 的新进程，通过临时目录 junction 加载本仓库源码；不安装扩展、不写用户 Blender 配置。完成后保留作业 JSON、Blender 日志和响应，便于审计。
- `rebuild` 只写 `--out-dir`。从 `gfx` 解析该 `pdxmesh` 的 `meshsettings`，按材质名重建全部节点。存在内容不同的同名 DDS 时默认拒绝；`--allow-ambiguous` 才会明确选择当前优先副本并把所有歧义写入报告。缺失贴图始终阻止完整重建。
- 预览材质保留导出器需要的 `shader` 自定义属性与图像节点路径：Base Color←漫反射 sRGB；Roughness←`1-A`；Metallic←`1-(1-B)^2`；Normal←从 `G,A` 重建 `nx,ny,nz` 后进入切线 Normal Map；Emission←漫反射颜色乘以 `B` 掩码。节点仅是 Blender 近似预览，`R` 阵营掩码/游戏 shader 的全部效果不等价。
- `stage-mod` 先验证所有源文件存在再写入；复制经过验证的导出网格、选定 DDS 和动画，生成与源资产不冲突的新命名定义。默认拒绝覆盖已有输出，只有显式 `--force` 才覆盖。暂存区不是已启用 mod，不代替真实游戏验收。
- 内置候选生成器只做确定性的平面法线、中性非金属高光、平涂漫反射占位。真正的 AI 美术候选应由助手/美术以 PNG 提供，经视觉评审、`pack-*`、`convert`、`inspect-gfx` 后才能进入暂存；当前没有外部生成模型 API，也不应把占位图称为成品美术。

## 真实 Xyston 验收记录（2026-12-20）

样本为 `Kuat Ancient Empire/gfx/models/ships/Xyston`；源 mod 未修改，产物位于被版本控制忽略的 `artifacts/`。

- 盘点：3 个 `pdxmesh`、41 条 `meshsettings`、38 个唯一贴图引用；0 缺失、0 DDS 解析错误、4 张本地未引用 DDS。17 条引用带同名副本标记，去重后 3 个名称确有不同内容：`Hull_Kitbash_Pieces_ISD_SPEC.dds`、`Engine_Exhaust2_SPEC.dds`、`Hull_Kitbash_Trench_ISD_SPEC.dds`。真实重建显式使用 `--allow-ambiguous`，所以这三项是部署前仍需美术/作者决定的警告，而不是已消失的缺陷。
- Blender 5.3.1 隔离导入：40 网格、257,322 顶点、85,774 三角面、40 材质、120 图像节点全部存在、3 骨 rig（`joint4/5/6`）、29 locator；`.asset` 中 4 entity、4 animation、全部 pdxmesh/animation 引用可解析。
- 重建 `kuat_xyston_mesh`：40 个材质全部重建，原生导出 `.mesh`、idle `.anim`、`.blend` 与预览图。独立重新导入得到相同网格数/顶点/面/材质/骨架名/locator 名与零位置漂移，图像无缺失。`preview.png` 可见完整舰体轮廓、表面层次与红色条纹。
- CWTools 预览二进制解析器（`client/webview/pdxMeshParser.ts`，由 CWTools 仓库自身的 ts-node 执行）：重建 `.mesh` 得 40 shapes/submeshes、85,774 triangles、29 locators、3 bones；材质记录可读取。idle：1 sample。closing：源码与导出均为 438 samples、15.01714 fps、3 骨；四元数做 `q≡-q` 归一后最大分量误差 `8.94e-8`，平移误差 `5.00e-16`，缩放误差 `5.96e-8`。导出将恒为 1 的 scale 轨显式写入，因此 `joint6` 通道由 `q` 记作 `qs`，文件从 7,335 增至 9,096 字节；这是归一化差异，数值上无可见漂移。
- 暂存包 `pdxflow_xyston_probe`：新命名定义 1 个 pdxmesh/40 材质映射、1 个 entity/1 animation，38 张解析后的 DDS 与验证过的重建网格全部收入；独立盘点 0 缺失、0 歧义、0 DDS 错误，Blender 再从暂存区导入验证通过。zip 约 55.5 MB。
- 主机测试：`python -m unittest discover -s tests -v`，15 passed。Blender 原基线：`python tools/qualify.py`，release 16/0、animation 56/0。

## 仍需人工/后续验收的边界

1. 真实 Stellaris 启动并启用暂存 mod 后的灯光、自发光、透明、法线方向与 shader 效果；本轮完成的是源码基线、Blender 导入导出/预览、CWTools 解析和独立暂存验证，没有声称已进入游戏或用 CWTools VS Code UI 截图。
2. 上述三组同名不同内容的 DDS 需由作者决定保留哪一份；程序不会擅自删除或覆盖。
3. `PdxMeshShip` 之外 shader 的专用通道语义、生成式艺术质量、蒙皮多材质复杂编辑等未来工作不包含在当前已实测结果中。
4. `io_pdx_mesh` 的导出器仍可能对动画通道/关键帧布局做归一化，因此报告比较语义数值而非要求二进制逐字节一致。