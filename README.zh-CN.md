# Omarchy 的 IBus Rime（精简版）

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md)

**GitHub 仓库：** `omarchy-ibus-rime`（`dev` 分支）<br>
**插件 ID：** `copy0401.ibus-rime`

Omarchy／Hyprland 的 IBus + ibus-rime 集成：Rime 中文／ASCII 状态的 bar widget、
输入法环境安装程序。**不包含**候选窗口主题——候选窗口使用 GTK 默认外观。另含一个
可选的低延迟 shim（`ibus-low-latency`）：把 IBus GTK3 Wayland 候选面板的
100ms debounce 压到 5ms，让候选窗口在按下第一个键后立刻出现；若曾看到中间状态
闪动，把 `~/.local/bin/ibus` 里的 preload 去掉即可。无论有无 shim，中文输入
完全不受影响。

> `dev` 分支为精简版；`main` 分支保留完整主题与 shim 功能。

## 文件结构

```
omarchy-ibus-rime/
├── manifest.json            Omarchy 插件清单（bar widget 入口 → BarWidget.qml）
├── BarWidget.qml            bar widget：ㄓ／Ａ／…，左键切换、右键打开用户目录、
│                            中键部署
├── ibus_state.py            状态 helper：leader 连接 IBus 私有总线，跟踪 Rime
│                            InputMode，UNIX socket 提供 toggle/deploy/query；
│                            其余实例为 client 镜像
├── install.sh               安装／卸载：软件包、wrapper、环境变量、Hyprland
│                            区块、菜单覆盖；被修改的文件会备份
├── assets/
│   ├── ibus-rime-ctl.py     安装为 ~/.local/bin/ibus-rime-ctl；向 helper 发送
│   │                        toggle|deploy|query，或重启 IBus 栈
│   └── ibus-low-latency.c   可选 LD_PRELOAD shim，编译到 ~/.local/lib 并由
│                            ~/.local/bin/ibus 预加载：把候选面板 100ms 的
│                            debounce 计时器（ui/gtk3/candidatepanel.vala）
│                            压到 5ms
├── i18n/                    widget 字符串：en.json、zh-TW.json、zh-CN.json
├── README.md / README.zh-TW.md / README.zh-CN.md
├── preview.png              上架用截图
├── MARKETPLACE_SUBMISSION.md
├── LICENSE                  MIT
└── .gitignore
```

`install.sh` 创建的文件：

```
~/.local/bin/ibus-rime-ctl                          控制命令
~/.local/bin/ibus                                   预加载低延迟 shim 的 wrapper
~/.local/bin/ibus-setup                             强制使用系统 python 的 wrapper
~/.local/lib/ibus-low-latency.so                    编译好的低延迟 shim
~/.config/omarchy/plugins/copy0401.ibus-rime/       启用的插件副本
$XDG_RUNTIME_DIR/copy0401-ibus-rime.sock            helper 控制 socket
```

## 功能

- bar 状态图标：**ㄓ** 中文模式、**Ａ** ASCII 模式、**…** IBus 未运行或部署中。
- 左键通过 Rime 的 `InputMode` 属性切换中文／ASCII，不更换引擎。
- 右键打开 `~/.config/ibus/rime`；中键部署 Rime。
- **Super+I** 切换中文／ASCII；**Super+Shift+I** 重启 IBus 栈。
- 默认竖向候选列表（`RIME_VERTICAL=0` 改横向）。
- widget 字符串支持英文、繁体中文、简体中文。

## 需求

- Omarchy 4.5／4.6+（Hyprland、uwsm、Quickshell、`omarchy` CLI）。
- `ibus`、`ibus-rime`、`librime`、`librime-data`（安装程序可代装）。
- 系统 `/usr/bin/python3` 与 PyGObject（`gi`）。
- 重建低延迟 shim 需要 `cc`（仅 `-ldl`，不需要 GTK 开发文件）。

## 安装

```bash
omarchy plugin add https://github.com/copy0401/omarchy-ibus-rime.git --enable
cd ~/.config/omarchy/plugins/copy0401.ibus-rime
./install.sh
```

常用选项：

```bash
./install.sh --no-packages        # 跳过软件包安装／移除
./install.sh --keep-fcitx5        # 保留 fcitx5
./install.sh --yes                # 免交互确认
RIME_VERTICAL=0 ./install.sh      # 横向候选
./install.sh --uninstall          # 移除集成（保留软件包与 Rime 用户数据）
./install.sh --uninstall --purge-packages
```

## 安装程序会修改的项目

- `~/.config/omarchy/plugins/copy0401.ibus-rime/` 与 Omarchy shell 插件设置。
- `~/.local/bin/ibus`（预加载 shim 的 wrapper）、`ibus-setup`、`ibus-rime-ctl`。
- Hyprland autostart、窗口规则、`Super+I` 绑定。
- `~/.config/ibus/rime/ibus_rime.custom.yaml`（竖向候选）。
- **移除** `/etc/environment.d/99-ibus.conf` 与 `~/.config/uwsm/env.d/` 里的 `GTK_IM_MODULE`／`QT_IM_MODULE`／`XMODIFIERS`／`SDL_IM_MODULE`／`GLFW_IM_MODULE`／`INPUT_METHOD`（旧版安装程序写入的）：Wayland 模式的 IBus 不需要这些变量。GTK／Qt 应用走原生 Wayland `text-input` 协议，Hyprland 再通过 `input-method-v2` 协议转发给 IBus。设置这些变量反而会把应用推回旧式 IM module 路径。

卸载时会一并清理旧版（`main` 分支）安装留下的 shim（`~/.local/lib/ibus-*.so`）、
主题（`~/.local/share/themes/Omarchy-IBus/`）与主题 hook，并重置相关 gsettings。
不会移除 `~/.config/ibus/rime/` 用户数据；默认移除 fcitx5 软件包，但保留 `librime`。

## 移除

```bash
cd ~/.config/omarchy/plugins/copy0401.ibus-rime
./install.sh --uninstall
```

## 许可证

MIT，详见 [LICENSE](LICENSE)。
