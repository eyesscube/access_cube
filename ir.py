import math

from localization import tr


def convert(path):
    import numpy as np
    from scipy.io import wavfile
    from scipy.signal import resample_poly

    rate, raw = wavfile.read(path)
    if not 1000 <= rate <= 384000 or not len(raw) or len(raw) > rate * 30:
        raise ValueError(tr("wav_duration"))
    if raw.ndim != 1:
        raise ValueError(tr("wav_mono"))
    samples = raw.astype(float)
    if raw.dtype.kind == "u":
        samples = (samples - 128) / 128
    elif raw.dtype.kind == "i":
        samples /= 2 ** (raw.itemsize * 8 - 1)
    if not np.isfinite(samples).all() or abs(samples).max() > 1:
        raise ValueError(tr("wav_invalid"))
    g = math.gcd(rate, 48000)
    y = resample_poly(samples, 48000 // g, rate // g)[:512]
    if abs(y).max() > 1:
        raise ValueError(tr("wav_level"))
    out = np.zeros(512, dtype="<f4")
    out[: len(y)] = y
    return out, tr("wav_info", rate, len(raw), raw.dtype, abs(out).max(), out[:8])


def save(path, samples):
    from scipy.io import wavfile

    wavfile.write(path, 48000, samples)
