"""Writes down every word of a filmed talk with the moment at which it is spoken: the first step of `talk`, which cuts
the clip by its words.

    python kit.py run talk_words CLIP.mp4 WORDS.json [--language en] [--hint "names, rare words"]
          any film or sound file. Whisper large v3 turbo on the processor, about 4 GB of main memory (waits for it like
          `spoken`); half a minute to begin, then about as long as the talk itself

Whisper likes to tidy up: it leaves out many an "um" and a word said twice, and it invents words where nobody speaks.
That is why `talk page` lays the real loudness beside it and shows places where something sounds that is not written.
Read the words against the clip where names, numbers and rare words come; --hint helps with them.
Measured with two built-in voices, 59 words whose places were known: after `talk` has moved each edge to the quietest
moment beside it, 56 of 57 edges lay between the right words. People speak less clearly: `talk proof`.
"""

# kit: runs=voice needs=whisper-turbo card=no test=test_talk_words from=whisper

import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import numpy as np

SR = 16000
EARLY = .13  # so much too early are Whisper's moments (59 words of two voices: .13 in the middle, .05 to and fro)


def sound(path):
    r = subprocess.run([moviekit.tool("ffmpeg"), "-v", "error", "-nostdin", "-i", path, "-vn", "-ac", "1", "-ar", str(SR),
            "-f", "f32le", "-"], capture_output=True)
    if r.returncode or not len(r.stdout):
        sys.exit("no sound in %s: %s" % (path, r.stderr.decode("utf-8", "replace")[-300:]))
    return np.frombuffer(r.stdout, np.float32).copy()


def pieces(x, most=27.):
    """cuts a long sound at its quietest moments, so that no word is cut in two: [(from, to)] in samples"""
    n = len(x) // 160
    e = np.sqrt((x[:n * 160].reshape(n, 160) ** 2).mean(1)) if n else np.zeros(1)
    e = np.convolve(e, np.ones(20) / 20, "same")
    out, a = [], 0
    while len(x) - a > most * SR:
        i = a // 160
        lo, hi = i + int(12 * 100), i + int(most * 100)
        b = (lo + int(np.argmin(e[lo:hi]))) * 160
        out.append((a, b))
        a = b
    return out + [(a, len(x))]


def words(path, language="en", hint="", threads=6):
    import torch
    from transformers.modeling_outputs import BaseModelOutput
    from transformers.models.whisper.tokenization_whisper import _combine_tokens_into_words
    import spoken
    x = sound(path)
    S = spoken.Spoken(threads, attn_implementation="eager")  # only so it tells where in the sound each word lies
    p = S.pr.get_prompt_ids("Um, uh, so I, I mean, er, like this. " + hint, return_tensors="pt")
    out = []
    for a, b in pieces(x):
        spoken.wait(6, "to go on")
        y = x[a:b]
        if len(y) < SR // 5 or np.sqrt((y ** 2).mean()) < 1e-5:
            continue
        y = np.clip(y / (np.sqrt(np.mean(np.sort(y ** 2)[-max(1, len(y) // 5):])) + 1e-9) * .1, -1, 1)
        with torch.inference_mode():
            f = S.pr(y, sampling_rate=SR, return_tensors="pt")
            e = S.m.model.encoder(f.input_features).last_hidden_state
            g = S.m.generate(encoder_outputs=BaseModelOutput(last_hidden_state=e), task="transcribe", language=language,
                num_beams=1, return_token_timestamps=True, return_segments=True, prompt_ids=p,
                num_frames=len(y) // 160, max_new_tokens=230)
        q, t = [], []
        for s in g["segments"][0]:  # the first one may be the hint itself: it has no moments
            if s.get("token_timestamps") is not None:
                q += s["tokens"].tolist()
                t += s["token_timestamps"].tolist()[-len(s["tokens"]):]
        k = [i for i, v in enumerate(q) if v < S.t.eos_token_id]  # words only, no marks
        if not k:
            continue
        text, _, I = _combine_tokens_into_words(S.t, [q[i] for i in k], dict(zh="chinese", ja="japanese", th="thai").get(language, language))
        for w, i in zip(text, I):
            # the moments are those at which each piece of a word ENDS
            s, e_ = t[k[i[0]] - 1] + EARLY if k[i[0]] else 0., t[k[i[-1]]] + EARLY
            if w.strip():
                out.append([w.strip(), round(a / SR + s, 3), round(a / SR + max(e_, s + .02), 3)])
    return dict(clip=os.path.abspath(path).replace("\\", "/"), seconds=len(x) / SR, language=language, words=out)


if __name__ == "__main__":
    A = sys.argv[1:]
    opt = lambda n, d: A[A.index(n) + 1] if n in A else d
    if len(A) < 2:
        sys.exit(__doc__)
    J = words(A[0], opt("--language", "en"), opt("--hint", ""))
    with open(A[1], "w", encoding="utf-8") as f:
        json.dump(J, f, ensure_ascii=False, indent=0)
    print("%d words in %.0f s: %s. Now: talk page %s TALK.txt" % (len(J["words"]), J["seconds"], A[1], A[1]))
