import queue
import re
import time
from collections import deque
from datetime import datetime
from threading import Event

from localization import tr


class Guitar:
    chip = 0x4F06
    selector = 5
    ram = 0x80000000
    stride = 16
    limits = (8, 7, 15, 15, 127, 127, 31, 118, 15, 8, 1, 1, 1)
    offsets = tuple(s + i for s in (0, 16, 32) for i in range(13))

    @classmethod
    def validate(cls, data, size=48):
        if len(data) != size or size not in (16, 48):
            raise ValueError(tr("bad_size"))
        for i, v in enumerate(data):
            if i in cls.offsets and v > cls.limits[i % cls.stride]:
                raise ValueError(tr("bad_value", i, v))
        return bytes(data)


def merge(base, changes):
    result = bytearray(Guitar.validate(base))
    for i, v in changes.items():
        if i not in Guitar.offsets:
            raise ValueError(tr("bad_offset"))
        result[i] = v
    return Guitar.validate(result)


class Editor:
    def __init__(self, data):
        self.base = self.data = Guitar.validate(data)
        self.undo, self.redo = [], []

    def edit(self, changes, live=False):
        data = merge(self.data, changes)
        if data != self.data:
            for slot in range(3):
                delta = {
                    i: (self.data[i], data[i])
                    for i in changes
                    if i // 16 == slot and self.data[i] != data[i]
                }
                if delta:
                    self.undo.append((slot, delta, live))
                    self.redo[:] = [item for item in self.redo if item[0] != slot]
            self.data = data

    def history(self, redo=False, slot=None):
        src, dst = (self.redo, self.undo) if redo else (self.undo, self.redo)
        for j in range(len(src) - 1, -1, -1):
            entry = src[j]
            if slot is not None and entry[0] != slot:
                continue
            changes = {i: pair[int(redo)] for i, pair in entry[1].items()}
            self.data = merge(self.data, changes)
            dst.append(src.pop(j))
            return changes, entry[2]
        return {}, False

    def diff(self, indices=Guitar.offsets):
        return {i: self.data[i] for i in indices if self.data[i] != self.base[i]}


def pack(raw):
    value = int.from_bytes(raw, "little")
    return bytes((value >> shift) & 127 for shift in range(0, len(raw) * 8, 7))


def unpack(body):
    if any(x > 127 for x in body):
        raise ValueError(tr("sysex_bits"))
    value = sum(x << (7 * i) for i, x in enumerate(body))
    size = len(body) * 7 // 8
    if value >> (8 * size) or (8 * size + 6) // 7 != len(body):
        raise ValueError(tr("padding"))
    return value.to_bytes(size, "little")


def packet(cmd, content=b""):
    raw = b"\x00Y" + bytes([cmd]) + len(content).to_bytes(3, "little") + content
    return b"\xf0" + pack(raw + bytes([~sum(content) & 255])) + b"\xf7"


def decode(frame):
    if len(frame) < 10 or frame[0] != 240 or frame[-1] != 247:
        raise ValueError(tr("frame"))
    raw = unpack(frame[1:-1])
    if raw[:2] != b"\x00Y" or int.from_bytes(raw[3:6], "little") != len(raw) - 7:
        raise ValueError(tr("header"))
    if sum(raw[6:]) % 256 != 255:
        raise ValueError(tr("checksum"))
    return raw[2], raw[6:-1]


def region(mem, addr, n):
    return bytes([mem]) + addr.to_bytes(4, "little") + n.to_bytes(3, "little")


INFO = region(0, 0x2100, 20)
BANK = region(Guitar.selector, 0, 48)
IDENTITY = b"SINCO-CubeBaby     " + bytes([1, 19, 20, 21, 22, 23, 24, 25])
SAMPLE = bytes.fromhex(
    "05030306056405070808010101000000050304064173185008080101010000000600030a59440b0a0805010101000000"
)


