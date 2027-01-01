# Android 17 迁移与验收

已完成原版 LineageOS 24.0 x86_64 启动基线，当前阶段迁移品牌、基础配置与首次设置。尚未进入 SystemUI、Settings、Launcher3 或机型移植阶段。

## 上游与目录

| 项目 | 选择 |
| --- | --- |
| A16 参照 | [ArkUI lineage-23.2](https://github.com/ArkUI-Project/android/tree/lineage-23.2)，独立保留 |
| A17 上游 | [LineageOS lineage-24.0，8600a0a3](https://github.com/LineageOS/android/tree/8600a0a3b8ec27d0d4b4cf228bb5ecf4715d1946) |
| AOSP 基准 | [android-17.0.0_r1](https://android.googlesource.com/platform/manifest/+/refs/tags/android-17.0.0_r1) |
| 组织方式参考 | [crDroid 17.0 清单](https://github.com/crdroidandroid/android/blob/17.0/default.xml)，只参考独立片段组织方式 |
| ArkUI 开发分支 | `arkui-17.0`，采用独立清单。上游项目继续跟随各自原始 revision |

`default.xml` 保留 LineageOS 的默认分支、AOSP 标签及逐项目版本例外。上游 GitHub remote 使用相对路径，本地通过 `file://` 初始化时会错误指向磁盘上的目录，因此这里改用绝对 GitHub 地址。依次加载原版 `lineage.xml`、公共下游 `arkui.xml` 和可选 `arkui-extras.xml`。`arkui.xml` 新增 `vendor/arkui`，替换 `vendor/lineage`、`packages/overlays/Lineage` 和 `packages/apps/SetupWizard`。四个下游仓库使用 `arkui-17.0`。可选依赖清单保持为空。`path="android"` 仍为上游构建使用的清单项目。

## 公共配置和首次设置

- [vendor/arkui](https://github.com/ArkUI-Project/android_vendor_arkui/tree/arkui-17.0) 管理品牌、版本、动画生成、默认字体与壁纸、网络验证地址及其他资源覆盖。Lineage 产品和字体仓库只保留构建接入点。
- [SetupWizard](https://github.com/ArkUI-Project/android_packages_apps_SetupWizard/tree/arkui-17.0) 沿用 Kotlin 向导管理器，手机页面使用自有视图和系统 API。测试需确认设置前两个完成标记为 0，设置后均为 1，重启直接进入桌面。连接企业 Wi-Fi、添加 eSIM 和录入生物识别信息留到设置完成后。
- 默认 x86_64 Vanilla 不包含 Google 应用或 MiSans 字库。有授权的 ARM64 产品可在引入移动配置前启用 `WITH_ARKUI_GMS=true` 并单独提供 Android 17 的 `vendor/gapps`。字体和 GMS 的外部依赖条件见 vendor 说明。构建开关测试不能代替相应产品的编译和真机验收。
- 运行 `python3 -B -m unittest discover source-17/vendor/arkui/tests` 以及 `python3 -B -m unittest discover source-17/packages/apps/SetupWizard/tests` 校验构建选项和引导路由。

冻结的是清单仓库的上游提交。各个以分支为 revision 的子项目仍会随时间变化。可重现构建还需要实际同步后的 `repo manifest -r`。

## 仅初始化与验证

在清单仓库的上一级目录执行。当前工作区可先运行 `source ./env.sh`，其他环境需要 Linux、Git、Git LFS、Python 3 和 Android Repo。清单校验需要能读取上游基准提交，请完整克隆清单仓库。

```bash
./android/development/check-manifest.py
./android/development/check-manifest.py --check-refs
./android/development/init.sh
./android/development/check-manifest.py --source ./source-17
(cd source-17 && repo list -a -p | wc -l)
```

`init.sh` 只初始化相邻的 `source-17/`，从本地已提交的 `arkui-17.0` 分支读取清单。首次执行会下载 Repo 工具，不会下载平台项目。清单声明 1247 项，Linux 默认选择 1244 项，另 3 项为 Darwin 的 Clang、Go 和 Rust 工具。`--upstream-only` 单独核对冻结的上游文件。`--check-refs` 联网确认两个上游基准引用和四个下游分支，其他项目需在实际同步时核验。`--source` 核对清单提交、Linux 项目路径和仓库名，不证明检出、构建或开机成功。

## ArkUI 模拟器构建

在包含 ArkUI 工作台的工作区，显式指定版本运行 `./arkui --a17 repo-sync`、`./arkui --a17 run --headless` 和 `./arkui --a17 verify`。独立使用本清单时，在初始化后执行以下步骤。不要在 A16 的源码目录中运行。

```bash
cd source-17
repo sync -c --no-manifest-update --no-tags --no-clone-bundle --force-jobs -j"$(nproc)"
repo manifest -r -o ../arkui-17.0-lock.xml
../android/development/check-manifest.py --source . --lock ../arkui-17.0-lock.xml
unset WORKSPACE WITH_ADB_INSECURE WITH_GMS WITH_ARKUI_GMS WITH_ARKUI_MISANS OUT_DIR_COMMON_BASE
export LINEAGE_BUILDTYPE=UNOFFICIAL OUT_DIR=out
source build/envsetup.sh
breakfast sdk_phone_x86_64 userdebug
m -j"$(nproc)"
```

`--lock` 核对锁定清单是否包含所有选定项目、每个 HEAD 是否同时匹配锁定提交和 Repo 的清单引用，以及工作树是否干净。开发分支上主动修改的内容会导致这项一致性检查失败，工具不会丢弃或覆盖改动。

上游产品为 `lineage_sdk_phone_x86_64-cp2a-userdebug`。需要补齐模拟器包时使用 `m emu_img_zip`。工作台使用 `source-17/out/target/product/emu64x/`、独立的 `ArkUI_A17_x86_64` 和端口 5574。沿用原版 userdebug 调试策略，禁止加载 A16 的 vendor 扩展、out、AVD 或 userdata。以完整镜像冷启动，核对 API 37、x86_64、LineageOS 24.0、ArkUI 版本标记、系统启动属性、SystemUI 和设置。

### ArkUI 首次设置验证 · Vanilla x86_64

本次系统由 `lineage_sdk_phone_x86_64-cp2a-userdebug` 编译，运行 Android 17 / API 37，使用 LineageOS 24.0 基线及 ArkUI 1.0 UNOFFICIAL。对应的下游源码如下。

| Repo 路径 | 验证提交 |
| --- | --- |
| `vendor/arkui` | `7fed75f756f07eb59cc5258366cf61681898b989` |
| `vendor/lineage` | `4c1e1ec660550ed227f79cb03f8561585c585bc3` |
| `packages/overlays/Lineage` | `4fe61daafc7d557ac6088c91a694c81971caa3a6` |
| `packages/apps/SetupWizard` | `378e7119922b2442c64b7452fac00aed18f7338e` |

在新的 AVD 上检查动画播放、壁纸与字体文件摘要、框架与网络覆盖。引导完成前 `device_provisioned` 和 `user_setup_complete` 均为 0。切换到简体中文，连接模拟器 Wi-Fi，打开日期选择器，跳过初始 PIN，切换深浅主题并选择三按钮导航。完成后两个标记均为 1，进入 Launcher3。保留数据冷启动后语言和导航选择仍然有效，设置页显示 ArkUI 版本。未在本轮验证真实 GMS 服务、MiSans、实体机、GSI 或 OTA。

### 历史记录 · 首轮纯上游 x86_64 验证

| 核验项 | 实测结果 |
| --- | --- |
| 源码 | 构建清单 `73c331ad00a6`，1243 个上游工作树的提交与清单引用和快照一致，构建前后均无本地修改 |
| 关键提交 | `vendor/lineage` 为 `6d3409da4a5d`，`frameworks/base` 为 `da3dae73c9fd`，`device/generic/goldfish` 为 `6efd5b01f89f` |
| 全量编译 | `m -j32` 成功，构建 ID 为 `CP2A.260605.016`，系统为 LineageOS 24.0 UNOFFICIAL、Android 17、API 37、x86_64 |
| 首次启动 | Android Emulator 36.3.10.0、KVM、无快照、无窗口，模拟器报告 12076 ms 后启动完成，显示 LineageOS 欢迎页 |
| 运行检查 | `sys.boot_completed=1`，`system_server` 和 SystemUI 正常运行。通过 ADB 分别打开 Settings 首页与 Launcher3 桌面并确认前台 Activity，保留初始设置向导 |
| 增量更新 | 工作台重新构建并以窗口模式冷启动，构建号和启动 ID 均变化。A17 下载目录测试文件和 Android ID 保留，A16 启动 ID 未变 |
| 调试配置 | `ro.debuggable=0`、`ro.adb.secure=1`，无 `ro.arkui.version`，未开启 root 调试 |

以上记录仅覆盖本次模拟器基线。首次启动时间受宿主机、显卡模式和禁用启动动画等因素影响。源码快照、产物摘要、日志与截图保存在构建工作区的 `logs/a17/`。尚未测试实体机、GMS、GSI 或 OTA。

## 迁移顺序

1. **纯上游**。记录平台提交锁、目标与工具版本。完成干净编译、冷启动、解锁、设置和桌面基本操作，保存日志及内存、启动、帧耗时对照。引导失败应先解决上游或构建问题。
2. **公共品牌和基础配置**。从独立 `vendor/arkui` 与 RRO 开始，逐项加入名称、版本、壁纸、默认应用和已获授权的字体。默认停用额外服务，验证缺失可选资源时可启动。
3. **核心功能**。先建立共用设置契约与可回退的接口，再分批处理 SystemUI、Settings 和 Launcher3。动态栏、控制中心、小窗等每项独立提交。跨仓按 [维护职责](MAINTAINERS.md) 联合评审，校验旋转、锁屏、手势冲突、后台耗电及数据兼容。
4. **设备与 GSI**。设备通过专属仓库及独立清单接入。先在参考机验证开机、显示、触控、基带、音频、相机、充电、指纹和休眠。GSI 单列目标，验证不同 vendor 实现，不能用模拟器或单台手机结果替代。
5. **回归与发布**。覆盖清洁安装、保留数据升级、OTA、升级异常后的恢复和核心功能。仅在有对应硬件实测记录后标记为可发布。

## 第一次启用下游仓库时

- 在对应 A17 项目的实际修订上新建 `arkui-17.0`，按功能重做适配。不要整仓合并 23.2，不要提前把所有 LineageOS 仓库改指向 ArkUI。
- 先验证下游分支可拉取。替换项目时在 `arkui.xml` 用 `remove-project` 精确移除原项目并声明同路径替代项。保留 groups、linkfile、copyfile、sync-s、必要的克隆与版本属性。尤其注意 `build/make` 的环境入口链接。
- 额外依赖在 `arkui-extras.xml` 指定不可变 revision 和明确的 `notdefault` 分组，记录来源、授权和摘要。机型代码、专有库及私有配置不进公共清单。未具备发行权的 GMS、字体、模型不能随公开构建分发。
- 同一变更中更新获准项目和实际远端分支校验，保留独立的上游一致性检查。通过 Repo 解析、源码同步、构建和运行回归后再进入下一批。

## 设备候选

| 目标 | 上游设备树核对 | 计划 |
| --- | --- | --- |
| Xiaomi 13 · fuxi | [有 24.0 分支](https://github.com/LineageOS/android_device_xiaomi_fuxi/tree/lineage-24.0) | 首选参考机，仅作为计划 |
| Redmi K60 · mondrian | [有 24.0 分支](https://github.com/LineageOS/android_device_xiaomi_mondrian/tree/lineage-24.0) | 第二批 |
| Redmi K20 Pro · raphael | [有 24.0 分支](https://github.com/LineageOS/android_device_xiaomi_raphael/tree/lineage-24.0) | 第二批 |
| Xiaomi 6 · sagit | [本次未检索到 24.0](https://github.com/LineageOS/android_device_xiaomi_sagit/branches) | 单独维护，不阻塞公共基线 |
| ARM64 GSI | 独立通用系统镜像 | 分开验证 Vanilla 与具备授权的 GMS 变体 |

设备树存在只证明有起点。内核、公共设备树、固件与 vendor 可用性均需重新验证。上述清单不引入任何设备项目。

## Builder 接入约定

保留已有 `arkui-builder` 和 A16 目标。A17 将使用独立目标配置，不直接沿用 23.2 的依赖版本或默认产品名。当前基线阶段不执行 A16 构建器。

- 构建前校验清单、依赖修订与锁定文件，区分项目是否可见、已检出、已构建和已启动四种状态。
- 复用 builder 的 `snapshot()`、`verify_pinned_dependencies()` 和 `release_manifest()`。保存清单自身 SHA、`source-lock.xml`、清单外依赖 SHA 和校验值、源码状态、产品、板级目标、架构、release、variant、Vanilla/GMS、渠道、工具链、时间与产物摘要。构建目录按目标和变体隔离。发布前审核本地差异、路径和隐私信息。
- 默认 `boot_verified=false`。记录测试设备、固件、系统版本、首次启动时间和核心场景通过情况。大版本升级必须记录来源版本、目标版本、OTA 包标识、数据保留结果及恢复验证。没有实测证据不得将构建成功写成实机通过。
