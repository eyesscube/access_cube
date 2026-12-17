import tempfile
import time
import traceback
from pathlib import Path

import cube
import ir
import localization


def run(app, w):
    result = Path("smoke-result.txt")
    errors = []
    w.error = errors.append
    w.confirm = lambda _: True

    def wait():
        limit = time.monotonic() + 10
        while w.busy and time.monotonic() < limit:
            app.Yield()
            time.sleep(0.02)
        if errors:
            raise errors[0]
        assert not w.busy

    try:
        ports = cube.ports()
        w.connect(True)
        wait()
        assert w.model.data == cube.SAMPLE
        import voice

        nvda_code = voice.controller().nvdaController_testIfRunning()
        w.live.SetValue(True)
        w.toggle(None)
        w.slot.SetSelection(2)
        w.refresh()
        w.controls[1].SetValue(6)
        w.change(1)
        assert w.pending == {33: 6}, w.pending
        w.flush(None)
        wait()
        assert w.device.io.live[33] == 6 and w.device.io.bank == cube.SAMPLE
        original = localization.CURRENT
        device = w.device
        sent = len(device.io.sent)
        with tempfile.TemporaryDirectory() as directory:
            preference = localization.PREFERENCE
            try:
                localization.PREFERENCE = Path(directory) / "language.txt"
                for code in ("id" if "id" in w.languages else "en", original):
                    w.language.SetSelection(w.languages.index(code))
                    w = w.choose_language()
                    assert localization.CURRENT == code
                    assert w.device is device and w.live.Value and w.slot.Selection == 2
                    assert w.model.diff() == {33: 6} and len(device.io.sent) == sent
                    assert w.tabs.GetPageText(0) == localization.tr("connection")
                    w.error = errors.append
                    w.confirm = lambda _: True
                    app.Yield()
            finally:
                localization.PREFERENCE = preference
        w.stop_live()
        w.undo()
        assert not w.model.diff()
        w.undo(True)
        assert w.model.diff() == {33: 6}
        with tempfile.TemporaryDirectory() as folder:
            import numpy as np

            p = Path(folder) / "test.wav"
            ir.save(p, np.zeros(512, dtype=np.float32))
            assert ir.convert(p)[0].nbytes == 2048
        w.disconnect()
        wait()
        result.write_text(
            f"PASS {localization.CURRENT} {w.Title}, language restore, wx, simulator, WAV, MIDI ports {list(map(len, ports))}. NVDA RPC {nvda_code}"
        )
    except Exception:
        result.write_text(traceback.format_exc())
    finally:
        w.shutdown()
        app.Yield()
