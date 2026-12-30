# Omarchy 的 IBus Rime

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md)

![IBus Rime 預覽圖](preview.png)

**GitHub 儲存庫：** `omarchy-ibus-rime`<br>
**插件 ID：** `copy0401.ibus-rime`<br>
**描述：**「移除所有 fcitx5 元件，並以 ibus-rime 取代。」

這是 Omarchy／Hyprland 的 IBus 與 ibus-rime 整合方案，包含顯示 Rime 中文／ASCII 狀態的 bar widget、GTK3 候選視窗主題，以及輸入法環境安裝程式。

> 目前尚未提交至 plugins.omarchy.org。本儲存庫正在為日後上架做準備，尚未建立上架申請。

## 功能

- bar 狀態圖示：Rime 中文模式顯示 **ㄓ**、Rime ASCII 模式顯示 **Ａ**；IBus 未執行或 Rime 部署中顯示 **…**。
- 左鍵透過 Rime 自己的 `InputMode` 屬性切換，不會改用另一個英文輸入法引擎。
- 右鍵開啟 `~/.config/ibus/rime`；中鍵在執行中的引擎部署 Rime。
- 根據目前 Omarchy 主題產生 GTK3 候選視窗淡色／深色主題。依 `colors.toml` 的 `mode = "light"`／`"dark"`，使用目前調色盤產生對應模式的主題，再以 HSL 亮度反相產生另一個模式的完整主題；兩者分別寫入 `gtk-light.css` 與 `gtk-dark.css`，`gtk.css` 則自動切換成符合目前 Omarchy 模式的版本。淡色主題的高亮候選字／編號為白底黑字、黑色 2px 圓角外框，一般候選編號也有黑色外框；深色主題為其反相（黑底白字、白色外框）。未高亮候選項的外框與底色相同，保留對齊寬度但不顯示。
- 三個可選的 LD_PRELOAD shim，用於候選視窗計時與候選字／編碼區外觀。
- 預設使用直向 Rime 候選清單；設定 `RIME_VERTICAL=0` 可改成橫向。
- widget 字串支援英文、繁體中文和簡體中文。

## 需求與相依項目

目標環境：Arch Linux 上的 Omarchy 4.5／4.6+、Hyprland、uwsm、Quickshell 與 `omarchy` CLI。實際測試系統為 Omarchy 4.6.3。

執行時必要項目：

- `ibus`、`ibus-rime`、`librime` 和 `librime-data`。
- 系統 `/usr/bin/python3` 與 PyGObject（`gi`），供 bar 狀態 helper 和主題產生器使用。
- GTK3 與 Pango 執行階段函式庫。

編譯 shim 的必要項目：

- C 編譯器（`cc`）、`pkg-config`（Arch 上為 `pkgconf`）、GTK3 開發檔案和 Pango 開發檔案。

選用項目：

- `jq`：將 IBus 托盤圖示加入 Omarchy `shell.json` 的隱藏清單。
- `pkexec`：讓安裝程式在不以 root 執行整個安裝流程的情況下寫入 `/etc/environment.d/99-ibus.conf`。無論是否有 `pkexec`，都會寫入使用者工作階段的環境設定。

安裝程式可透過 `omarchy pkg add` 安裝 IBus／Rime 套件；沒有 Omarchy CLI 時則使用 `pacman`。預設會移除列出的 fcitx5 套件；使用 `--keep-fcitx5` 可保留。執行前請先檢查 `install.sh`：它會先要求確認，接著修改輸入法環境與 Hyprland 設定、建立附時間戳的備份，並重啟 IBus。`--yes` 只會略過安裝程式的確認提示。

## 安裝

從 GitHub 儲存庫安裝：

```bash
omarchy plugin add https://github.com/copy0401/omarchy-ibus-rime.git --enable
cd ~/.config/omarchy/plugins/copy0401.ibus-rime
./install.sh
```

或自行複製後安裝：

```bash
git clone https://github.com/copy0401/omarchy-ibus-rime.git
cd omarchy-ibus-rime
./install.sh
```

常用選項：

```bash
./install.sh --no-packages        # 不安裝／移除套件；仍會編譯並設定環境
./install.sh --keep-fcitx5        # 保留已安裝的 fcitx5 套件
./install.sh --yes                # 接受上述變更，不顯示互動確認
RIME_VERTICAL=0 ./install.sh      # 使用橫向 Rime 候選清單
./install.sh --uninstall          # 移除整合；保留 IBus 套件與 Rime 使用者資料
./install.sh --uninstall --purge-packages
```

