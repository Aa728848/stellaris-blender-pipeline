# 贴图、缺失资源与 shader 流程

所有输出写到新的 `artifacts/<任务>/` 或用户指定目录，源 DDS 只读。命令细节用 `python -m pdxflow <命令> --help` 或 `shader-info` 查证；公式和实测边界见[流水线说明](../../../../docs/pipeline.md)。

## 1. 先盘点，不先补图

```powershell
python -m pdxflow inspect-gfx --gfx <FILE.gfx> --mod-root <MOD_ROOT> --game-root <GAME_ROOT> --out artifacts/inventory/report.json
python -m pdxflow inspect-asset --asset <FILE.asset> --mod-root <MOD_ROOT> --game-root <GAME_ROOT> --out artifacts/inventory/asset.json
python -m pdxflow shader-info --out artifacts/inventory/shaders.json
```

报告重点：`missing`（缺失引用）、歧义/同名不同内容副本、DDS 截断或解析错误、未引用本地图、每个 meshsetting 的 shader。缺失与歧义不得合并成“正常”。有多个同名不同内容时让作者选；只有明确接受并记录理由才可 `--allow-ambiguous`。

## 2. 按来源选择贴图路线

| 用户有什么 | 路线 | 验收与禁止事项 |
| --- | --- | --- |
| 最终手绘 PNG/TGA，且已是 PDX 通道布局 | `textures convert --input art.png --output Out.dds --format dxt5 --report report.json` | `textures inspect --input Out.dds`；宽高自动处理；不要二次重排通道 |
| 标准 RGB 切线法线 + 可选灰度自发光 | `textures pack-normal --input normal.png --emissive mask.png --output Normal.dds` | 输出 PDX 的 G/A 法线与 B 自发光；R 仅复制 G。无自发光时省略 `--emissive` |
| 粗糙度/金属度/阵营掩码、可选高光强度 | `textures pack-specular --roughness rough.png --metalness metal.png --faction-mask mask.png --specular-strength strength.png --output Spec.dds` | R阵营；G=sqrt(s)，默认 s=0.1→G≈81；B=1-sqrt(1-metal)，A=1-roughness。缺省灰图按代码默认处理，不能把 roughness 填到 G |
| 只缺暂时占位，用户接受占位 | `textures candidates --gfx FILE --mod-root MOD --out-dir artifacts/candidates` | 平法线/中性高光/平涂色，只是占位，不写 mod，不得宣传为成品美术 |
| 需要外部模型生成美术候选 | `textures generate` → 评审 → `textures promote`，见下节 | 仅技术 QA 通过只到待审；必须有明确批准才压 DDS，不自动安装 |

若素材是“已经打包好的 PDX 法线/高光”，只能 `convert`。如果外部模型只给通用 metallic-roughness 或标准 RGB 法线，需先转换成对应输入语义再打包，不能换文件名冒充。转换完检查报告格式、尺寸、mip 链完整性与源资产未变。

## 3. 外部生成候选与人工评审

外部提供方由部署者选择，不随项目捆绑模型/权重/API key。协议：命令末尾追加请求 JSON 路径；提供方读请求并只写请求给出的 `output_path` RGBA PNG。命令示例：

```powershell
python -m pdxflow textures generate --gfx <FILE.gfx> --mod-root <MOD_ROOT> --game-root <GAME_ROOT> --out-dir artifacts/gen --prompt-file brief.txt --provider-cmd '"C:/path/provider.exe" --fixed-arg' --width 512 --height 512
```

请求包含 slot、目标 DDS 名、setting、尺寸、提示词、输出路径。normal 请求要求直接输出 PDX RRxG；specular 请求直接输出 PDX RGBA 约定。提供方超时、非零退出、未产出、格式/尺寸不符或近纯色（RGB 最大通道标准差 <0.25）都进 `rejected`，不进评审。

成功生成的候选状态是 `generated_pending_review`。AI 可以展示统计和预览图帮助检查，但不能自行伪造“用户已审美通过”。需要用户或获授权评审者提供记录：

```json
{"schema":1,"decisions":[{"target_name":"Hull.dds","approved":true,"reviewer":"评审者","notes":"具体检查结论"}]}
```

之后 `python -m pdxflow textures promote --generation-report artifacts/gen/generation-report.json --reviews reviews.json --out-dir artifacts/approved`。只晋升明确批准、评审人和 notes 非空、PNG 哈希未变者；结果写到新的 DDS 目录且 `installed=false`。哈希变更/未批准都报告跳过。批准是自述记录，技术检查不能证明艺术质量或游戏内效果。

## 4. Shader 安全门禁

- `PdxMeshShip*`、`PdxMeshStandard*`、plain `PdxMeshAlphaAdditive*`、plain `PdxMeshPortrait*` 在 `shader-info` 中有明确 profile。PBR 的通道/重映射经原版 HLSL 核对；additive/portrait 只是近似混合预览。
- `rebuild` 默认 `strict`。出现未知/未验证 shader 就拒绝，不把船舶语义套过去；向用户报告具体设置名。只有用户明确接受“保留这些材质、不精确预览”才用 `--unsupported-shader-policy keep`，报告 applied/kept/untouched。
- 未列出的 flow、UV 动画、HueShift、dissolve、复杂多层头像等仍是未验证范围。需要这些专用效果时只能说明当前工具限制，不能说已支持。
