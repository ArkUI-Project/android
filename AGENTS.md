# ArkUI Android 17 开发约定

## 当前范围

本仓库以 LineageOS `lineage-24.0` 为上游，ArkUI 分支为 `arkui-17.0`。当前只维护 Android 17 的清单结构、校验工具和开发文档。不要导入 Android 16 的功能、模型、字体、私有依赖或设备补丁。保留 23.2 历史，不向旧分支合入新上游，不重写旧提交。

## 清单和代码边界

- `default.xml` 保留上游项目及默认版本。`snippets/lineage.xml` 与所选上游提交保持一致。公共 ArkUI 仓库和替换规则只放在 `snippets/arkui.xml`，可选依赖只放在 `snippets/arkui-extras.xml`。禁止声明尚不能拉取的分支。
- 每个新 fork 从对应 A17 上游修订建立。更新上游时核对项目分组、链接、复制规则、依赖许可证及版权声明。上游基线和功能移植分开提交。
- **所有机型专属适配仅限独立的 device、vendor 或 kernel 等机型仓库**，通过独立设备清单接入。禁止放进公共主分支、公共 vendor、Framework、脚本或随公共清单分发的补丁。
- 共享品牌、字体和默认配置优先由独立 `vendor/arkui`、Overlay 或 RRO 提供。设置集中在独立模块。仅将不可替代的系统接入点留在 Framework、SystemUI 或 Launcher。保持低耦合，避免主线程 I/O、额外常驻监听和重复渲染。注释解释约束与取舍。
- 依次完成基础构建与启动、品牌和基础配置、核心功能、机型、完整回归。每个功能可单独回退，跨仓提交应共同评审、构建、验证，记录所有关联 SHA。细则见 [PORTING.md](docs/PORTING.md)。

## 变更与发布

- 清单变更先执行 `./development/check-manifest.py`，在隔离目录测试 Repo 解析。提交后验证实际清单。功能改动还要做对应构建和运行回归。遵守项目与第三方许可证，保留署名、SPDX、修改记录及再分发要求。
- 测试通过并检查暂存差异后可直接本地提交。标题用 `type(模块): 英文祈使句`，例如 `feat(SystemUI): add new settings`。只提交本次任务改动。**没有用户针对本次推送的明确要求，不得 push**，包括批量脚本。禁止擅自强推。
- 正式发布须有可追溯的 manifest 锁、目标配置、构建产物摘要和对应设备的启动及核心场景验证。大版本升级另做 OTA 和保留数据验证。按产品分别检查 Vanilla、GMS 的授权与实测结果。
