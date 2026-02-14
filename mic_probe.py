from __future__ import annotations

import argparse
import math
import sys
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class ProbeResult:
    index: int
    name: str
    ok: bool
    note: str
    rms: float | None = None
    peak: float | None = None


def probe_device(index: int, *, samplerate: int, seconds: float) -> ProbeResult:
    import sounddevice as sd

    dev = sd.query_devices(index)
    name = str(dev.get("name", f"device-{index}"))
    try:
        sd.check_input_settings(device=index, channels=1, samplerate=samplerate, dtype="float32")
    except Exception as e:
        return ProbeResult(index=index, name=name, ok=False, note=f"check_input_settings failed: {e}")

    try:
        frames = int(max(1, round(seconds * samplerate)))
        audio = sd.rec(
            frames=frames,
            samplerate=samplerate,
            channels=1,
            dtype="float32",
            device=index,
            blocking=True,
        )
        audio = np.asarray(audio).reshape(-1)
        if audio.size == 0:
            return ProbeResult(index=index, name=name, ok=False, note="recorded 0 frames")
        rms = float(np.sqrt(np.mean(np.square(audio))))
        peak = float(np.max(np.abs(audio)))
        if not math.isfinite(rms) or not math.isfinite(peak):
            return ProbeResult(index=index, name=name, ok=False, note="non-finite audio stats")
        return ProbeResult(index=index, name=name, ok=True, note="ok", rms=rms, peak=peak)
    except Exception as e:
        return ProbeResult(index=index, name=name, ok=False, note=f"record failed: {e}")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="mic_probe")
    p.add_argument("--samplerate", type=int, default=16000)
    p.add_argument("--seconds", type=float, default=0.5)
    p.add_argument("--device", type=int, default=None, help="probe only this device index")
    args = p.parse_args(argv)

    import sounddevice as sd

    indices: list[int] = []
    if args.device is not None:
        indices = [int(args.device)]
    else:
        for i, dev in enumerate(sd.query_devices()):
            if int(dev.get("max_input_channels", 0)) > 0:
                indices.append(i)

    print(f"Probing {len(indices)} input device(s) at {args.samplerate} Hz, {args.seconds:.2f}s...", file=sys.stderr)
    print("Tip: speak during the probe to see RMS/peak change.", file=sys.stderr)

    results: list[ProbeResult] = []
    for idx in indices:
        r = probe_device(idx, samplerate=int(args.samplerate), seconds=float(args.seconds))
        results.append(r)

    # Print in a stable, easy-to-copy format.
    for r in results:
        if r.ok:
            print(f"{r.index}: OK  rms={r.rms:.6f} peak={r.peak:.6f}  {r.name}")
        else:
            print(f"{r.index}: BAD {r.note}  {r.name}")

    # Exit non-zero if all bad when probing multiple.
    if args.device is None and not any(r.ok for r in results):
        return 2
    if args.device is not None and not results[0].ok:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