def ports():
    import rtmidi

    return rtmidi.MidiIn().get_ports(), rtmidi.MidiOut().get_ports()


def suggest(names):
    return next(
        (i for i, s in enumerate(names) if re.search(r"cube[ -]*baby|cuvave|m-vave", s, re.I)), -1
    )


class RtMidiTransport:
    def __init__(self, incoming, outgoing):
        import rtmidi

        self.rx = queue.Queue()
        self.source, self.target = rtmidi.MidiIn(), rtmidi.MidiOut()
        self.selected = incoming, outgoing
        try:
            self.source.ignore_types(sysex=False, timing=True, active_sense=True)
            self.source.set_callback(self.receive)
            for device, name in zip((self.source, self.target), self.selected):
                device.open_port(device.get_ports().index(name))
        except Exception:
            self.close()
            raise

    def receive(self, event, _):
        data = bytes(event[0])
        if data and not 0x80 <= data[0] < 0xF0:
            self.rx.put(data)

    def send(self, frame):
        for device, name in zip((self.source, self.target), self.selected):
            if not device.is_port_open() or name not in device.get_ports():
                raise ConnectionError(tr("port_lost"))
        self.target.send_message(list(frame))

    def close(self):
        try:
            self.source.close_port()
        finally:
            self.target.close_port()


class ReplayMidiTransport:
    def __init__(self, pairs):
        self.script = iter(pairs)
        self.rx = queue.Queue()

    def send(self, frame):
        expected, chunks = next(self.script)
        if expected != frame:
            raise ValueError(tr("replay_mismatch"))
        for chunk in chunks:
            self.rx.put(chunk)

    def close(self):
        pass


class MockMidiTransport(ReplayMidiTransport):
    def __init__(self, bank=SAMPLE, chip=Guitar.chip):
        super().__init__([])
        self.bank = self.live = Guitar.validate(bank)
        self.chip = chip
        self.sent = []

    def send(self, frame):
        self.sent.append(frame)
        cmd, body = decode(frame)
        if cmd == 17 and not body:
            answer = IDENTITY
        elif cmd == 35 and body == INFO:
            answer = INFO + bytes(4) + self.chip.to_bytes(4, "little") + bytes(12)
        elif cmd == 35 and body == BANK:
            answer = BANK + self.bank
        elif cmd == 34:
            i = int.from_bytes(body[1:5], "little") - Guitar.ram
            if body[:8] == BANK:
                self.bank = Guitar.validate(body[8:])
            elif (
                i in Guitar.offsets and body[:8] == region(5, Guitar.ram + i, 1) and len(body) == 9
            ):
                self.live = merge(self.live, {i: body[-1]})
            else:
                raise ValueError(tr("mock_address"))
            cmd, answer = 0, b"\0"
        else:
            raise ValueError(tr("mock_scope"))
        reply = packet(cmd, answer)
        self.rx.put(reply[:4])
        self.rx.put(reply[4:])


