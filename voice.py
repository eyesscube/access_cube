import ctypes
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import wx

from localization import tr


def controller():
    dll = ctypes.WinDLL(str(Path(__file__).resolve().with_name("nvdaControllerClient.dll")))
    dll.nvdaController_testIfRunning.argtypes = []
    dll.nvdaController_speakText.argtypes = [ctypes.c_wchar_p]
    return dll


class Speech:
    def __init__(self):
        self.worker = ThreadPoolExecutor(1)
        self.dll = None
        self.result = tr("untested")
        self.job = None

    def deliver(self, text):
        try:
            if self.dll is None:
                self.dll = controller()
            code = self.dll.nvdaController_testIfRunning()
            if code == 0:
                code = self.dll.nvdaController_speakText(text)
            self.result = tr("nvda_ok") if not code else tr("nvda_failed", code)
            return not code
        except (OSError, AttributeError) as ex:
            self.result = tr("nvda_unavailable", ex)
            return False

    def speak(self, text, done=None):
        if self.job:
            self.job.cancel()
        self.job = self.worker.submit(self.deliver, text)
        if done:

            def finish(f):
                if not f.cancelled():
                    wx.CallAfter(done, f.result())

            self.job.add_done_callback(finish)

    def close(self):
        self.worker.shutdown(wait=False, cancel_futures=True)
