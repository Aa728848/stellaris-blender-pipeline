<div align="center">

# 验收基线

**先固定环境与范围，再谈测试通过。**

Phase 1 Blender 回归记录 · release / animation

[![Home](https://img.shields.io/badge/home-stellaris--blender--pipeline-E0A84B.svg)](../readme.md)
[![pdxflow](https://img.shields.io/badge/read-pdxflow%20pipeline-57B8A8.svg)](pipeline.md)
[![Add-on](https://img.shields.io/badge/read-Blender%20add--on%20guide-E0A84B.svg)](blender-addon.md)

</div>

> 本页记录插件原始回归基线，不等于全部游戏内验收，也不包含后续 pdxflow 硬化测试的完整结果；后者见[流水线实测证据](pipeline.md)。

## 本页导读

| 章节 | 内容 |
| --- | --- |
| 基线来源 | 上游版本、本地初始提交与许可 |
| Phase 1：本机 Blender 资格验收 | 环境、运行入口、实测结果 |
| 仍未完成 | 不计入通过范围的事项 |

## 基线来源

- 本仓库从 [`Axis-qc/io_pdx_mesh_for_blender`](https://github.com/Axis-qc/io_pdx_mesh_for_blender) 建立，本地初始提交固定为 `a8ebefb6139fd8ca4b9a807f2d883744f6784ea5`。
- 上游来源为 `ross-g/io_pdx_mesh` 0.91；本分支沿用 GPL-3.0-or-later，见仓库根目录 `license.txt`。
- 原始远端保留为 `axis-qc`；在建立自己的远端之前不自动推送。

## Phase 1：本机 Blender 资格验收

环境：Windows；Steam 版 Blender 5.3.1（2026-12-08 build）；Stellaris 安装于 `D:/Steam/steamapps/common/Stellaris`。

运行：

```powershell
python tools/qualify.py
```

可用 `--blender`、`--game`、`--suites release animation` 覆盖默认路径和套件；也可设 `IO_PDX_BLENDER`、`IO_PDX_TEST_GAME`。脚本不安装扩展、不写用户配置，使用 `--factory-startup` 和临时模块目录，完整日志保存在其打印的临时目录中。

### 当前实测结果

| 套件 | 结果 | 主要覆盖 |
| --- | --- | --- |
| `release` | 16 passed / 0 failed | 清场范围、失败回滚、数据块不增长、改帧率后的动画时长、重名骨与挂点往返、重复注册、更新器容错 |
| `animation` | 56 passed / 0 failed | 真实 Stellaris 资源索引、网格骨架与动画导入、重定时不变性、UI 加载/切换清理、动画列表、骨架复用、重名骨挂点 |

两项合跑：`python tools/qualify.py`，退出码 0。

验收脚本的唯一前置修正是：`test/check_animation.py` 在 `--factory-startup` 下启用插件后，把测试游戏目录写入插件偏好的 `vanilla_root`。否则界面测试会读取空目录并全部取消；这是测试环境配置缺失，不是核心导入导出失败。插件业务代码在本轮没有修改。

## 仍未完成 / 不计入本次通过范围

以上是 Phase 1 时的原始范围。其后的 `pdxflow` 工作已补齐确定性 DDS 转换/通道打包/mip 链、占位候选、材质重建与预览、原生导出、定义生成、独立暂存、CWTools 二进制解析验收和 AI Skill；实现、安全边界、真实 Xyston 实测数值及剩余人工游戏验收见 [pdxflow 流水线](pipeline.md)。

仍未做：把扩展安装到用户 Blender 配置；未做真实 Stellaris 启动测试或 CWTools VS Code UI 截图验收，不能把 headless 解析说成实机通过。