`--no-packages` 並非「只編譯」：它仍會寫入設定、安裝 widget 與 wrapper，並重啟 IBus。若只想編譯 shim，請使用[編譯 shim](#編譯-shim)中的指令。若要從舊版 `cc.ibus-rime` ID 升級，安裝程式會替換其受管理設定，並在啟用新插件後移除舊的 shell 插件。

## 編譯 shim

widget 使用 QML，不需要編譯；helper 使用 Python。`install.sh` 會自動編譯以下三個 C shim：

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

安裝程式會建立 `~/.local/bin/ibus`，在執行 `/usr/bin/ibus` 前載入這些 shim。低延遲 shim 會把 IBus GTK3 的 Wayland 面板計時器從 **100ms** 降到 **5ms**，優先追求最快反應。代價是組字立刻清空時可能顯示中間狀態並造成候選視窗閃動。若較重視穩定，可將 `assets/ibus-low-latency.c` 的 `PANEL_WAYLAND_DEBOUNCE_MS` 改回 `100`。

## 使用方式

- **ㄓ** 表示 Rime 中文模式；**Ａ** 表示 Rime ASCII 模式；**…** 表示 IBus 未執行或 Rime 正在部署。
- **左鍵**點擊 widget，在 Rime 內切換中文／ASCII 模式。全域 IBus 引擎會維持 `rime`。
- **右鍵**開啟 Rime 使用者目錄。
- **中鍵**在執行中的引擎部署並重新載入 Rime。
- **Super+I** 也可切換 Rime 中文／ASCII 模式。
- **Super+Shift+I** 重新啟動整個 IBus 堆疊（daemon、候選面板與 Rime 引擎）。這是當其他原因導致無法輸入（IBus 異常、引擎當掉、套件更新出錯）時的手動逃生門；切換主題已不再需要它，因為 shim 會熱重載候選主題。
- 選擇 **設定 → 鍵盤 → 輸入法** 可開啟 `ibus-setup`。

安裝程式會設定登入時以 `ibus start --type wayland` 啟動 IBus、寫入 IBus 環境變數、預設啟用直向候選清單、產生 GTK3 主題，並在 Hyprland 設定中加入受管理的區塊。環境變數可能要登出再登入才會完整生效。

## 安裝程式會修改的項目

安裝程式會為修改過的檔案建立 `.bak.<timestamp>` 備份。主要位置如下：

- `~/.config/omarchy/plugins/copy0401.ibus-rime/` 和 Omarchy shell 插件／bar 設定。
- `~/.local/lib/ibus-*.so`、`~/.local/bin/ibus`、`~/.local/bin/ibus-setup` 和 `~/.local/bin/ibus-rime-ctl`。
- Hyprland autostart、視窗規則、`Super+I` 綁定，以及 uwsm 輸入法環境設定。
- 權限允許時寫入 `/etc/environment.d/99-ibus.conf`；若無法寫入，安裝程式會警告，但仍保留使用者工作階段設定。
- `~/.local/share/themes/Omarchy-IBus/`（`gtk-light.css`、`gtk-dark.css`、目前生效的 `gtk.css` 與 shim 顏色映射）和主題切換 hook。換主題時 hook 會讀取 `~/.local/state/omarchy/current/theme/colors.toml`，重新產生淡色／深色兩套主題，並依其中的 `mode` 啟用對應版本。candidate-round shim 會監看 `gtk.css` 並熱重載，因此切換主題**不會重啟 IBus**，也不會中斷正在進行的輸入。bar helper 也會監看目前主題的 `colors.toml` 並即時重生 CSS，但不會重啟 IBus。舊的 hook 備份會移到 `~/.config/omarchy/hooks/.backups/`，因為 Omarchy 會在每次換主題時執行 `theme-set.d` 內的所有檔案，殘留的備份可能反而重啟 IBus。
- `~/.config/ibus/rime/ibus_rime.custom.yaml`，用來設定直向候選清單。

安裝程式不會移除 `~/.config/ibus/rime/` 或使用者詞庫。預設會移除 fcitx5 套件，但保留 `librime` 和 `librime-data`。

## 驗證

```bash
omarchy plugin validate ~/.config/omarchy/plugins/copy0401.ibus-rime
qmllint -I "$OMARCHY_PATH/shell" ~/.config/omarchy/plugins/copy0401.ibus-rime/*.qml
omarchy-shell shell rescanPlugins
omarchy plugin list --json
```

確認 IBus 堆疊與 shim 已載入：

```bash
ibus engine
pgrep -a -f 'ibus-ui-gtk3|ibus-engine-rime|ibus-daemon'
grep -o ibus-low-latency.so /proc/$(pgrep -x ibus-ui-gtk3)/maps
```

## 移除

在已安裝的插件目錄執行：

```bash
cd ~/.config/omarchy/plugins/copy0401.ibus-rime
./install.sh --uninstall
```

這會移除插件整合、wrapper、shim、產生的主題和受管理的設定；保留 IBus／Rime 套件及 `~/.config/ibus/rime/` 使用者資料。若也要移除 `ibus` 和 `ibus-rime` 套件，請使用 `./install.sh --uninstall --purge-packages`。purge 選項不會移除 `librime` 或 `librime-data`。

若要保留套件、只從 Omarchy shell 移除 widget，請執行：

```bash
omarchy plugin remove copy0401.ibus-rime
```

## 授權條款

MIT，詳見 [LICENSE](LICENSE)。
