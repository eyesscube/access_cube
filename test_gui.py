import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

try:
    import access_cube as gui
except ModuleNotFoundError as ex:
    if ex.name != "wx":
        raise
    gui = None


@unittest.skipIf(gui is None, "wxPython required")
class WindowTest(unittest.TestCase):
    def test_language_restore(self):
        app = gui.wx.App()
        loc = gui.localization
        original = loc.CURRENT
        target = "en" if original != "en" else "id"
        with (
            tempfile.TemporaryDirectory() as folder,
            patch("sys.argv", ["test", "--smoke-test"]),
            patch.object(loc, "PREFERENCE", Path(folder) / "language.txt"),
            patch.object(gui.wx, "MessageBox") as dialog,
        ):
            w = gui.Window()
            try:
                device = gui.cube.Device(gui.cube.MockMidiTransport())
                w.model = gui.cube.Editor(device.connect())
                w.device = device
                device.enabled = True
                w.live.Value = True
                w.model.edit({17: 6}, live=True)
                w.model.edit({18: 12})
                w.model.history(slot=1)
                w.pending = {17: 6}
                w.timer.StartOnce(280)
                w.inp.SetItems(["Test MIDI"])
                w.inp.SetSelection(0)
                w.slot.SetSelection(1)
                w.irslot.SetSelection(6)
                w.dest.SetSelection(2)
                w.timeout.Value = 8
                w.tabs.ChangeSelection(2)
                w.language.SetSelection(w.languages.index(target))
                count = len(device.io.sent)
                with (
                    patch.object(loc, "save", side_effect=OSError("disk full")),
                    patch.object(w, "error") as error,
                ):
                    w.choose_language()
                    error.assert_called_once()
                    self.assertEqual(loc.CURRENT, original)
                    self.assertIs(w.device, device)
                    self.assertTrue(w.timer.IsRunning())
                w = w.choose_language()
                dialog.assert_not_called()
                self.assertEqual(loc.CURRENT, target)
                self.assertEqual(loc.PREFERENCE.read_text(), target)
                self.assertEqual(w.labels[4], loc.tr("feedback"))
                self.assertEqual(w.tabs.Selection, 2)
                self.assertEqual(
                    (w.slot.Selection, w.dest.Selection, w.irslot.Selection), (1, 2, 6)
                )
                self.assertEqual(w.inp.StringSelection, "Test MIDI")
                self.assertEqual(w.timeout.Value, 8)
                self.assertEqual(w.model.diff(), {17: 6})
                self.assertIs(w.device, device)
                self.assertTrue(w.live.Value and device.enabled)
                self.assertEqual(len(device.io.sent), count)
                self.assertEqual(w.pending, {17: 6})
                w.flush(None)
                until = time.monotonic() + 4
                while w.busy and time.monotonic() < until:
                    app.Yield()
                    time.sleep(0.01)
                self.assertEqual(len(device.io.sent), count + 1)
                self.assertEqual(device.io.live[17], 6)
                self.assertEqual(device.io.bank, w.model.base)
                w.stop_live()
                w.undo(True)
                self.assertEqual(w.model.data[18], 12)
                w.undo()
                w.undo()
                self.assertFalse(w.model.diff())
            finally:
                loc.activate(original)
                if w:
                    w.shutdown()
                app.Yield()

    def test_supplemental_speech(self):
        app = gui.wx.App()
        with (
            patch("sys.argv", ["test", "--smoke-test"]),
            tempfile.TemporaryDirectory() as folder,
            patch.object(gui, "HOME", Path(folder) / "Backups"),
            patch.object(gui.wx, "MessageBox"),
        ):
            w = gui.Window()

            def pump():
                gui.wx.CallLater(350, app.ExitMainLoop)
                app.MainLoop()

            try:
                with (
                    patch.object(w, "IsShown", return_value=True),
                    patch.object(app, "IsActive", return_value=True),
                    patch.object(gui.wx, "GetActiveWindow", return_value=w),
                    patch.object(w.speaker, "speak") as speak,
                ):
                    w.refresh()
                    w.controls[1].SetValue(4)
                    w.change(1)
                    w.say("RAM acknowledged. Values have not been verified.")
                    w.say("Live RAM disabled")
                    w.say("Bank saved and verified")
                    w.error(ValueError("test"))
                    pump()
                    speak.assert_not_called()
                    w.announce("old")
                    w.announce("Backup created")
                    pump()
                    speak.assert_called_once_with("Backup created")
                    w.announce("late")
                    w.cancel_notice()
                    w.direct.Value = False
                    w.set_speech(None)
                    self.assertTrue((Path(folder) / "nvda-off").exists())
                    w.announce("off")
                    pump()
                    speak.assert_called_once_with("Backup created")
                    w.direct.Value = True
                    w.set_speech(None)
                    self.assertFalse((Path(folder) / "nvda-off").exists())
            finally:
                w.shutdown()
                app.Yield()

    def test_simulator_save(self):
        app = gui.wx.App()
        with (
            patch("sys.argv", ["test", "--smoke-test"]),
            tempfile.TemporaryDirectory() as folder,
            patch.object(gui, "HOME", Path(folder)),
            patch.object(gui.wx, "MessageBox", return_value=gui.wx.YES),
        ):
            w = gui.Window()
            errors = []
            w.error = errors.append

            def wait():
                deadline = time.monotonic() + 5
                while w.busy and time.monotonic() < deadline:
                    app.Yield()
                    time.sleep(0.01)
                self.assertFalse(w.busy)
                self.assertFalse(errors)

            try:
                w.connect(True)
                wait()
                before = w.model.base
                w.live.SetValue(True)
                w.toggle(None)

                def click_undo():
                    button = gui.wx.Window.FindWindowByName(gui.tr("undo"), w)
                    event = gui.wx.CommandEvent(gui.wx.EVT_BUTTON.typeId, button.Id)
                    event.SetEventObject(button)
                    button.GetEventHandler().ProcessEvent(event)

                def edit_gain(value):
                    w.controls[1].SetValue(value)
                    w.change(1)
                    w.flush(None)

                edit_gain(6)
                wait()
                w.slot.SetSelection(1)
                w.refresh()
                edit_gain(4)
                wait()
                w.slot.SetSelection(0)
                w.refresh()
                click_undo()
                self.assertEqual(w.pending, {1: before[1]})
                w.flush(None)
                wait()
                self.assertEqual(w.device.io.live[:16], before[:16])
                self.assertEqual(w.device.io.live[17], 4)
                self.assertTrue(w.live.Value)
                self.assertTrue(w.controls[1].IsEnabled())
                self.assertFalse(w.updating)
                edit_gain(7)
                click_undo()
                wait()
                w.flush(None)
                wait()
                self.assertEqual(w.device.io.live[1], before[1])
                edit_gain(5)
                wait()
                self.assertEqual(w.device.io.live[1], 5)
                self.assertEqual(w.device.io.live[10:13], before[10:13])
                w.controls[2].SetValue(12)
                w.change(2)
                click_undo()
                self.assertEqual(w.pending, {2: before[2]})
                w.undo(True)
                self.assertEqual(w.pending, {2: 12})
                click_undo()
                w.flush(None)
                wait()
                self.assertEqual(w.device.io.live[2], before[2])
                w.stop_live()
                w.model.edit({10: 0, 11: 0, 12: 0})
                w.refresh()
                w.live.SetValue(True)
                w.toggle(None)
                click_undo()
                self.assertFalse(w.pending)
                self.assertEqual(w.model.data[10:13], before[10:13])
                w.slot.SetSelection(1)
                w.refresh()
                click_undo()
                w.flush(None)
                wait()
                w.slot.SetSelection(0)
                w.refresh()
                w.stop_live()
                w.controls[1].SetValue(5)
                w.change(1)
                self.assertEqual(w.model.diff(), {1: 5})
                w.save()
                wait()
                self.assertEqual(w.device.io.bank[1], 5)
                self.assertEqual(next(Path(folder).glob("*.bank")).read_bytes(), before)
                self.assertFalse(w.model.diff())
                self.assertFalse(w.device.enabled)
                self.assertIn(gui.tr("saved"), w.status.Value)
            finally:
                w.shutdown()
                app.Yield()
