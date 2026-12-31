# Omarchy 的 IBus Rime

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md)

![IBus Rime 预览图](preview.png)

**GitHub 仓库：** `omarchy-ibus-rime`<br>
**插件 ID：** `copy0401.ibus-rime`<br>
**描述：**“移除所有 fcitx5 组件，并用 ibus-rime 替代。”

这是 Omarchy／Hyprland 的 IBus 与 ibus-rime 集成方案，包含显示 Rime 中文／ASCII 状态的 bar widget、GTK3 候选窗口主题，以及输入法环境安装程序。

> 目前尚未提交到 plugins.omarchy.org。本仓库正在为日后上架做准备，尚未创建上架申请。

## 文件结构

```
omarchy-ibus-rime/
├── manifest.json              Omarchy 插件清单（ID copy0401.ibus-rime，
│                              bar widget 入口 → BarWidget.qml）
├── BarWidget.qml              bar widget：按 helper 输出的
│                              {"connected":bool,"mode":str} JSON 行绘制
│                              ㄓ／Ａ／…；左键切换、右键打开 Rime 用户
│                              目录、中键部署
├── ibus_state.py              widget 背后的状态 helper。由一个「leader」
│                              实例连上 IBus daemon 的私有总线，跟踪
│                              Rime InputMode 属性与全局引擎，通过 UNIX
│                              socket 提供 toggle/deploy/query，并监视
│                              colors.toml 重新生成 IBus 主题；其余实例
│                              以 client 身份镜像状态
├── install.sh                 安装／卸载程序：软件包、编译 shim、wrapper、
│                              环境变量、Hyprland 区块、主题 hook、菜单
│                              覆盖；被修改的文件都会备份
├── assets/
│   ├── ibus-low-latency.c     ibus-ui-gtk3 用的 shim：把候选面板 100ms 的
│   │                          debounce 计时器压到
│   │                          PANEL_WAYLAND_DEBOUNCE_MS（5ms）
│   ├── ibus-rime-no-bg.c      ibus-engine-rime 用的 shim：把 ibus-rime
│   │                          硬编码的预编辑／候选颜色换成当前主题的
│   │                          preedit-bg／preedit-fg／candidate-fg 映射
│   ├── ibus-candidate-round.c ibus-ui-gtk3 用的 shim：用 CSS 画出高亮候选
│   │                          的圆角边框、为标签／编号添加 style class、
│   │                          应用 selected-fg 文字颜色，并在主题变更时
│   │                          热重载 gtk.css
│   ├── update-ibus-theme.py   从当前 colors.toml 生成 Omarchy-IBus GTK3
│   │                          主题（浅色＋HSL 反相深色），并写入 shim
│   │                          读取的颜色映射文件
│   └── ibus-rime-ctl.py       安装为 ~/.local/bin/ibus-rime-ctl；向运行中
│                              的 helper 发送 toggle|deploy|query，或整体
│                              重启 IBus 栈
├── i18n/                      widget 字符串：en.json、zh-TW.json、zh-CN.json
├── README.md / README.zh-TW.md / README.zh-CN.md
├── preview.png                上架用截图
├── MARKETPLACE_SUBMISSION.md  日后上架 plugins.omarchy.org 的草稿
├── LICENSE                    MIT
└── .gitignore                 忽略 *.so 与 __pycache__/
```

仓库之外、由 `install.sh` 创建的文件：

```
~/.local/lib/ibus-*.so                              三个编译好的 shim
~/.local/bin/ibus、ibus-setup                       预加载 shim 的 wrapper
~/.local/bin/ibus-rime-ctl                          控制命令
~/.local/share/themes/Omarchy-IBus/                 生成的 GTK3 主题：
│   gtk-3.0/gtk.css（当前生效）、gtk-light.css、gtk-dark.css
│   preedit-bg/fg、candidate-bg/fg/border、selected-*、number-*、mode
~/.config/omarchy/hooks/theme-set.d/50-ibus-theme   切换 Omarchy 主题时重新
│                                                    生成 IBus 主题
~/.config/omarchy/plugins/copy0401.ibus-rime/       启用的插件副本
$XDG_RUNTIME_DIR/copy0401-ibus-rime.sock            helper 控制 socket
```

## 功能

