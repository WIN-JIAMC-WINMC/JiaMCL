"""JiaMCL 启动器入口。"""
import json
import os
import sys


def resource_path(rel: str) -> str:
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, rel)


def main():
    from PySide6.QtGui import QFont, QIcon
    from PySide6.QtWidgets import QApplication

    from core.plat import IS_MAC, ui_font_name

    if os.name == "nt":
        try:
            import ctypes
            # 高分屏按每屏 DPI 渲染，避免 exe 被系统拉伸变模糊
            try:
                ctypes.windll.user32.SetProcessDpiAwarenessContext(-4)
            except Exception:
                try:
                    ctypes.windll.shcore.SetProcessDpiAwareness(2)
                except Exception:
                    ctypes.windll.user32.SetProcessDPIAware()
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "JiaMCL.1.8.1"
            )
        except Exception:
            pass

    app = QApplication(sys.argv)
    app.setApplicationName("JiaMCL")
    app.setApplicationDisplayName("JiaMCL")
    font = QFont(ui_font_name())
    font.setPointSize(9 if not IS_MAC else 12)
    app.setFont(font)

    # 按配置恢复主题配色
    from ui import theme
    from core.config import cfg
    theme.set_theme(str(cfg.get("theme") or theme.DEFAULT_THEME))
    theme.set_glass(bool(cfg.get("glass")))
    app.setStyleSheet(theme.QSS)

    icon_name = "icon.icns" if IS_MAC else "icon.ico"
    icon_file = resource_path(os.path.join("assets", icon_name))
    if not os.path.exists(icon_file):
        icon_file = resource_path(os.path.join("assets", "icon.ico"))
    if os.path.exists(icon_file):
        app.setWindowIcon(QIcon(icon_file))

    from ui.main_window import MainWindow

    win = MainWindow()
    win.show()

    # 打包自检：设置 JIAMCL_AI_TEST=1 时自动打开 AI 页发一条消息，把结果写到临时日志
    if os.environ.get('JIAMCL_AI_TEST'):
        from PySide6.QtCore import QTimer

        log = os.path.join(os.environ.get('TEMP', '.'), 'jiamcl_ai_test.log')

        def _ai_self_test():
            try:
                from ui.ai_dialog import AIAssistantDialog
                d = AIAssistantDialog(win)
                d.show()
                d.input.setText('e')
                d.send()
                def _dump():
                    with open(log, 'a', encoding='utf-8') as f:
                        f.write('history=%r busy=%r\n' % (d.history, d.send_btn.text()))
                    app.quit()
                QTimer.singleShot(9000, _dump)
            except Exception as e:  # noqa: BLE001
                with open(log, 'a', encoding='utf-8') as f:
                    f.write('hook error: %r\n' % (e,))
                app.quit()

        QTimer.singleShot(1500, _ai_self_test)


    if os.environ.get('JIAMCL_NETEASE_TEST'):
        from PySide6.QtCore import QTimer

        log = os.path.join(os.environ.get('TEMP', '.'), 'jiamcl_netease_test.log')

        def _net_test():
            try:
                win.goto_page(4)
                win.music_hub.show_tab(1)
            except Exception as e:  # noqa: BLE001
                with open(log, 'a', encoding='utf-8') as f:
                    f.write('goto error: %r\n' % (e,))

        def _dump():
            try:
                pg = win.netease_page
                pg.load_like()
                btns = [b.text().strip() for b in pg.findChildren(type(pg.like_btn))]
                with open(log, 'a', encoding='utf-8') as f:
                    f.write('logged_in=%r items=%r hint=%r immersive_ok=%r buttons=%r\n' % (
                        pg.qq.logged_in, pg.list_box.count(), pg.hint.text(),
                        pg.immersive is not None, btns))
            except Exception as e:  # noqa: BLE001
                with open(log, 'a', encoding='utf-8') as f:
                    f.write('dump error: %r\n' % (e,))
            app.quit()

        QTimer.singleShot(1500, _net_test)
        QTimer.singleShot(7000, _dump)

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
