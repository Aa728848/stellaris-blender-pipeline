# 受控基线与验收记录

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

- 本机实际安装到 Blender 用户配置、供人工日常使用；当前验收只在隔离进程中加载源码。
- 全量 shader 与所有动画变体的覆盖；当前仅验证上述真实资产与回归集。
- `.gfx` / `.asset` 生成与所有权、冲突检查和动画状态映射。
- 确定性 DDS 通道打包/压缩/mipmap 生产线，以及缺失贴图候选生成。
- 对话侧任务清单、Blender 自动化桥接、回滚与结构化报告。
- CWTools 预览联调及真正进入游戏的冒烟验收；当前测试只读游戏资源并把导出写到临时目录。