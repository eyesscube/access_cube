import json
import os
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import wx

import cube
import ir
import localization
import voice
from localization import tr
from version import VERSION

HOME = Path(os.getenv("LOCALAPPDATA", str(Path.home()))) / "Access Cube" / "Backups"


def details(title, text, parent):
    with wx.Dialog(parent, title=title, size=(600, 420)) as dlg:
        layout = wx.BoxSizer(wx.VERTICAL)
        box = wx.TextCtrl(dlg, value=text, style=wx.TE_READONLY | wx.TE_MULTILINE, name=title)
        layout.Add(box, 1, wx.EXPAND | wx.ALL, 8)
        layout.Add(dlg.CreateButtonSizer(wx.OK), 0, wx.ALL, 8)
        dlg.SetSizer(layout)
        box.SetInsertionPoint(0)
        box.SetFocus()
        dlg.ShowModal()


class Window(wx.Frame):
    def __init__(self, restoring=False):
        super().__init__(None, title=f"{tr('app')} {VERSION}", size=(780, 730))
        self.labels = [
            tr("amp"),
            tr("gain"),
            tr("tone"),
            tr("reverb"),
            tr("feedback"),
            tr("volume"),
            tr("time"),
            tr("mix"),
            tr("modulation"),
            tr("cabinet"),
            tr("ir_enabled"),
            tr("delay_enabled"),
            tr("tone_enabled"),
        ]
        self.pool = ThreadPoolExecutor(1)
        self.device = None
        self.sending_live = False
        self.speaker = voice.Speech()
        self.notice = None
        self.busy = self.closing = False
        self.pending = {}
        self.model = cube.Editor(bytes(48))
        self.mode = tr("local")
        self.updating = True
        self.timer = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, self.flush, self.timer)
        self.Bind(wx.EVT_CLOSE, self.close)
        root = wx.Panel(self)
        layout = wx.BoxSizer(wx.VERTICAL)
        root.SetSizer(layout)
        self.status = wx.TextCtrl(root, style=wx.TE_READONLY, name=tr("status"))
        self.Bind(wx.EVT_CHAR_HOOK, self.key)
        layout.Add(wx.StaticText(root, label=tr("status_label")), 0, wx.LEFT, 8)
        layout.Add(self.status, 0, wx.EXPAND | wx.ALL, 8)
        self.tabs = wx.Notebook(root, name=tr("pages"))
        layout.Add(self.tabs, 1, wx.EXPAND | wx.ALL, 5)

        self.page(tr("connection"))
        self.inp = self.field(tr("input"))
        self.out = self.field(tr("output"))
        self.timeout = self.field(tr("timeout"), wx.SpinCtrl, min=1, max=20, initial=3)
        self.buttons(
            (tr("scan"), self.scan),
            (tr("connect"), self.connect),
            (tr("simulator"), lambda: self.connect(True)),
            (tr("disconnect"), self.disconnect),
        )
        self.buttons((tr("midi_diagnostics"), self.diagnostics), (tr("help"), self.help))
        self.direct = self.check(tr("announce"))
        self.direct.Value = not (HOME.parent / "nvda-off").exists()
        self.direct.Bind(wx.EVT_CHECKBOX, self.set_speech)
        self.buttons((tr("voice_test"), self.test_voice), (tr("about"), self.about))
        self.languages = list(localization.LANGUAGES)
        self.language = self.field(
            tr("language"), choices=[localization.LANGUAGES[code] for code in self.languages]
        )
        self.language.SetSelection(self.languages.index(localization.CURRENT))
        self.buttons((tr("apply_language"), self.choose_language))
        self.note(tr("language_hint"))
        self.note(tr("connection_hint"))

        self.page(tr("editor"))
        self.slot = self.field(tr("selected_preset"), choices=list("ABC"))
        self.slot.SetSelection(0)
        self.slot.Bind(wx.EVT_CHOICE, lambda e: self.refresh())
        self.live = self.check(tr("live"))
        self.live.Bind(wx.EVT_CHECKBOX, self.toggle)
        self.controls = []
        for i, (name, maximum) in enumerate(zip(self.labels, cube.Guitar.limits)):
            if i in (0, 8, 9):
                labels = [tr("model", name, v) for v in range(maximum + 1)]
                if i == 8:
                    labels = [
                        tr("chorus", v, 7 - v)
                        if v < 7
                        else tr("phaser", v, v - 8)
                        if v > 8
                        else tr("off", v)
                        for v in range(16)
                    ]
                control = self.field(name, choices=labels)
                control.Bind(wx.EVT_CHOICE, lambda e, k=i: self.change(k))
            elif i >= 10:
                control = self.check(name)
                control.Bind(wx.EVT_CHECKBOX, lambda e, k=i: self.change(k))
            else:
                control = self.field(tr("range", name, maximum), wx.SpinCtrl, min=0, max=maximum)
                control.Bind(wx.EVT_TEXT, lambda e, k=i: self.change(k))
            self.controls.append(control)
        self.buttons(
            (tr("undo"), self.undo),
            (tr("redo"), lambda: self.undo(True)),
            (tr("revert"), self.revert),
            (tr("restore_live"), self.reset_live),
        )

        self.page(tr("files"))
        self.note(tr("slot_hint"))
        self.buttons(
            (tr("read"), self.read),
            (tr("read_all"), lambda: self.read(True)),
            (tr("compare"), self.compare),
            (tr("values"), self.values),
        )
        self.dest = self.field(tr("destination"), choices=list("ABC"))
        self.dest.SetSelection(1)
        self.buttons(
            (tr("copy"), self.copy_slot),
            (tr("import_preset"), self.load),
            (tr("export_preset"), lambda: self.export(False)),
        )
        self.buttons(
            (tr("export_bank"), lambda: self.export(True)),
            (tr("restore_bank"), lambda: self.load(True)),
        )
        self.buttons((tr("backup"), self.backup), (tr("save"), self.save))
        self.note(tr("save_hint", HOME))

        self.page(tr("ir"))
        self.buttons((tr("convert"), self.wav))
        self.irslot = self.field(tr("sector"), choices=list(map(str, range(8))))
        self.irslot.SetSelection(0)
        self.buttons((tr("export_ir"), self.sector))
        self.note(tr("ir_hint"))
        cancel = wx.Button(root, label=tr("cancel"))
        cancel.Bind(wx.EVT_BUTTON, lambda e: self.cancel())
        layout.Add(cancel, 0, wx.ALL, 6)
        self.refresh()
        if not restoring and "--smoke-test" not in sys.argv:
            self.scan()

    def snapshot(self):
        return dict(
            base=self.model.base.hex(),
            data=self.model.data.hex(),
            undo=self.model.undo,
            redo=self.model.redo,
            pending=self.pending,
            slot=self.slot.Selection,
            dest=self.dest.Selection,
            ir=self.irslot.Selection,
            page=self.tabs.Selection,
            timeout=self.timeout.Value,
            direct=self.direct.Value,
            live=self.live.Value,
            ports=[(c.GetItems(), c.Selection) for c in (self.inp, self.out)],
            size=list(self.GetSize()),
            position=list(self.GetPosition()),
            maximized=self.IsMaximized(),
        )

    def restore(self, state, device):
        self.model = cube.Editor(bytes.fromhex(state["base"]))
        self.model.data = cube.Guitar.validate(bytes.fromhex(state["data"]))
        for name in ("undo", "redo"):
            history = [
                (slot, {int(k): tuple(pair) for k, pair in delta.items()}, live)
                for slot, delta, live in state[name]
            ]
            setattr(self.model, name, history)
        self.pending = {int(k): v for k, v in state["pending"].items()}
        self.slot.SetSelection(state["slot"])
        self.dest.SetSelection(state["dest"])
        self.irslot.SetSelection(state["ir"])
        self.timeout.SetValue(state["timeout"])
        self.direct.SetValue(state["direct"])
        self.live.SetValue(bool(state["live"] and device and device.ready and device.enabled))
        for ctrl, (items, index) in zip((self.inp, self.out), state["ports"]):
            ctrl.SetItems(items)
            ctrl.SetSelection(index)
        self.tabs.ChangeSelection(state["page"])
        self.SetSize(*state["position"], *state["size"])
        if state["maximized"]:
            self.Maximize()
        if device:
            if not device.ready:
                self.mode = tr("check_connection")
            elif isinstance(device.io, cube.MockMidiTransport):
                self.mode = tr("simulator")
            else:
                self.mode = tr("device", device.name, hex(device.chip))
        self.refresh(tr("language_applied"))

    def choose_language(self):
        if self.busy or self.language.Selection < 0:
            return
        code = self.languages[self.language.Selection]
        previous = (
            localization.LANGUAGES,
            localization.CURRENT,
            localization.ENGLISH,
            localization.MESSAGES,
        )
        self.cancel_notice()
        self.timer.Stop()
        replacement = None
        try:
            with tempfile.TemporaryFile(mode="w+", encoding="utf8", prefix="AccessCube-") as temp:
                json.dump(self.snapshot(), temp)
                temp.seek(0)
                localization.activate(code)
                replacement = Window(restoring=True)
                replacement.restore(json.load(temp), self.device)
            localization.save(code)
        except Exception as exc:
            (
                localization.LANGUAGES,
                localization.CURRENT,
                localization.ENGLISH,
                localization.MESSAGES,
            ) = previous
            if replacement:
                replacement.shutdown()
            if self.pending:
                self.timer.StartOnce(280)
            self.error(f"{tr('language_error')} {exc}")
            return

        replacement.device, self.device = self.device, None
        self.pending.clear()
        self.closing = True
        wx.GetApp().SetTopWindow(replacement)
        if self.IsShown():
            replacement.Show()
            replacement.language.SetFocus()
        self.shutdown()
        if replacement.pending and replacement.live.Value:
            replacement.timer.StartOnce(280)
        return replacement

    def key(self, event):
        self.cancel_notice()
        if event.KeyCode == wx.WXK_F6:
            self.status.SetFocus()
            self.status.SelectAll()
        else:
            event.Skip()

    def page(self, title):
        self.panel = wx.ScrolledWindow(self.tabs, style=wx.TAB_TRAVERSAL | wx.VSCROLL)
        self.panel.SetScrollRate(0, 12)
        self.tabs.AddPage(self.panel, title)
        self.box = wx.BoxSizer(wx.VERTICAL)
        self.panel.SetSizer(self.box)

    def field(self, label, cls=wx.Choice, **kw):
        row = wx.BoxSizer(wx.HORIZONTAL)
        row.Add(wx.StaticText(self.panel, label=label), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 8)
        c = cls(self.panel, name=label, **kw)
        if hasattr(c, "SetAccessibleName"):
            c.SetAccessibleName(label)
        row.Add(c, 1)
        self.box.Add(row, 0, wx.EXPAND | wx.ALL, 3)
        return c

    def note(self, text):
        t = wx.StaticText(self.panel, label=text)
        t.Wrap(650)
        self.box.Add(t, 0, wx.ALL, 8)

    def check(self, label):
        c = wx.CheckBox(self.panel, label=label, name=label)
        self.box.Add(c, 0, wx.ALL, 4)
        return c

    def buttons(self, *actions):
        row = wx.WrapSizer()
        for label, action in actions:
            b = wx.Button(self.panel, label=label, name=label)
            b.Bind(wx.EVT_BUTTON, lambda e, fn=action: self.invoke(fn))
            row.Add(b, 0, wx.ALL, 3)
        self.box.Add(row, 0, wx.EXPAND)

    def invoke(self, fn):
        try:
            if self.busy and not (self.sending_live and fn == self.undo):
                return self.say(tr("busy"))
            fn()
        except Exception as ex:
            self.error(ex)

    def cancel_notice(self):
        if self.notice:
            self.notice.Stop()
            self.notice = None

    def set_speech(self, event):
        self.cancel_notice()
        flag = HOME.parent / "nvda-off"
        try:
            if self.direct.Value:
                flag.unlink(missing_ok=True)
            else:
                flag.parent.mkdir(parents=True, exist_ok=True)
                flag.touch()
        except OSError as ex:
            self.error(ex)

    def announce(self, text):
        self.cancel_notice()
        if not self.direct.Value or not self.IsShown() or not wx.GetApp().IsActive():
            return

        def deliver():
            self.notice = None
            if (
                not self.closing
                and self.direct.Value
                and wx.GetApp().IsActive()
                and wx.GetActiveWindow() == self
                and not self.status.HasFocus()
            ):
                self.speaker.speak(text)

        self.notice = wx.CallLater(180, deliver)

    def test_voice(self):
        self.cancel_notice()

        def result(ok):
            if not self.closing:
                self.say(self.speaker.result)
                if not ok:
                    wx.MessageBox(
                        tr("nvda_hint", self.speaker.result), tr("voice_test"), parent=self
                    )

        self.speaker.speak(tr("voice_sample"), result)

    def say(self, text, *, spoken=None):
        dirty = "".join(
            s for j, s in enumerate("ABC") if self.model.diff(range(16 * j, 16 * j + 13))
        )
        state = tr("live_on") if self.live.Value else tr("read_only")
        self.status.ChangeValue(tr("status_line", self.mode, state, dirty or tr("no_edits"), text))
        self.status.SetInsertionPoint(0)
        if spoken:
            self.announce(spoken)

    def error(self, ex):
        self.cancel_notice()
        self.say(str(ex))
        wx.MessageBox(str(ex) or repr(ex), tr("failed"), wx.OK | wx.ICON_ERROR, self)

    def confirm(self, text):
        return (
            wx.MessageBox(text, tr("confirm"), wx.YES_NO | wx.NO_DEFAULT | wx.ICON_QUESTION, self)
            == wx.YES
        )

    def run(self, fn, done, critical=False):
        self.busy = True
        self.say(tr("working"))

        def finish(future):
            self.busy = False
            self.sending_live = False
            self.freeze(False)
            if self.closing:
                self.shutdown()
                return
            try:
                done(future.result())
            except Exception as ex:
                if critical:
                    self.stop_live()
                    if self.device:
                        self.device.ready = False
                    self.mode = tr("check_connection")
                self.error(ex)
            if self.pending and not self.busy:
                self.timer.StartOnce(200)

        self.pool.submit(fn).add_done_callback(lambda f: wx.CallAfter(finish, f))

    def scan(self):
        def show(pair):
            for ctrl, names in zip((self.inp, self.out), pair):
                ctrl.SetItems(names)
                ctrl.SetSelection(cube.suggest(names))
            self.say(tr("port_count", len(pair[0]), len(pair[1])))

        self.run(cube.ports, show)

    def stop_live(self):
        self.timer.Stop()
        self.pending.clear()
        self.live.Value = False
        if self.device:
            self.device.enabled = False

    def disconnect(self):
        self.stop_live()
        d, self.device = self.device, None
        self.mode = tr("local")
        if d:
            self.run(
                d.io.close, lambda _: self.say(tr("disconnected"), spoken=tr("disconnected_voice"))
            )
        else:
            self.say(tr("disconnected"))

    def connect(self, sim=False):
        if self.device:
            raise ValueError(tr("disconnect_first"))
        names = self.inp.StringSelection, self.out.StringSelection
        if not sim and not all(names):
            raise ValueError(tr("select_ports"))
        if self.model.diff() and not self.confirm(tr("replace_local")):
            return
        timeout = self.timeout.Value
        self.freeze(True)

        def start():
            io = cube.MockMidiTransport() if sim else cube.RtMidiTransport(*names)
            self.device = cube.Device(io, timeout)
            try:
                return self.device.connect()
            except Exception:
                io.close()
                raise

        def connected(data):
            d = self.device
            chip = hex(d.chip) if d.chip is not None else "?"
            self.mode = tr("simulator") if sim else tr("device", d.name, chip)
            if data is None:
                self.say(tr("ac") if d.chip == 0x4FCE else tr("unknown"), spoken=tr("unsupported"))
                return
            self.model = cube.Editor(data)
            self.refresh(tr("connected"))
            self.announce(tr("simulator_ready") if sim else tr("connected_voice"))

        self.run(start, connected, True)

    def freeze(self, on):
        for i in (1, 2, 3):
            self.tabs.GetPage(i).Enable(not on)

    def require(self):
        if not self.device or not self.device.ready:
            raise ValueError(tr("connect_first"))
        return self.device

    @property
    def start(self):
        return 16 * self.slot.Selection

    def refresh(self, text=None, fields=None):
        if text is None:
            text = tr("local_editor")
        self.updating = True
        try:
            for i, c in enumerate(self.controls):
                if fields is not None and self.start + i not in fields:
                    continue
                v = self.model.data[self.start + i]
                if isinstance(c, wx.Choice):
                    c.SetSelection(v)
                else:
                    c.SetValue(bool(v) if i >= 10 else v)
        finally:
            self.updating = False
        self.say(text)

    def change(self, i):
        if self.updating:
            return
        c = self.controls[i]
        v = c.Selection if isinstance(c, wx.Choice) else int(c.Value)
        if isinstance(c, wx.SpinCtrl):
            raw = c.GetTextValue()
            if not raw.isascii() or not raw.isdigit() or int(raw) > cube.Guitar.limits[i]:
                return
            v = int(raw)
        k = self.start + i
        if self.model.data[k] != v:
            self.model.edit({k: v}, live=self.live.Value)
            self.stage({k: v})
            self.say(tr("changed"))

    def stage(self, changes):
        if self.live.Value:
            self.pending.update(changes)
            self.timer.StartOnce(280)

    def flush(self, e):
        if self.busy or not self.pending or not self.live.Value:
            return
        changes, self.pending = self.pending, {}
        d = self.require()
        self.sending_live = True
        self.run(lambda: d.live(changes), lambda _: self.say(tr("live_ack")), True)

    def toggle(self, e):
        if self.busy or not self.live.Value:
            self.stop_live()
            return self.say(tr("live_off"))
        try:
            d = self.require()
            if not self.confirm(tr("enable_live", self.mode)):
                return self.stop_live()
            d.enabled = True
            self.say(tr("live_enabled"))
        except Exception as ex:
            self.stop_live()
            self.error(ex)

    def undo(self, redo=False):
        changes, was_live = self.model.history(redo, self.slot.Selection)
        action = tr("redo") if redo else tr("undo")
        if not changes:
            return self.say(
                tr("empty_history", action, self.slot.StringSelection), spoken=tr("empty_voice")
            )
        if was_live and self.live.Value:
            self.stage(changes)
        else:
            action = tr("local_action", action)
        names = tr("separator").join(
            tr("field_value", self.labels[i % 16], v) for i, v in changes.items()
        )
        self.refresh(tr("history", action, self.slot.StringSelection, names), changes)
        self.announce(names if len(changes) == 1 else tr("changed_count", len(changes)))

    def revert(self):
        self.stop_live()
        self.model.edit({i: self.model.base[i] for i in self.model.diff()})
        self.refresh(tr("reverted"))
        self.announce(tr("reverted_voice"))

    def reset_live(self):
        d = self.require()
        if not self.live.Value:
            raise ValueError(tr("enable_first"))
        if self.confirm(tr("restore_prompt")):
            self.pending.clear()
            self.stage({i: d.original[i] for i in d.touched})

    def read(self, all_slots=False):
        d = self.require()
        s = slice(None) if all_slots else slice(self.start, self.start + 16)
        if not self.confirm(tr("read_prompt")):
            return
        self.stop_live()
        self.freeze(True)

        def apply(data):
            for attr in ("base", "data"):
                b = bytearray(getattr(self.model, attr))
                b[s] = data[s]
                setattr(self.model, attr, bytes(b))
            self.model.undo.clear()
            self.model.redo.clear()
            self.refresh(tr("loaded"))
            self.announce(
                tr("bank_loaded") if all_slots else tr("preset_loaded", self.slot.StringSelection)
            )

        self.run(d.read, apply, True)

    def describe(self, before, after):
        lines = []
        for i in cube.Guitar.offsets:
            x, y = before[i], after[i]
            if x != y:
                k = i % 16
                pct = tr("percentage", 100 * y / cube.Guitar.limits[k]) if k in range(1, 8) else ""
                lines.append(tr("comparison", "ABC"[i // 16], self.labels[k], x, y, pct))
        return "\n".join(lines) or tr("no_changes")

    def compare(self):
        details(tr("compare_title"), self.describe(self.model.base, self.model.data), self)

    def values(self):
        rows = []
        for k, name in enumerate(self.labels):
            value = self.model.data[self.start + k]
            pct = tr("value_percentage", 100 * value / cube.Guitar.limits[k]) if 1 <= k <= 7 else ""
            rows.append(tr("value", name, value, pct))
        details(tr("preset", self.slot.StringSelection), "\n".join(rows), self)

    def copy_slot(self):
        self.stop_live()
        self.model.edit(
            {16 * self.dest.Selection + i: self.model.data[self.start + i] for i in range(13)}
        )
        self.refresh(tr("copied", self.dest.StringSelection))
        self.announce(tr("copied", self.dest.StringSelection))

    def file(self, label, ext, write=False):
        style = wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT if write else wx.FD_OPEN | wx.FD_FILE_MUST_EXIST
        with wx.FileDialog(self, label, wildcard=f"{ext} (*.{ext})|*.{ext}", style=style) as f:
            if f.ShowModal() == wx.ID_OK:
                return Path(f.Path)

    def load(self, bank=False):
        p = self.file(tr("import_file"), "bank" if bank else "preset")
        if p:
            with p.open("rb") as f:
                b = cube.Guitar.validate(f.read(49), 48 if bank else 16)
            changes = (
                {i: b[i] for i in cube.Guitar.offsets}
                if bank
                else {self.start + i: b[i] for i in range(13)}
            )
            preview = cube.merge(self.model.data, changes)
            details(tr("preview_import"), self.describe(self.model.data, preview), self)
            if self.confirm(tr("apply_import")):
                self.stop_live()
                self.model.edit(changes)
                self.refresh(tr("imported"))
                self.announce(tr("import_done"))

    def export(self, bank):
        p = self.file(tr("export_file"), "bank" if bank else "preset", True)
        if p:
            p.write_bytes(
                self.model.data if bank else self.model.data[self.start : self.start + 16]
            )
            self.say(tr("exported", p), spoken=tr("export_done"))

    def backup(self):
        d = self.require()
        p = self.file(tr("backup_file"), "bank", True)
        if p:
            self.run(
                lambda: p.write_bytes(d.read()),
                lambda _: self.say(tr("backed_up"), spoken=tr("backed_up")),
            )

    def save(self):
        d = self.require()
        changes = self.model.diff()
        if not changes:
            return self.say(tr("no_changes"), spoken=tr("no_changes"))
        self.stop_live()
        self.freeze(True)
        d.enabled = True

        def review(plan):
            old, new, path = plan
            if not self.confirm(tr("save_prompt", self.mode, path, self.describe(old, new))):
                d.enabled = False
                return self.say(tr("cancelled"))
            self.freeze(True)
            self.run(lambda: d.commit(plan), saved, True)

        def saved(data):
            d.enabled = False
            self.model = cube.Editor(data)
            self.refresh(tr("saved"))
            wx.MessageBox(tr("saved_message", self.mode), tr("app"), parent=self)

        self.run(lambda: d.prepare(changes, HOME), review, True)

    def wav(self):
        p = self.file(tr("open_wav"), "wav")

        def preview(result):
            samples, text = result
            details(tr("preview_ir"), text, self)
            out = self.file(tr("save_wav"), "wav", True)
            if out:
                ir.save(out, samples)
                self.say(tr("wav_saved"), spoken=tr("wav_saved"))

        if p:
            self.run(lambda: ir.convert(p), preview)

    def sector(self):
        d = self.require()
        index = self.irslot.Selection
        p = self.file(tr("raw_sector"), "bin", True)
        if p:
            self.run(
                lambda: p.write_bytes(d.sector(index)),
                lambda _: self.say(tr("sector_saved"), spoken=tr("ir_done")),
            )

    def about(self):
        details(tr("about"), tr("about_text", self.Title), self)

    def diagnostics(self):
        d = self.device
        if d and isinstance(d.io, cube.RtMidiTransport):
            names = d.io.selected
        else:
            names = self.inp.StringSelection, self.out.StringSelection
        details(
            tr("diagnostics"),
            self.Title
            + "\n"
            + self.status.Value
            + "\n"
            + self.speaker.result
            + "\n"
            + "\n".join(names)
            + tr("unknown_firmware")
            + ("\n".join(d.log) if d else ""),
            self,
        )

    def help(self):
        details(tr("help"), tr("help_text"), self)

    def cancel(self):
        if self.device and self.busy:
            self.device.cancel.set()
            self.stop_live()
            self.say(tr("cancelled_check"))
        elif self.pending:
            self.stop_live()
            self.say(tr("queue_cancelled"))

    def close(self, event):
        if not self.closing and self.model.diff() and not self.confirm(tr("close_prompt")):
            return
        self.closing = True
        self.stop_live()
        if self.busy:
            if self.device:
                self.device.cancel.set()
        else:
            self.shutdown()

    def shutdown(self):
        self.cancel_notice()
        self.speaker.close()
        if self.device:
            self.pool.submit(self.device.io.close)
        self.pool.shutdown(wait=False)
        self.Destroy()


if __name__ == "__main__":
    app = wx.App(False)
    win = Window()
    if "--smoke-test" in sys.argv:
        import smoke

        smoke.run(app, win)
        sys.exit(0)
    win.Show()
    app.MainLoop()
