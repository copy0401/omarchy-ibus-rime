# Omarchy 的 IBus Rime

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md)

![IBus Rime 预览图](preview.png)

**GitHub 仓库：** `omarchy-ibus-rime`<br>
**插件 ID：** `copy0401.ibus-rime`<br>
**描述：**“移除所有 fcitx5 组件，并用 ibus-rime 替代。”

这是 Omarchy／Hyprland 的 IBus 与 ibus-rime 集成方案，包含显示 Rime 中文／ASCII 状态的 bar widget、GTK3 候选窗口主题，以及输入法环境安装程序。

> 目前尚未提交到 plugins.omarchy.org。本仓库正在为日后上架做准备，尚未创建上架申请。

## 功能

- bar 状态图标：Rime 中文模式显示 **ㄓ**、Rime ASCII 模式显示 **Ａ**；IBus 未运行或 Rime 部署中显示 **…**。
- 左键通过 Rime 自己的 `InputMode` 属性切换，不会改用另一个英文输入法引擎。
- 右键打开 `~/.config/ibus/rime`；中键在运行中的引擎部署 Rime。
- 根据当前 Omarchy 主题生成 GTK3 候选窗口主题。卡片、文字、边框、按钮与选中候选字高亮都取自当前主题的 `colors.toml`；高亮候选字和编号文字固定为白色，并按需加深 accent 衍生的高亮底色，确保 WCAG 对比度至少 4.5:1。每个候选字标签都带相同的 1px 圆角边框，因此高亮项不会改变大小；未高亮的边框使用卡片色，视觉上不可见但保留边框宽度。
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
- `~/.local/share/themes/Omarchy-IBus/` 和主題切換 hook。換主題時 hook 會重生 GTK3 主題。candidate-round shim 會監看 CSS 檔並熱重載，因此切換主題**不會重啟 IBus**，也不會中斷正在進行的輸入。bar helper 也會監看目前主題的 `colors.toml` 並即時重生 CSS，但不會重啟 IBus。舊的 hook 備份會移到 `~/.config/omarchy/hooks/.backups/`，因為 Omarchy 會在每次換主題時執行 `theme-set.d` 內的所有檔案，殘留的備份可能反而重啟 IBus。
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
