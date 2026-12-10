"""macOS 打包：python3 build_mac.py  ->  dist/JiaMCL.app

注意：PyInstaller 不能交叉编译，这一步必须在 macOS 上跑。
Apple Silicon 打的包是 arm64，Intel 机器打的是 x64；想通用就装 universal2 版 Python 并加 --target-arch universal2。
"""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)

APP_NAME = "JiaMCL"
BUNDLE_ID = "cc.jiamc.launcher"
ICON = os.path.join("assets", "icon.icns")

EXCLUDES = [
    "tkinter", "pydoc_data",
    "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets",
    "PySide6.QtQuick", "PySide6.QtQml", "PySide6.QtQuick3D",
    "PySide6.QtMultimediaWidgets",
    "PySide6.QtCharts", "PySide6.QtDataVisualization", "PySide6.QtPdf",
    "PySide6.QtSql", "PySide6.QtTest", "PySide6.Qt3DCore",
    "PySide6.QtBluetooth", "PySide6.QtDesigner", "PySide6.QtHelp",
    "PySide6.QtOpenGLWidgets", "PySide6.QtSerialPort", "PySide6.QtWebSockets",
]

if sys.platform != "darwin":
    print("[!] 这个脚本只能在本机 macOS 上运行（PyInstaller 不支持交叉编译）。")
    print("    在 Mac 上：python3 -m pip install PySide6 pyinstaller && python3 build_mac.py")
    sys.exit(2)

cmd = [
    sys.executable, "-m", "PyInstaller",
    "--noconfirm", "--clean",
    "--windowed",
    "--name", APP_NAME,
    "--osx-bundle-identifier", BUNDLE_ID,
    "--add-data", "assets:assets",
    "--collect-submodules", "core",
    "--collect-submodules", "ui",
]
if os.path.exists(ICON):
    cmd += ["--icon", ICON]
else:
    print("[i] 没找到 assets/icon.icns，跳过图标（先跑 sh tools/make_icns.sh 可以生成）")

for mod in EXCLUDES:
    cmd += ["--exclude-module", mod]
cmd.append("main.py")

print(" ".join(cmd))
if subprocess.run(cmd).returncode != 0:
    print("[x] 打包失败")
    sys.exit(1)

app = os.path.join(HERE, "dist", f"{APP_NAME}.app")
if not os.path.isdir(app):
    print("[x] 没生成 .app")
    sys.exit(1)

# 本地 ad-hoc 签名，避免「已损坏」提示；正式分发还得用开发者证书 + notarytool
try:
    subprocess.run(["codesign", "--force", "--deep", "--sign", "-", app], check=False)
except Exception:
    pass

zip_path = os.path.join(HERE, f"{APP_NAME}-mac.zip")
if os.path.exists(zip_path):
    os.remove(zip_path)
subprocess.run(["ditto", "-c", "-k", "--sequesterRsrc", "--keepParent", app, zip_path],
               check=False)

print(f"[OK] {app}")
print(f"[OK] {zip_path}")
