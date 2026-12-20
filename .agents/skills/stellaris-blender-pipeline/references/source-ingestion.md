# 从 OBJ / FBX 制作新资产

> 主入口见 [SKILL.md](../SKILL.md)，完整字段与边界见[源模型导入文档](../../../../docs/source-ingestion.md)。

## 先回答三个事实

1. 源是 OBJ 还是 FBX？OBJ 通常只有几何/UV/材质名，没有骨架动画；内置 source 不自动绑定。但 AI 可以按[AI Blender 制作](ai-authoring.md)自主写脚本制作 rig/权重/动画，导出中间 FBX 后再走这里验收，不能未经验证先承诺质量。
2. 材质是什么、实际名是什么？先 `source probe --input ... --out ...`，读 `scene.meshes[].materials[].name`。不能凭文件名猜源材质名。
3. 贴图是哪类？raw 基础色可转 DDS；标准 RGB 切线法线可重排；roughness/metalness/faction_mask/specular_strength 必须声明为灰度输入。合并 ORM 先拆，不知道法线方向时先问/验证，不能把通用 PBR 图冒充成品 PDX。

## 配方路线

1. 先只读探测：`python -m pdxflow source probe --input <model.obj|model.fbx> --out artifacts/source/probe.json`。记录网格数、材质名、armatures、actions 与 empties。
2. 写新配方 JSON（可参考文档示例）：`prefix` 安全标识；`materials` 将每个实际源材质映射到受支持 shader 与目标名；raw 贴图路径相对配方；`armature/fps/animations` 只对应 probe 中真实对象、实际 Action 名与源帧率。
3. 对已有 FBX 骨架/蒙皮/动作：写 `armature`、`fps`、`animations[].action` 精确名称；可显式提供 frame_start/frame_end。工具传递 Blender 原生导入的数据，不创建 rig、不画权重、不生成动画。
4. Locator：可以是源 FBX Empty（默认保留导出），或配方 `locators` 用 Blender 世界坐标新增静态/绑定已有骨的 locator；不需要 FBX 帮手 Empty 时设 `ignore_source_empties: true`。骨不存在或重名直接报错。
5. 构建：`python -m pdxflow source build --recipe <recipe.json> --out-dir artifacts/source/built [--archive] [--save-blend] [--cwtools-root <root>]`。输出新目录；源文件只读。报告 `source-build-report.json` 含贴图操作、源材质映射、Blender 导出、暂存、独立再导入；可选 CWTools。
6. 交付时区分：暂存 mod 已生成、再导入几何/材质/权重/通道数值通过；不等于真实游戏中的舰船注册、AI、槽位、灯光观感或动画行为通过。

## 必守红线

- shader 默认严格只接受验证 profile；additive/portrait 仅支持 diffuse 且是近似预览。
- 未映射的已有材质名、缺失文件、负 scale、缺 fps、找不到动作/骨、源导入无网格都拒绝；不偷偷使用默认材质覆盖已有材质。
- 生成定义/暂存不等于自动安装；不覆盖源 mod；不宣称任意 FBX 兼容或可跳过游戏内验收。
