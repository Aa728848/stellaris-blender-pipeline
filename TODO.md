# TODO

## 遗留问题

- [x] `box_emitter_x/y/z` 轴向已核对并修正：反编译 `BoxEmitter` 采样三路零中心对称变化量，CWTools `initialPosition` 映射为 `x` → 世界 Z、`y` → Y、`z` → X。对称分布下单轴正负号不改变结果，旧实现的 X/Z 分配已改；主机回归覆盖三轴跨度、方差与对称性。
- [x] `force.direction` / `force.position` 已复核并修正：资产 `(x,y,z)` → 世界 `(z,y,-x)`，再绕世界 +Y 右手应用 `force.yaw`（位置与方向都转）。与反编译调用链/CWTools `assetVectorToWorld`、`rotateYawVector` 对齐；解析一次完成，模拟器标量/numpy 路径都吃世界向量，回归覆盖 CWTools `+X,yaw=90 → −X` 样例与轴向加速。
- [x] `rotation_speed` 三轴语义已核对并修正：pitch 绕引擎/世界 +X（Blender +X），yaw 绕引擎/世界 +Y（Blender +Z，旧实现误为 Blender +Y），roll 与基础 `rotation_speed` 是绕面片法线的面内自转。标量/numpy 预览共用 `pdx_particles/coordinates.py` 的同一实现，回归比较随机增量逐项一致。
- [x] 导出路径已复查：原生 `.mesh/.anim` 仍由 `SPACE_MATRIX`/`swap_coord_space` 处理，Blender `(x,-z,y)` 写入模型二进制 `(Gx,Gy,-Gz)`，再导入可逆；`tools/qualify.py` release 16/16、animation 56/56 通过。`game_to_blender` 只用于粒子预览，仓库没有独立的粒子导出器，因此不改原生导出映射。

### 复核口径与边界

静态一手材料来自 `anti_stellaris` 的 Stellaris 4.6 dump（`BoxEmitter`、盒变化量采样回调、`SpawnParticles`/`FetchEmitterData` 调用链）和 CWTools `client/webview/particleSimulation.ts`。自动验证是主机 `tests/test_particles.py`（全套 33 tests）与真实 Blender `tools/qualify.py`；**没有重新启动游戏做实机观感或动画 A-B 标定**，结论是可复现的静态逆向 + 自动回归，不声称任意资产在游戏内逐帧一致。详细坐标契约写入 `使用注意事项.md` 与 v0.3.3 CHANGELOG。

## 待修 / 待做

- [x] mod 模型导入时纹理加载失败（mod mesh 引用原版贴图）：已修——贴图索引改为 mesh 自身根 + 偏好设置里配置的游戏目录 / 额外目录多根搜索，本根同名优先。待实机导入一个 mod 模型确认不再粉红。
- [x] 设置面板加加载路径管理：已做——Settings 面板新增「加载路径」区，只读显示游戏目录与各额外目录，附「打开偏好设置」按钮。待实机看一眼显示。
- [x] 偏好设置按根隐藏资产列表条目（替代「仅 mod」勾选）：已做——游戏目录与每个额外目录都有隐藏开关，隐藏的根仍参与索引与贴图解析，只是条目不进列表；面板上的「仅 mod」勾选已删。待实机切换开关确认列表变化。
- [x] 发射器诊断列表可折叠：已做——默认收起成一行摘要（含发射器总数），点开才展开。
- [x] 参考球已删除：游戏里粒子挂点自带整体缩放，固定参照球无参考价值。
