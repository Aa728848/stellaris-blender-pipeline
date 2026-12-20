# 安装与首次运行

用户不应该手工抄一长串命令。安装和检查可以由有终端工具的 AI 执行；AI 必须先检查环境，涉及向用户环境安装软件包或改配置时先征得同意，并报告实际版本/结果。

## 运行前需要什么

| 组件 | 用途 | 缺失时表现 |
| --- | --- | --- |
| 仓库源码，建议固定到 Release tag | 包含 `pdxflow` 与 GPL 的 Blender add-on fork 源码 | 无可执行入口 |
| Python 3.13 | 主机 CLI；实测版本，其他版本未列为受支持 | 无法运行模块或 API 不兼容 |
| Pillow、NumPy | PNG/DDS 处理、统计与数组运算 | `doctor` 标出缺失模块 |
| Blender 5.3.1 | 隔离 worker 的原生导入、导出、渲染 | 主机贴图命令可用，`blender`/`render-preview` 不可用 |
| 带 DDS coder 的 ImageMagick | 压缩 DDS/mip 链 | 转换、候选晋升或暂存失败 |
| Stellaris 游戏目录 | 解析 vanilla 贴图/依赖与 CWTools 验收 | 只处理自包含 mod 时部分可用；缺依赖时报告不明 |
| CWTools 工作区，可选 | 仅 `cwtools-check` 调用无界面解析器 | 其他命令可用；验收不可冒充通过 |

## AI 的最短检查路线

在仓库根目录（父仓库内为 `submodules/stellaris-blender-pipeline/`）先执行只读检查：

```powershell
python --version
python -m pip show Pillow numpy
python -m pdxflow doctor
python -m pdxflow --version
```

- `doctor` 输出 Python/依赖/Blender/ImageMagick 与检查结果；缺哪一项就只处理哪一项，不要先让用户抄全部安装教程。
- 安装 Python 依赖的命令是 `python -m pip install -r requirements.txt`；优先用虚拟环境，但在共享或用户环境安装前要同意。
- Blender、ImageMagick、Steam 游戏目录属于外部安装，不由 pip 自动解决。需要定位时先查常见安装位置或询问用户；不要声称安装成功直到再次 `doctor` 通过。
- 可用 `PDXFLOW_BLENDER`、`PDXFLOW_GAME_ROOT` 或逐命令 `--blender`、`--game-root` 指定路径。`PDXFLOW_CWTOOLS_ROOT`/`--cwtools-root` 仅用于验收时覆盖父仓库自动定位。

## 固定发布版本

GitHub Release: https://github.com/Aa728848/stellaris-blender-pipeline/releases 。下载某个 tag 的源码归档解压即可，不需要 npm、VS Code 扩展或 MCP 服务。已经在父仓库中时，从 `submodules/stellaris-blender-pipeline/` 运行；父仓库固定 gitlink 决定集成版本。独立压缩包中 `cwtools-check` 若找不到父仓库，需另设 CWTools 根。

## AI 客户端怎样发现这份 Skill

- 支持项目级 `.agents/skills` 发现的客户端可自动看到 `stellaris-blender-pipeline`。
- 其他客户端需把整个 skill 目录（含 `references/`）复制/安装到其技能位置，或在提示里明确要求先读 `.agents/skills/stellaris-blender-pipeline/SKILL.md`。
- Skill 是工作说明，不会自行安装依赖或授予权限。AI 仍需终端、文件访问和看预览图的能力。
- 用户可以直接说：“使用 stellaris-blender-pipeline skill 检查环境，再只读盘点我给的 gfx，先不要改文件。” AI 按主文件和对应参考执行。

## 运行后自检

- 仓库维护者回归：`python -m unittest discover -s tests -v`；`python tools/qualify.py` 检验 Blender 原基线。普通资产任务无需每次运行全部回归。
- 发布与未验证边界见[流水线说明](../../../../docs/pipeline.md)。
