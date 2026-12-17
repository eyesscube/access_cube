import json
import tempfile
import unittest
from pathlib import Path

import ir
from cube import (
    BANK,
    SAMPLE,
    Device,
    Editor,
    Guitar,
    MockMidiTransport,
    ReplayMidiTransport,
    decode,
    merge,
    pack,
    packet,
    region,
    unpack,
)


def wire(s):
    return bytes.fromhex(s)


class Protocol(unittest.TestCase):
    def test_external(self):
        frame = wire("F0 00 32 09 49 00 00 40 02 00 00 00 00 18 00 00 00 01 70 01 F7")
        raw = wire("00 59 22 09 00 00 05 00 00 00 80 01 00 00 01 78")
        self.assertEqual(unpack(frame[1:-1]), raw)
        self.assertEqual(pack(raw), frame[1:-1])
        self.assertEqual(packet(*decode(frame)), frame)
        self.assertEqual(
            packet(34, region(5, 0x80000005, 1) + b"d"),
            wire("f000320949000040020500000018000000642000f7"),
        )

    def test_capture(self):
        pairs = [
            (
                "f0003245000000407ff7",
                "f00032455801004029491c0d7a5465503a624a090a262c1e10204000011260040a152c5c40114307f7",
            ),
            (
                "f000320d410000000000420000400200004a01f7",
                "f000320d6101000000004200004002000001000000606013000000001800000000060000006900406af7",
            ),
            (
                "f000320d410000400200000000000600004a01f7",
                "f000320d4103004002000000000006000005060c305060580207102008102000000000141840404120733040420021400001000000600040010a32115a20014202010204000000000ef7",
            ),
            ("f000320949000040020100000018000000056601f7", "f000320108000000007f01f7"),
        ]
        d = Device(
            ReplayMidiTransport(
                (wire(x), [b"\x90\x40\x30", wire(y)[:2], wire(y)[2:]]) for x, y in pairs
            )
        )
        self.assertEqual(len(d.connect()), 48)
        self.assertEqual(d.chip, 0x4F06)
        d.enabled = True
        d.live({1: 5})

    def test_upstream(self):
        folder = Path("research/cubecontrol/test/fixtures/captures")
        if not folder.exists():
            self.skipTest("CubeControl checkout required")
        n = 0
        for path in folder.glob("*.jsonl"):
            for line in path.read_text().splitlines():
                msg = json.loads(line)
                if "dataHex" in msg:
                    frame = wire(msg["dataHex"])
                    self.assertEqual(packet(*decode(frame)), frame)
                    n += 1
        self.assertGreater(n, 100)
        print("Capture frames", n)

    def test_write_boundary(self):
        io = MockMidiTransport()
        d = Device(io)
        d.connect()
        d.enabled = True
        for cmd, body in [
            (33, bytes(5)),
            (36, bytes(9)),
            (34, BANK + SAMPLE),
            (34, region(0, 0x69000, 1) + b"a"),
            (34, region(5, Guitar.ram + 15, 1) + b"a"),
        ]:
            with self.assertRaises(PermissionError):
                d.request(cmd, body)
        self.assertEqual(len(io.sent), 3)

    def test_ir_addresses(self):
        class Synthetic(MockMidiTransport):
            def send(self, frame):
                kind, data = decode(frame)
                if kind == 35 and data[0] == 0 and data[1:5] != bytes.fromhex("00210000"):
                    self.sent.append(frame)
                    self.rx.put(packet(kind, data + bytes(data[5])))
                else:
                    super().send(frame)

        io = Synthetic()
        d = Device(io)
        d.connect()
        d.info = bytes(16) + (0x69000).to_bytes(4, "little")
        self.assertEqual(len(d.sector(7)), 4096)
        self.assertEqual(decode(io.sent[3])[1], region(0, 0x70000, 113))
        self.assertEqual(decode(io.sent[-1])[1], region(0, 0x70000 + 4068, 28))
        with self.assertRaises(PermissionError):
            d.sector(8)

    def test_bank_changed_before_confirmation(self):
        io = MockMidiTransport()
        d = Device(io)
        d.connect()
        d.enabled = True
        with tempfile.TemporaryDirectory() as folder:
            plan = d.prepare({1: 1}, Path(folder))
            io.bank = merge(io.bank, {2: 6})
            with self.assertRaises(IOError):
                d.commit(plan)
            self.assertFalse(any(decode(x)[0] == 34 for x in io.sent))

    def test_malformed(self):
        for raw in ["005911000000fe", "015911000000ff", "005911010000ff"]:
            with self.assertRaises(ValueError):
                decode(b"\xf0" + pack(wire(raw)) + b"\xf7")
        for frame in [
            packet(17)[:-1],
            packet(17)[:-1] + b"\0\xf7",
            b"\xf0" + bytes([128]) * 10 + b"\xf7",
        ]:
            with self.assertRaises(ValueError):
                decode(frame)

    def test_profiles(self):
        for chip in [0x4FCE, 0, 0xFFFF, Guitar.chip]:
            io = MockMidiTransport(chip=chip)
            d = Device(io)
            d.connect()
            d.enabled = chip != Guitar.chip
            with self.assertRaises(PermissionError):
                d.live({1: 2})
            self.assertFalse(any(decode(x)[0] == 34 for x in io.sent))

    def test_preserve(self):
        raw = bytearray(SAMPLE)
        raw[13:16] = b"\xaa\xff\x87"
        e = Editor(raw)
        self.assertEqual(e.data, raw)
        e.edit({17: 2})
        e.history()
        self.assertEqual(e.data, raw)
        e.history(True)
        self.assertEqual(e.diff(), {17: 2})
        for i in (-1, 13, 14, 15, 29, 47, 48):
            with self.assertRaises(ValueError):
                merge(raw, {i: 0})
        for i in Guitar.offsets:
            with self.assertRaises(ValueError):
                merge(raw, {i: Guitar.limits[i % 16] + 1})
        io = MockMidiTransport(raw)
        d = Device(io)
        d.connect()
        d.enabled = True
        d.live(e.diff())
        self.assertEqual(io.bank, raw)
        self.assertEqual(io.live, e.data)
        with tempfile.TemporaryDirectory() as folder:
            plan = d.prepare(e.diff(), Path(folder))
            self.assertEqual(plan[2].read_bytes(), raw)
            self.assertEqual(d.commit(plan), e.data)
            with self.assertRaises(IOError):
                d.commit(plan)

    def test_lost_ack(self):
        class Drop(MockMidiTransport):
            def send(self, frame):
                super().send(frame)
                if decode(frame)[0] == 34:
                    self.rx.get()
                    self.rx.get()

        io = Drop()
        d = Device(io, 0.02)
        d.connect()
        d.enabled = True
        with tempfile.TemporaryDirectory() as folder:
            plan = d.prepare({1: 7}, Path(folder))
            self.assertEqual(d.commit(plan)[1], 7)
        self.assertEqual(sum(decode(x)[0] == 34 for x in io.sent), 1)
        with self.assertRaises(TimeoutError):
            d.live({1: 3})
        self.assertFalse(d.enabled)
        d.cancel.set()
        with self.assertRaises(InterruptedError):
            d.read()

    def test_wrong_readback(self):
        class Ignore(MockMidiTransport):
            def send(self, frame):
                super().send(frame)
                self.bank = SAMPLE

        d = Device(Ignore())
        d.connect()
        d.enabled = True
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(IOError):
                d.commit(d.prepare({1: 1}, Path(folder)))

    def test_ir(self):
        import numpy as np
        from scipy.io import wavfile

        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "a.wav"
            wavfile.write(p, 44100, np.ones(32, dtype=np.int16))
            samples, _ = ir.convert(p)
            self.assertEqual(samples.nbytes, 2048)
            self.assertEqual(samples[-1], 0)
            ir.save(p, samples)
            self.assertEqual(wavfile.read(p)[0], 48000)
            for bad in [np.zeros((20, 2)), np.array([float("nan")])]:
                wavfile.write(p, 48000, bad)
                with self.assertRaises(ValueError):
                    ir.convert(p)


if __name__ == "__main__":
    unittest.main()