class Device:
    def __init__(self, transport, timeout=2):
        self.io, self.timeout = transport, timeout
        self.cancel = Event()
        self.ready = self.enabled = False
        self.chip = None
        self.log = deque(maxlen=1000)

    def request(self, cmd, body=b""):
        if cmd == 34:
            self.guard()
            offset = int.from_bytes(body[1:5], "little") - Guitar.ram
            if body[:8] == BANK and getattr(self, "_approved", None) == body[8:]:
                self._approved = None
                Guitar.validate(body[8:])
            elif (
                len(body) == 9
                and offset in Guitar.offsets
                and body[:8] == region(Guitar.selector, Guitar.ram + offset, 1)
            ):
                merge(self.original, {offset: body[8]})
            else:
                raise PermissionError(tr("write_denied"))
        elif cmd not in (17, 35):
            raise PermissionError(tr("command_denied"))
        if self.cancel.is_set():
            raise InterruptedError(tr("cancelled"))
        while not self.io.rx.empty():
            self.log.append(tr("stale_rx") + self.io.rx.get_nowait().hex())
        tx = packet(cmd, body)
        self.log.append(tr("tx") + tx.hex())
        self.io.send(tx)
        deadline = time.monotonic() + self.timeout
        buf = bytearray()
        while time.monotonic() < deadline:
            if self.cancel.is_set():
                raise InterruptedError(tr("cancelled"))
            try:
                chunk = self.io.rx.get(timeout=0.03)
            except queue.Empty:
                continue
            for x in chunk:
                if x >= 248:
                    continue
                if x == 240:
                    if buf:
                        raise ValueError(tr("truncated"))
                    buf.append(x)
                elif buf:
                    buf.append(x)
                    if len(buf) > 512:
                        raise ValueError(tr("oversize"))
                    if x != 247:
                        continue
                    self.log.append(tr("rx") + buf.hex())
                    kind, data = decode(buf)
                    buf.clear()
                    if kind == 0:
                        if cmd == 34 and data == b"\0":
                            return
                        raise IOError(tr("unexpected_ack") + data.hex())
                    if kind == cmd == 17 and data:
                        return data
                    if kind == cmd == 35 and data[:8] == body:
                        if len(data) != 8 + int.from_bytes(body[5:], "little"):
                            raise ValueError(tr("bad_response"))
                        return data[8:]
        raise TimeoutError(tr("no_response", len(buf)))

    def identify(self):
        identity = self.request(17)
        self.name = identity[:19].decode("ascii", "replace").strip()
        if identity != IDENTITY:
            return None
        info = self.request(35, INFO)
        self.chip = int.from_bytes(info[4:8], "little")
        self.info = info
        return self.chip

    def connect(self):
        self.ready = self.enabled = False
        if self.identify() == Guitar.chip:
            self.original = self.read()
            self.touched = set()
            self.ready = True
            return self.original

    def read(self):
        return Guitar.validate(self.request(35, BANK))

    def guard(self):
        if not self.ready or not self.enabled or self.chip != Guitar.chip:
            raise PermissionError(tr("locked"))

    def live(self, changes):
        self.guard()
        merge(self.original, changes)
        for i, v in changes.items():
            self.touched.add(i)
            try:
                self.request(34, region(5, Guitar.ram + i, 1) + bytes([v]))
            except TimeoutError:
                self.enabled = False
                self.read()
                raise TimeoutError(tr("live_timeout"))

    def prepare(self, changes, folder):
        self.guard()
        if self.identify() != Guitar.chip:
            raise PermissionError(tr("changed_profile"))
        old = self.read()
        new = merge(old, changes)
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / datetime.now().strftime("%Y%m%d-%H%M%S-%f.bank")
        with path.open("xb") as f:
            f.write(old)
        if path.read_bytes() != old:
            raise IOError(tr("bad_backup"))
        self._plan = (old, new, path)
        return self._plan

    def commit(self, plan):
        self.guard()
        if plan is not getattr(self, "_plan", None):
            raise IOError(tr("new_backup"))
        self._plan = None
        old, new, path = plan
        if self.identify() != Guitar.chip or self.read() != old or path.read_bytes() != old:
            raise IOError(tr("stale_plan"))
        if merge(old, {i: new[i] for i in Guitar.offsets}) != new:
            raise ValueError(tr("reserved"))
        self._approved = new
        try:
            self.request(34, BANK + new)
        except TimeoutError:
            self.log.append(tr("ack_timeout"))
        finally:
            self._approved = None
        if self.read() != new:
            raise IOError(tr("verify_failed") + str(path))
        return new

    def sector(self, index):
        if (
            not self.ready
            or not 0 <= index < 8
            or int.from_bytes(self.info[16:], "little") != 0x69000
        ):
            raise PermissionError(tr("ir_unknown"))
        start = 0x69000 + index * 4096
        return b"".join(
            self.request(35, region(0, start + i, min(113, 4096 - i))) for i in range(0, 4096, 113)
        )