- bar 状态图标：Rime 中文模式显示 **ㄓ**、Rime ASCII 模式显示 **Ａ**；IBus 未运行或 Rime 部署中显示 **…**。
- 左键通过 Rime 自己的 `InputMode` 属性切换，不会改用另一个英文输入法引擎。
- 右键打开 `~/.config/ibus/rime`；中键在运行中的引擎部署 Rime。
- 根据当前 Omarchy 主题生成 GTK3 候选窗口浅色／深色主题。按 `colors.toml` 的 `mode = "light"`／`"dark"`，使用当前调色板生成对应模式的主题，再以 HSL 亮度反相生成另一模式的完整主题；两者分别写入 `gtk-light.css` 与 `gtk-dark.css`，`gtk.css` 会自动切换为符合当前 Omarchy 模式的版本。浅色主题的高亮候选字／编号为白底黑字、黑色 2px 圆角边框，普通候选编号也有黑色边框；深色主题为其反相（黑底白字、白色边框）。未高亮候选项的边框与底色相同，保留对齐宽度但不显示。
- 三个可选的 LD_PRELOAD shim，用于候选窗口计时与候选字／编码区外观。
- 默认使用竖向 Rime 候选列表；设置 `RIME_VERTICAL=0` 可改为横向。
- widget 字符串支持英文、繁体中文和简体中文。

## 需求与依赖

目标环境：Arch Linux 上的 Omarchy 4.5／4.6+、Hyprland、uwsm、Quickshell 与 `omarchy` CLI。实际测试系统为 Omarchy 4.6.3。

运行时必需项：

- `ibus`、`ibus-rime`、`librime` 和 `librime-data`。
- 系统 `/usr/bin/python3` 与 PyGObject（`gi`），供 bar 状态 helper 和主题生成器使用。
- GTK3 与 Pango 运行时库。

编译 shim 的必需项：

- C 编译器（`cc`）、`pkg-config`（Arch 上为 `pkgconf`）、GTK3 开发文件和 Pango 开发文件。

可选项：

- `jq`：将 IBus 托盘图标加入 Omarchy `shell.json` 的隐藏列表。
- `pkexec`：让安装程序在不以 root 运行整个安装流程的情况下写入 `/etc/environment.d/99-ibus.conf`。无论是否有 `pkexec`，都会写入用户会话的环境设置。

安装程序可通过 `omarchy pkg add` 安装 IBus／Rime 软件包；没有 Omarchy CLI 时则使用 `pacman`。默认会移除列出的 fcitx5 软件包；使用 `--keep-fcitx5` 可保留。运行前请先检查 `install.sh`：它会先要求确认，随后修改输入法环境与 Hyprland 设置、创建带时间戳的备份，并重启 IBus。`--yes` 只会跳过安装程序的确认提示。

## 安装

从 GitHub 仓库安装：

```bash
omarchy plugin add https://github.com/copy0401/omarchy-ibus-rime.git --enable
cd ~/.config/omarchy/plugins/copy0401.ibus-rime
./install.sh
```

或自行克隆后安装：

```bash
git clone https://github.com/copy0401/omarchy-ibus-rime.git
cd omarchy-ibus-rime
./install.sh
```

常用选项：

```bash
./install.sh --no-packages        # 不安装／移除软件包；仍会编译并配置环境
./install.sh --keep-fcitx5        # 保留已安装的 fcitx5 软件包
./install.sh --yes                # 接受上述更改，不显示交互确认
RIME_VERTICAL=0 ./install.sh      # 使用横向 Rime 候选列表
./install.sh --uninstall          # 移除集成；保留 IBus 软件包与 Rime 用户数据
./install.sh --uninstall --purge-packages
```

