# Omarchy 的 IBus Rime（精簡版）

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md)

**GitHub 儲存庫：** `omarchy-ibus-rime`（`dev` 分支）<br>
**插件 ID：** `copy0401.ibus-rime`

Omarchy／Hyprland 的 IBus + ibus-rime 整合：Rime 中文／ASCII 狀態的 bar widget、
輸入法環境安裝程式。**不含**候選視窗主題——候選視窗使用 GTK 預設外觀。另含一個
可選的低延遲 shim（`ibus-low-latency`）：把 IBus GTK3 Wayland 候選面板的
100ms debounce 壓到 5ms，讓候選視窗在按下第一個鍵後立刻出現；若曾看到中間狀態
閃動，把 `~/.local/bin/ibus` 裡的 preload 拿掉即可。無論有無 shim，中文輸入
完全不受影響。

> `dev` 分支為精簡版；`main` 分支保留完整主題與 shim 功能。

## 檔案結構

```
omarchy-ibus-rime/
├── manifest.json            Omarchy 插件清單（bar widget 進入點 → BarWidget.qml）
├── BarWidget.qml            bar widget：ㄓ／Ａ／…，左鍵切換、右鍵開使用者目錄、
│                            中鍵部署
├── ibus_state.py            狀態 helper：leader 連 IBus 私人匯流排，追蹤 Rime
│                            InputMode，UNIX socket 提供 toggle/deploy/query；
│                            其餘實例為 client 鏡射
├── install.sh               安裝／移除：套件、wrapper、環境變數、Hyprland 區塊、
│                            選單覆寫；修改過的檔案會備份
├── assets/
│   ├── ibus-rime-ctl.py     安裝為 ~/.local/bin/ibus-rime-ctl；對 helper 下
│   │                        toggle|deploy|query，或重啟 IBus 堆疊
│   └── ibus-low-latency.c   可選 LD_PRELOAD shim，編譯到 ~/.local/lib 並由
│                            ~/.local/bin/ibus 預載：把候選面板 100ms 的
│                            debounce 計時器（ui/gtk3/candidatepanel.vala）
│                            壓到 5ms
├── i18n/                    widget 字串：en.json、zh-TW.json、zh-CN.json
├── README.md / README.zh-TW.md / README.zh-CN.md
├── preview.png              上架用截圖
├── MARKETPLACE_SUBMISSION.md
├── LICENSE                  MIT
└── .gitignore
```

`install.sh` 建立的檔案：

```
~/.local/bin/ibus-rime-ctl                          控制指令
~/.local/bin/ibus                                   預載低延遲 shim 的 wrapper
~/.local/bin/ibus-setup                             強制用系統 python 的 wrapper
~/.local/lib/ibus-low-latency.so                    編譯後的低延遲 shim
~/.config/omarchy/plugins/copy0401.ibus-rime/       啟用的插件副本
$XDG_RUNTIME_DIR/copy0401-ibus-rime.sock            helper 控制 socket
```

## 功能

- bar 狀態圖示：**ㄓ** 中文模式、**Ａ** ASCII 模式、**…** IBus 未執行或部署中。
- 左鍵透過 Rime 的 `InputMode` 屬性切換中文／ASCII，不換引擎。
- 右鍵開啟 `~/.config/ibus/rime`；中鍵部署 Rime。
- **Super+I** 切換中文／ASCII；**Super+Shift+I** 重啟 IBus 堆疊。
- 預設直向候選清單（`RIME_VERTICAL=0` 改橫向）。
- widget 字串支援英文、繁體中文、簡體中文。

## 需求

- Omarchy 4.5／4.6+（Hyprland、uwsm、Quickshell、`omarchy` CLI）。
- `ibus`、`ibus-rime`、`librime`、`librime-data`（安裝程式可代裝）。
- 系統 `/usr/bin/python3` 與 PyGObject（`gi`）。
- 重建低延遲 shim 需要 `cc`（僅 `-ldl`，不需要 GTK 開發檔）。

## 安裝

```bash
omarchy plugin add https://github.com/copy0401/omarchy-ibus-rime.git --enable
cd ~/.config/omarchy/plugins/copy0401.ibus-rime
./install.sh
```

常用選項：

```bash
./install.sh --no-packages        # 跳過套件安裝／移除
./install.sh --keep-fcitx5        # 保留 fcitx5
./install.sh --yes                # 免互動確認
RIME_VERTICAL=0 ./install.sh      # 橫向候選
./install.sh --uninstall          # 移除整合（保留套件與 Rime 使用者資料）
./install.sh --uninstall --purge-packages
```

## 安裝程式會修改的項目

- `~/.config/omarchy/plugins/copy0401.ibus-rime/` 與 Omarchy shell 插件設定。
- `~/.local/bin/ibus`（預載 shim 的 wrapper）、`ibus-setup`、`ibus-rime-ctl`。
- Hyprland autostart、視窗規則、`Super+I` 綁定。
- `~/.config/ibus/rime/ibus_rime.custom.yaml`（直向候選）。
- **移除** `/etc/environment.d/99-ibus.conf` 與 `~/.config/uwsm/env.d/` 裡的 `GTK_IM_MODULE`／`QT_IM_MODULE`／`XMODIFIERS`／`SDL_IM_MODULE`／`GLFW_IM_MODULE`／`INPUT_METHOD`（舊版安裝程式寫入的）：Wayland 模式的 IBus 不需要這些變數。GTK／Qt 應用走原生 Wayland `text-input` 協定，Hyprland 再透過 `input-method-v2` 協定轉送給 IBus。設這些變數反而會把應用推回舊式 IM module 路徑。

移除時會一併清掉舊版（`main` 分支）安裝留下的 shim（`~/.local/lib/ibus-*.so`）、
主題（`~/.local/share/themes/Omarchy-IBus/`）與主題 hook，並 reset 相關 gsettings。
不會移除 `~/.config/ibus/rime/` 使用者資料；預設移除 fcitx5 套件，但保留 `librime`。

## 移除

```bash
cd ~/.config/omarchy/plugins/copy0401.ibus-rime
./install.sh --uninstall
```

## 授權條款

MIT，詳見 [LICENSE](LICENSE)。
