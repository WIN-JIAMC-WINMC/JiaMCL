# JiaMCL · macOS 版

代码已经做了跨平台处理，**但 .app 必须在 Mac 上打包**——PyInstaller 不能交叉编译，
Windows 上打不出 Mach-O 二进制。

## 一、在 Mac 上跑起来（开发模式）

```bash
# 需要 Python 3.10 以上
python3 -m venv .venv
source .venv/bin/activate
pip install PySide6
python main.py
```

## 二、打包成 .app

```bash
source .venv/bin/activate
pip install pyinstaller

# 可选：生成 macOS 图标
sh tools/make_icns.sh

python build_mac.py
```

产物：

- `dist/JiaMCL.app`
- `JiaMCL-mac.zip`（直接发给别人）

第一次打开如果提示「无法验证开发者」：右键 → 打开，或

```bash
xattr -dr com.apple.quarantine /Applications/JiaMCL.app
```

`build_mac.py` 已经做了 ad-hoc 签名；要正式分发需要 Apple 开发者证书 + `notarytool`。

## 三、数据放在哪

| 内容 | 路径 |
| --- | --- |
| 配置 / 实例 / 日志 | `~/Library/Application Support/JiaMCL/` |
| 默认游戏目录 | `~/Library/Application Support/minecraft/` |
| Java 自动下载 | `~/Library/Application Support/JiaMCL/java/` |

想换游戏目录：设置 → 游戏目录 → 浏览。

## 四、Java

- 检测顺序：`PATH` 里的 `java` → `JAVA_HOME` → `/Library/Java/JavaVirtualMachines/*` →
  `~/Library/Java/JavaVirtualMachines/*` → Homebrew（`/opt/homebrew/opt/openjdk*`）→ 内置下载目录。
- 没装 Java 时，设置页可以一键下载 Adoptium Temurin（自动按 arm64 / x64 选包，tar.gz 解压）。
- 建议：`brew install --cask temurin@21`

## 五、Windows 与 macOS 的差异处理

已在代码里处理（`core/plat.py` 统一收口）：

- 数据目录 / 默认 `.minecraft` 位置按平台走
- 字体：macOS 用 PingFang SC（Windows 仍是微软雅黑）
- 打开文件夹：`open`（macOS）/ `os.startfile`（Windows）
- 窗口：macOS 用原生标题栏（红绿灯、全屏），Windows 仍是自绘无边框
- 启动参数：classpath 分隔符用 `os.pathsep`，natives 按 `osx` + `arm64/x64` 取
- Java 检测与下载：按 `os=mac`、`architecture=aarch64|x64` 请求
- 令牌加密：Windows 用 DPAPI；macOS 退化为 base64（本地文件权限由系统保护）

## 六、已知限制

- Apple Silicon 上跑 Intel 版 Minecraft 需要 Rosetta 2（`softwareupdate --install-rosetta`）；
  游戏本体与 lwjgl 版本越新越原生。
- 音频浮标用的是 QtMultimedia，macOS 走 AVFoundation，mp3/m4a 正常。
- 自动更新、系统托盘这类功能没做，两端一致。
