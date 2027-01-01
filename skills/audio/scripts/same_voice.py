"""Measures whether recordings are the same person: voice print and pitch of every line against a reference.

    python kit.py run same_voice REF.wav LINE.wav [LINE.wav ...] --others OTHER.wav [OTHER.wav ...] [--json OUT.json]

    REF       the recording from which the narration was made
    --others  two or more OTHER people of the same kind: the takes of narrate_audition that were not chosen. They are
              the ruler: 100 = the reference itself, 0 = as far away as another person

Reading it: a narration by one person lies far above 0 in every line, and its pitch within about one half tone. A line
below 20, or more than two half tones away, is marked LISTEN. Whispering and shouting look like somebody else.

Voice prints come from the speaker encoder of Qwen3-TTS Base (ECAPA-TDNN). Processor only, about 0.2 s a recording. It
is for checking one's own narration, not for finding out who somebody is.

As a module: prints([files]) gives one unit vector for each file.
"""

# kit: runs=voice needs=qwen3-tts-base card=no test=test_same_voice slow=60s from=qwen3-tts

import json
import os
import sys

import numpy as np
import soundfile as sf

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit


def encoder():
    from qwen_tts.core.models.configuration_qwen3_tts import Qwen3TTSSpeakerEncoderConfig
    from qwen_tts.core.models.modeling_qwen3_tts import Qwen3TTSSpeakerEncoder
    from safetensors import safe_open
    with open(moviekit.store("qwen3-tts-base", "config.json"), encoding="utf-8") as f:
        c = json.load(f)["speaker_encoder_config"]
    e = Qwen3TTSSpeakerEncoder(Qwen3TTSSpeakerEncoderConfig(**c)).float().eval()
    k = "speaker_encoder."
    with safe_open(moviekit.store("qwen3-tts-base", "model.safetensors"), "pt") as f:
        e.load_state_dict({q[len(k):]: f.get_tensor(q).float() for q in f.keys() if q.startswith(k)})
    return e


def speech(f):
    """only where somebody speaks, always equally loud, 24 kHz"""
    import librosa
    x, sr = sf.read(f, dtype="float32")
    x = x.mean(1) if x.ndim > 1 else x
    x = librosa.resample(x, orig_sr=sr, target_sr=24000) if sr != 24000 else x
    x = x[np.convolve(np.abs(x), np.ones(2400) / 2400, "same") > .02 * np.abs(x).max()]
    return (x * (.08 / (np.sqrt(np.mean(x ** 2)) + 1e-9))).astype(np.float32)


def prints(files, e=None):
    import torch
    from qwen_tts.core.models.modeling_qwen3_tts import mel_spectrogram
    torch.set_num_threads(4)
    e, V = e or encoder(), []
    with torch.inference_mode():
        for f in files:
            x = torch.from_numpy(speech(f)).unsqueeze(0)
            mel = mel_spectrogram(x, n_fft=1024, num_mels=128, sampling_rate=24000, hop_size=256, win_size=1024, fmin=0,
                                  fmax=12000).transpose(1, 2)
            v = e(mel)[0].numpy()
            V.append(v / np.linalg.norm(v))
    return np.array(V)


def pitch(f):
    """middle pitch of the voice in Hz"""
    import librosa
    y = librosa.resample(speech(f), orig_sr=24000, target_sr=16000)
    f0 = librosa.yin(y, fmin=60, fmax=400, sr=16000, frame_length=1024, hop_length=256)
    e = librosa.feature.rms(y=y, frame_length=1024, hop_length=256)[0]
    k = min(len(f0), len(e))
    return float(np.median(f0[:k][e[:k] > .15 * e.max()]))


def compare(ref, lines, others):
    """[(file, same 0 to 100, half tones from the reference)]"""
    V = prints([ref, *others, *lines])
    d = lambda a: np.sqrt(np.maximum(2 - 2 * a @ V[0], 0))
    far, n = float(np.median(d(V[1:1 + len(others)]))), 1 + len(others)
    p = pitch(ref)
    return [(f, float(100 * (1 - q / far)), float(12 * np.log2(pitch(f) / p))) for f, q in zip(lines, d(V[n:]))]


def main():
    a = sys.argv[1:]
    if "--others" not in a or a.index("--others") < 2:
        sys.exit(__doc__)
    out = a[a.index("--json") + 1] if "--json" in a else None
    a = [q for i, q in enumerate(a) if q != "--json" and (not i or a[i - 1] != "--json")]
    k = a.index("--others")
    R = compare(a[0], a[1:k], a[k + 1:])
    for f, s, h in R:
        print("%-44s same %4.0f   pitch %+5.1f half tones%s" % (os.path.basename(f)[-44:], s, h,
                                                              "   LISTEN" if s < 20 or abs(h) > 2 else ""))
    S = [q[1] for q in R]
    print("%d recordings: middle %.0f, lowest %.0f (100 = the reference itself, 0 = another person)" % (
        len(R), np.median(S), min(S)))
    if out:
        with open(out, "w", encoding="utf-8", newline="\n") as f:
            json.dump([dict(file=f, same=round(s, 1), half=round(h, 2)) for f, s, h in R], f, indent=1)


if __name__ == "__main__":
    main()
