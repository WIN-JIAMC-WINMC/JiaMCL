"""后台任务：把耗时操作丢到线程池，用信号回主线程更新 UI。"""
import traceback

from PySide6.QtCore import QObject, QRunnable, QThreadPool, QTimer, Signal


class JobSignals(QObject):
    log = Signal(str)
    progress = Signal(int, str)
    done = Signal(object)
    error = Signal(str)
    exited = Signal(int)


class Job(QRunnable):
    def __init__(self, fn):
        super().__init__()
        self.fn = fn
        self.signals = JobSignals()
        self.setAutoDelete(True)

    def run(self):
        try:
            result = self.fn(self.signals)
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            msg = str(e) or e.__class__.__name__
            self.signals.error.emit(msg)
        else:
            try:
                self.signals.done.emit(result)
            except RuntimeError:
                pass


_ALIVE = set()


def run_job(fn) -> Job:
    job = Job(fn)
    _ALIVE.add(job)

    def _release(*_a):
        # 等本次信号派发结束再放手，否则最后一个引用被清掉会把信号槽一起销毁
        QTimer.singleShot(0, lambda: _ALIVE.discard(job))

    job.signals.done.connect(_release)
    job.signals.error.connect(_release)
    QThreadPool.globalInstance().start(job)
    return job


def progress_to(signals):
    def cb(pct, text=""):
        try:
            signals.progress.emit(int(max(0.0, min(1.0, pct)) * 100), text)
        except Exception:
            pass
    return cb


def log_to(signals):
    def cb(msg):
        try:
            signals.log.emit(str(msg))
        except Exception:
            pass
    return cb