"""Speaks every line in talk/folk.gd that has no recording yet, and removes those that nobody says any more. From the repo root:

    godot --headless --xr-mode off --script tools/speech.gd && <python with kokoro-onnx> tools/speech.py <folder of the model>

The voices are stock ones of Kokoro-82M (Apache 2.0). They hold the place of better ones: a recording of the same name does.
"""

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from kokoro_onnx import Kokoro
from scipy import signal

# Which voice, how fast, and how much lower than it comes.
WHO = {"innkeeper": ("bf_isabella", 0.93, 0.96), "herbalist": ("bf_lily", 0.96, 1.0), "farmer": ("bm_fable", 0.95, 0.96), "smith": ("bm_george", 0.94, 0.91), "butcher": ("bm_lewis", 1.0, 0.96), "landlord": ("bm_daniel", 0.96, 0.89), "drover": ("bm_lewis", 0.90, 0.88), "tanner": ("am_michael", 0.98, 0.94),
       "breadwife": ("bf_emma", 1.0, 0.98), "goodwife": ("bf_alice", 1.0, 1.02), "matron": ("bf_lily", 0.92, 0.92), "clothier": ("bm_daniel", 1.0, 1.0), "grower": ("bm_fable", 0.96, 0.91), "loader": ("bm_lewis", 1.04, 1.05), "tenant": ("bm_george", 1.04, 1.0), "elder": ("bm_fable", 0.86, 0.93),
       "maid": ("bf_emma", 1.04, 1.04), "carter": ("am_michael", 0.96, 0.91), "widow": ("bf_alice", 0.90, 0.93), "oldman": ("bm_fable", 0.88, 0.89), "guard_a": ("bm_daniel", 0.98, 0.88), "guard_b": ("am_michael", 1.02, 1.0),
       "watch_a": ("bm_george", 0.98, 0.86), "watch_b": ("bm_lewis", 1.0, 0.92), "watch_c": ("bm_daniel", 1.0, 0.93), "watch_d": ("bm_fable", 1.0, 0.87),
       "bandit_a": ("am_onyx", 1.02, 0.90), "bandit_b": ("bm_daniel", 1.05, 0.95), "bandit_c": ("bm_lewis", 1.08, 1.03), "bandit_d": ("am_michael", 0.98, 0.88)}
OUT = Path("talk/voice")


def main():
    model = Path(sys.argv[1])
    lines = json.loads(Path("tools/cache/lines.json").read_text())
    OUT.mkdir(exist_ok=True)
    wanted = {Path(p.removeprefix("res://")): v for p, v in lines.items()}
    for f in OUT.glob("*.ogg"):
        if f not in wanted:
            f.unlink()
            f.with_suffix(".ogg.import").unlink(missing_ok=True)
    k = None
    for f, (who, words) in wanted.items():
        if f.exists():
            continue
        k = k or Kokoro(str(model / "kokoro-v1.0.onnx"), str(model / "voices-v1.0.bin"))
        voice, speed, low = WHO[who]
        x, sr = k.create(words, voice=voice, speed=speed / low, lang="en-gb")
        loud = np.where(np.abs(x) > 0.01)[0]
        x = x[max(0, loud[0] - 400) : loud[-1] + 2400].astype(float)
        x = signal.sosfiltfilt(signal.butter(2, 70, "high", fs=sr, output="sos"), x)
        said = x[np.abs(x) > 0.02]
        x = np.tanh(x / np.sqrt((said**2).mean()) * 0.16 * 1.1) / 1.1
        x[-1200:] *= np.linspace(1, 0, 1200)
        # Played a little slower it is a little lower.
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(round(sr * low)), "-ac", "1", "-i", "-", "-ar", "24000", "-c:a", "libvorbis", "-q:a", "4", str(f)], input=x.astype(np.float32).tobytes(), check=True)
        print("%5.1f s  %-10s %s" % (len(x) / sr / low, who, words), flush=True)


if __name__ == "__main__":
    main()
