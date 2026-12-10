"""打包为单文件 exe。用法：python build.py"""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)

APP_NAME = "JiaMCL"
ICON = os.path.join("assets", "icon.ico")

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

cmd = [
    sys.executable, "-m", "PyInstaller",
    "--noconfirm", "--clean",
    "--onefile", "--windowed",
    "--name", APP_NAME,
    "--icon", ICON,
    "--add-data", f"assets{os.pathsep}assets",
    "--collect-submodules", "core",
    "--collect-submodules", "ui",
    "--hidden-import", "qrcode",
    "--hidden-import", "qrcode.image.pil",
    "--hidden-import", "PIL.Image",
    "--hidden-import", "PIL.PngImagePlugin",
]
for mod in EXCLUDES:
    cmd += ["--exclude-module", mod]
cmd.append("main.py")

print(" ".join(cmd))
result = subprocess.run(cmd)
if result.returncode != 0:
    sys.exit(result.returncode)

dist = os.path.join(HERE, "dist", f"{APP_NAME}.exe")
if os.path.exists(dist):
    size = os.path.getsize(dist) / (1024 * 1024)
    print(f"\n[OK] {dist}  {size:.1f} MB")
else:
    print("[WARN] 未找到输出文件")
    sys.exit(1)