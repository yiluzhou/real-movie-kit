"""Speaks a text with the voice that the computer has built in, for the first timing of a film and for tests.

    python kit.py run scratch_voice "Every living thing carries the same signal." OUT.wav [--voice 0] [--rate 1.0]
    python kit.py run scratch_voice TEXT.txt FOLDER [--voice 0] [--rate 0.9]
        one file for each line of the text (01.wav, 02.wav ...) and FOLDER/lengths.json: how long the lines take, so
        that shots can be planned before anything is recorded
    python kit.py run scratch_voice voices
        what is there on this computer

Takes a second for a sentence, needs no download and no card: Windows (System.Speech), macOS (say), Linux (espeak-ng or
espeak, if installed). A computer voice reads on without thinking; a good narrator needs 10 to 30 % more time (an
estimate) and pauses of .6 to 1.5 s between sentences.

ONLY A PLACEHOLDER. Never in the finished film: it sounds like a machine, and the voices of Windows and macOS belong to
their makers. The narrator of the film: narrate, or a person.
"""

# kit: runs=python card=no test=self:test

import json
import os
import shutil
import subprocess
import sys

import numpy as np
import soundfile as sf

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

WINDOWS = """$ErrorActionPreference = 'Stop'; Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$v = @($s.GetInstalledVoices() | Where-Object { $_.Enabled } | ForEach-Object { $_.VoiceInfo })
if ($env:SCRATCH_LIST) { $v | ForEach-Object { '{0} ({1}, {2})' -f $_.Name, $_.Culture, $_.Gender }; exit }
$s.SelectVoice($v[[int]$env:SCRATCH_VOICE].Name); $s.Rate = [int]$env:SCRATCH_RATE
$f = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(44100, 'Sixteen', 'Mono')
$s.SetOutputToWaveFile($env:SCRATCH_OUT, $f); $s.Speak([IO.File]::ReadAllText($env:SCRATCH_TEXT)); $s.Dispose()"""


def _windows(**env):
    e = dict(os.environ, **{"SCRATCH_" + k.upper(): str(v) for k, v in env.items()})
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", WINDOWS], env=e, capture_output=True,
                       text=True, errors="replace")
    if r.returncode:
        raise SystemExit("the voice of Windows does not answer: " + r.stderr.strip()[:300])
    return r.stdout


def voices():
    """the names of the built-in voices; empty if there is none"""
    if os.name == "nt":
        return [q.strip() for q in _windows(list=1).splitlines() if q.strip()] if shutil.which("powershell") else []
    if sys.platform == "darwin":
        rows = subprocess.run(["say", "-v", "?"], capture_output=True, text=True).stdout.splitlines()
        return [q.split("  ")[0].strip() for q in rows if " en_" in q]
    return ["en-us+m3", "en-us+f3", "en-gb"] if shutil.which("espeak-ng") or shutil.which("espeak") else []


def speak(text, out, voice=0, rate=1.0):
    """writes a wav and gives its length in seconds. rate 1 = about 170 words a minute, .8 slower, 1.2 faster"""
    V = voices()
    if not V:
        raise SystemExit("this computer has no built-in voice (Linux: install espeak-ng)")
    out, name = os.path.abspath(out), V[voice % len(V)]
    if os.name == "nt":
        p = moviekit.temp("scratch_voice") + "/%d.txt" % os.getpid()
        with open(p, "w", encoding="utf-8-sig") as f:
            f.write(text)
        # Windows counts from -10 (a third as fast) to 10 (three times)
        _windows(voice=voice % len(V), rate=int(round(10 * np.log(rate) / np.log(3))), out=out, text=p)
        os.remove(p)
    elif sys.platform == "darwin":
        subprocess.run(["say", "-v", name, "-r", str(int(170 * rate)), "-o", out, "--file-format=WAVE",
                        "--data-format=LEI16@44100", text], check=True)
    else:
        subprocess.run([shutil.which("espeak-ng") or shutil.which("espeak"), "-v", name, "-s", str(int(170 * rate)),
                        "-w", out, text], check=True)
    i = sf.info(out)
    return i.frames / i.samplerate


def test():
    d, bad = moviekit.temp("test_scratch_voice_%d" % os.getpid()) + "/", []

    def ok(name, good, what=""):
        print("TEST", "ok " if good else "BAD", name, "" if good else what)
        good or bad.append(name)

    V = voices()
    if not V:
        print("TEST ok  no built-in voice on this computer: nothing to test")
    else:
        text = "The door opens slowly, and the morning light falls on the old wooden floor."
        a, b = speak(text, d + "a.wav"), speak(text, d + "b.wav", rate=.75)
        x, sr = sf.read(d + "a.wav")
        ok("speaks: fourteen words in 3 to 7 s", 3 < a < 7 and np.abs(x).max() > .05, a)
        ok("slower when asked", 1.1 < b / a < 1.7, (a, b))
        ok("the next voice is another one", len(V) < 2 or speak(text, d + "c.wav", voice=1) and sf.read(
            d + "c.wav")[0][:20000].tobytes() != x[:20000].tobytes(), V)
    shutil.rmtree(d)
    print("ALL RIGHT" if not bad else "WRONG: " + "; ".join(bad))
    sys.exit(bool(bad))


def main():
    a = sys.argv[1:]
    opt = lambda k, d: type(d)(a[a.index(k) + 1]) if k in a else d
    if a[:1] == ["test"]:
        test()
    if a[:1] == ["voices"]:
        return print("\n".join("%d  %s" % q for q in enumerate(voices())) or "none")
    if len(a) < 2:
        sys.exit(__doc__)
    voice, rate = opt("--voice", 0), opt("--rate", 1.0)
    if not a[0].endswith(".txt"):
        return print("%s: %.2f s" % (a[1], speak(a[0], a[1], voice, rate)))
    with open(a[0], encoding="utf-8") as f:
        L = [q.strip() for q in f if q.strip()]
    os.makedirs(a[1], exist_ok=True)
    T = [dict(file="%02d.wav" % i, seconds=round(speak(q, "%s/%02d.wav" % (a[1], i), voice, rate), 2), text=q)
         for i, q in enumerate(L, 1)]
    with open(a[1] + "/lengths.json", "w", encoding="utf-8", newline="\n") as f:
        json.dump(T, f, indent=1, ensure_ascii=False)
    [print("%s  %5.2f s  %s" % (q["file"], q["seconds"], q["text"][:90])) for q in T]
    print("%d lines, %.1f s without pauses" % (len(T), sum(q["seconds"] for q in T)))


if __name__ == "__main__":
    main()