`--no-packages` 并非“只编译”：它仍会写入设置、安装 widget 与 wrapper，并重启 IBus。若只想编译 shim，请使用[编译 shim](#编译-shim)中的命令。若从旧版 `cc.ibus-rime` ID 升级，安装程序会替换其受管理设置，并在启用新插件后移除旧的 shell 插件。

## 编译 shim

widget 使用 QML，不需要编译；helper 使用 Python。`install.sh` 会自动编译以下三个 C shim：

```bash
mkdir -p ~/.local/lib
cc -shared -fPIC -O2 -Wall -Wextra \
  -o ~/.local/lib/ibus-low-latency.so assets/ibus-low-latency.c -ldl
cc -shared -fPIC -O2 -Wall -Wextra \
  -o ~/.local/lib/ibus-rime-no-bg.so assets/ibus-rime-no-bg.c -ldl
cc -shared -fPIC -O2 -Wall -Wextra \
  -o ~/.local/lib/ibus-candidate-round.so assets/ibus-candidate-round.c \
  $(pkg-config --cflags --libs gtk+-3.0 pango)
```

安装程序会创建 `~/.local/bin/ibus`，在执行 `/usr/bin/ibus` 前加载这些 shim。低延迟 shim 会把 IBus GTK3 的 Wayland 面板计时器从 **100ms** 降至 **5ms**，优先追求最快响应。代价是组字立即清空时可能显示中间状态并造成候选窗口闪动。若更重视稳定，可将 `assets/ibus-low-latency.c` 中的 `PANEL_WAYLAND_DEBOUNCE_MS` 改回 `100`。

## 使用方式

- **ㄓ** 表示 Rime 中文模式；**Ａ** 表示 Rime ASCII 模式；**…** 表示 IBus 未运行或 Rime 正在部署。
- **左键**点击 widget，在 Rime 内切换中文／ASCII 模式。全局 IBus 引擎会保持为 `rime`。
- **右键**打开 Rime 用户目录。
- **中键**在运行中的引擎部署并重新加载 Rime。
- **Super+I** 也可切换 Rime 中文／ASCII 模式。
- **Super+Shift+I** 重新启动整个 IBus 堆栈（daemon、候选面板与 Rime 引擎）。这是当其他原因导致无法输入（IBus 异常、引擎崩溃、软件包更新出错）时的手动逃生门；切换主题已不再需要它，因为 shim 会热重载候选主题。
- 选择 **设置 → 键盘 → 输入法** 可打开 `ibus-setup`。

安装程序会配置登录时通过 `ibus start --type wayland` 启动 IBus、写入 IBus 环境变量、默认启用竖向候选列表、生成 GTK3 主题，并在 Hyprland 设置中加入受管理的配置区块。环境变量可能需要注销再登录才能完全生效。

## 安装程序会修改的项目

安装程序会为修改过的文件创建 `.bak.<timestamp>` 备份。主要位置如下：

- `~/.config/omarchy/plugins/copy0401.ibus-rime/` 和 Omarchy shell 插件／bar 设置。
- `~/.local/lib/ibus-*.so`、`~/.local/bin/ibus`、`~/.local/bin/ibus-setup` 和 `~/.local/bin/ibus-rime-ctl`。
- Hyprland autostart、窗口规则、`Super+I` 绑定，以及 uwsm 输入法环境设置。
- 权限允许时写入 `/etc/environment.d/99-ibus.conf`；若无法写入，安装程序会警告，但仍保留用户会话设置。
- `~/.local/share/themes/Omarchy-IBus/`（`gtk-light.css`、`gtk-dark.css`、当前生效的 `gtk.css` 与 shim 颜色映射）以及主题切换 hook。切换主题时 hook 会读取 `~/.local/state/omarchy/current/theme/colors.toml`，重新生成浅色／深色两套主题，并按其中的 `mode` 启用对应版本。candidate-round shim 会监视 `gtk.css` 并热重载，因此切换主题**不会重启 IBus**，也不会中断正在进行的输入。bar helper 也会监视当前主题的 `colors.toml` 并及时重生成 CSS，但不会重启 IBus。旧 hook 备份会移到 `~/.config/omarchy/hooks/.backups/`，因为 Omarchy 会在每次切换主题时执行 `theme-set.d` 内的所有文件，残留的备份可能反而重启 IBus。
- `~/.config/ibus/rime/ibus_rime.custom.yaml`，用于设置竖向候选列表。

安装程序不会移除 `~/.config/ibus/rime/` 或用户词库。默认会移除 fcitx5 软件包，但保留 `librime` 和 `librime-data`。

## 验证

```bash
omarchy plugin validate ~/.config/omarchy/plugins/copy0401.ibus-rime
qmllint -I "$OMARCHY_PATH/shell" ~/.config/omarchy/plugins/copy0401.ibus-rime/*.qml
omarchy-shell shell rescanPlugins
omarchy plugin list --json
```

确认 IBus 堆栈与 shim 已加载：

```bash
ibus engine
pgrep -a -f 'ibus-ui-gtk3|ibus-engine-rime|ibus-daemon'
grep -o ibus-low-latency.so /proc/$(pgrep -x ibus-ui-gtk3)/maps
```

## 移除

在已安装的插件目录中运行：

```bash
cd ~/.config/omarchy/plugins/copy0401.ibus-rime
./install.sh --uninstall
```

这会移除插件集成、wrapper、shim、生成的主题和受管理的设置；保留 IBus／Rime 软件包及 `~/.config/ibus/rime/` 用户数据。若也要移除 `ibus` 和 `ibus-rime` 软件包，请使用 `./install.sh --uninstall --purge-packages`。purge 选项不会移除 `librime` 或 `librime-data`。

若要保留软件包、只从 Omarchy shell 移除 widget，请运行：

```bash
omarchy plugin remove copy0401.ibus-rime
```

## 许可证

MIT，详见 [LICENSE](LICENSE)。
