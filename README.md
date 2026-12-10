# JiaMCL

粉色主题的 Minecraft 启动器，单文件 exe，内置 Java / 游戏版本 / 模组下载与**微软正版登录**。

## 功能

| 模块 | 说明 |
| --- | --- |
| 启动 | 离线登录或微软正版登录，自定义内存 / 玩家名 / 游戏目录，实时日志输出 |
| 版本下载 | 从 Mojang 官方清单拉取全部版本（正式版 / 快照 / 远古），支持 BMCLAPI 镜像加速，一键安装客户端 jar、依赖库、natives、资源文件 |
| Java | 自动扫描本机 Java（含官方启动器自带运行时），缺失时从 Adoptium 下载 Temurin JRE（8 / 17 / 21），按版本自动匹配 |
| Fabric | 通过 Fabric Meta 生成安装配置，与对应原版版本合并后安装，无需 Forge 安装器 |
| 模组 | Modrinth 搜索，按游戏版本 + 加载器（Fabric / 原版）过滤，直接下载到 `.minecraft/mods` |
| 微软登录 | 验证码（device code）流程，自动复制并打开网页；可选浏览器授权（PKCE + 本地回环）；Xbox Live → XSTS → Minecraft 令牌链，令牌自动续期 |

## 微软正版登录

开箱即用，不需要注册 Azure 应用：启动器内置了 live.com 公共客户端，点「微软登录」会申请一个 8 位验证码、自动复制并打开 [microsoft.com/link](https://www.microsoft.com/link)，输入后自动完成。

- 令牌链：Microsoft token → Xbox Live → XSTS → Minecraft，自动续期
- 登录成功后启动游戏会带上正版 UUID、accessToken、userType=msa 与 XUID，可进正版服
- 想免输验证码：登录框底部「改用浏览器授权登录」，走本机回环自动回跳
- 想用你自己的 Azure 应用：设置里填「微软客户端 ID」（账户类型选「仅个人 Microsoft 账户」，验证码方式需开启「允许公共客户端流」）

## 直接使用

运行 `dist/JiaMCL.exe`。首次启动若没有 Java，启动游戏时会自动下载对应版本。

## 从源码运行

```powershell
python -m pip install PySide6 pyinstaller
python main.py
```

## 重新打包

```powershell
python build.py
```

图标由 `tools/make_icon.py` 生成，界面预览由 `tools/preview.py`、`tools/preview_login.py` 生成（窗口不会显示）。

## 目录

```
JiaMCL/
├─ main.py            入口
├─ core/              配置、网络、Mojang 元数据、Java、安装器、启动、Modrinth、微软登录
├─ ui/                主题样式、控件、五个页面、主窗口、后台任务、登录对话框
├─ assets/            icon.ico / icon.png
├─ tools/             图标生成、界面预览
└─ dist/              打包产物
```

数据目录：`%APPDATA%\JiaMCL\`（config.json、java、meta、logs）。

## 说明

- 支持离线登录与微软正版登录；不含第三方皮肤站账号。
- Forge / NeoForge 安装器暂未内置（Fabric 已支持）。
- 下载源可在设置中切换：镜像加速（BMCLAPI）或 Mojang 官方；镜像失败会自动回退官方。