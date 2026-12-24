# 在 x86-64 软路由上通过 GitHub Actions 编译 LEDE + OpenClash

本仓库在官方 LEDE 的 x86-64 构建流程基础上增加了一个专用工作流：
[`.github/workflows/build-x86-64-openclash.yml`](../.github/workflows/build-x86-64-openclash.yml)。

它在 GitHub 托管的 Ubuntu 24.04 运行器上完成以下工作：

1. 更新并安装 LEDE feeds；
2. 选用 LEDE feeds 自带的 `luci-app-openclash` 与系统 `mihomo` 软件包；
3. 编译 x86-64 generic 的 BIOS 与 UEFI 镜像；
4. 校验软件包清单，并从最终 rootfs 中提取 OpenClash 启动脚本和 Mihomo 可执行文件，检查权限及 x86-64 ELF 格式；
5. 上传构建产物并创建 GitHub Release。

## 软件包来源

上游 LEDE 的 feeds 已集成 OpenClash，并针对系统 Mihomo 做了适配，因此不需要再克隆 OpenClash 源码或自行下载内核：

- `coolsnowwolf/luci` 的 `openwrt-25.12` 分支提供 `luci-app-openclash`（设置工作流时版本为 `0.48.002`）；
- `coolsnowwolf/packages` 的 `master` 分支提供 `mihomo`（设置工作流时版本为 `1.19.35-r5`）；
- 工作流显式启用 `CONFIG_PACKAGE_luci-app-openclash=y` 与 `CONFIG_PACKAGE_mihomo=y`；
- 实际编入的版本会记录在 Release 附件的 `openclash-info.txt` 和软件包清单中。

OpenClash 和 Mihomo 的版本随 LEDE feeds 更新；重新触发工作流即可按当时的 feeds 重新编译。

## 触发构建

向 `fireflyddt/lede` 的 `master` 分支推送本工作流文件会自动触发一次构建。也可以在 GitHub 上手动触发：

1. 打开 [Actions](https://github.com/fireflyddt/lede/actions)；
2. 选择 **Build x86-64 LEDE with OpenClash**；
3. 点击 **Run workflow**，分支选择 `master`，然后确认运行。

首次构建需要准备编译工具链和全部软件包，耗时较长，通常需要数小时。工作流的任务超时设为 360 分钟。

## 获取固件

构建成功后，可在以下两处下载：

- Actions 运行记录页底部的 Artifacts：`lede-x86-64-openclash`（保留 3 天）；
- 仓库 [Releases](https://github.com/fireflyddt/lede/releases)：标签以 `x86-64-openclash-` 开头。

发布页包含：

- `*-squashfs-combined-efi.img.gz`：UEFI 启动镜像；
- `*-squashfs-combined.img.gz`：传统 Legacy BIOS 启动镜像；
- `*-squashfs-rootfs.img.gz`：仅根文件系统；
- 软件包清单、内核、构建配置信息及 `sha256sums`。

## 刷入软路由

OpenClash 已直接编入固件，不需要单独安装。刷机前请备份现有配置，并确认软路由的启动方式（UEFI 或 Legacy BIOS）。

### 从 LuCI 刷入

1. 登录现有 OpenWrt/LEDE 的 LuCI；
2. 进入「系统 → 备份/升级」；
3. 选择对应启动方式的 `*-squashfs-combined-efi.img.gz` 或 `*-squashfs-combined.img.gz`；
4. 首次从其他系统切换时不要勾选保留配置；
5. 刷写并等待设备重启。

### 从裸机或虚拟机刷入

将镜像解压后写入软路由的系统盘（例如 Linux 下使用 `dd`），不要写入数据盘。虚拟机可直接挂载解压后的镜像作为磁盘启动。

默认管理地址是 `http://192.168.1.1`，默认密码是 `password`。首次进入后请立即修改密码。

## 配置 OpenClash

固件内置了以下组件：

- `luci-app-openclash` 服务脚本与 LuCI 页面；
- `mihomo`：系统 Mihomo 内核，安装为 `/usr/libexec/mihomo`，并由软件包提供 `/usr/bin/mihomo` 入口；
- 运行时依赖：`dnsmasq-full`、`kmod-tun`、`kmod-inet-diag`、`kmod-nft-tproxy`、`bash`、`curl`、`ca-bundle`、`ip-full`、`ruby`、`ruby-yaml`、`unzip`、`luci-compat`。

为避免设备在没有任何代理配置时接管网络，OpenClash 服务安装后默认保持停用。配置步骤如下：

1. 登录 LuCI，进入「服务 → OpenClash」；
2. 在配置管理中导入订阅或上传自己的 Clash/Mihomo YAML 配置；
3. 回到运行状态页面，启用 OpenClash 并启动；
4. 按需调整运行模式、DNS、TUN 和防火墙设置。

LEDE 的 OpenClash 已适配系统 Mihomo，正常情况下不需要再通过「版本更新」页面联网下载内核。若后续在页面中主动更新 OpenClash 或内核，则按页面提示操作即可。

## 手动重新触发

在已登录 `gh` 的本机可以执行：

```bash
gh workflow run build-x86-64-openclash.yml \
  --repo fireflyddt/lede --ref master
```

查看构建进度：

```bash
gh run list --repo fireflyddt/lede \
  --workflow build-x86-64-openclash.yml --limit 5
```
