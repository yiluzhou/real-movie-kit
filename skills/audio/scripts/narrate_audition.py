"""Lets several invented narrators speak the same sentences, so that the user can choose a voice (Qwen3-TTS
VoiceDesign).

    python kit.py run narrate_audition CAST.json [--check]          writes OUT/NAME_TAKE.wav, 24 kHz; done ones are
                                                                    skipped
    python kit.py run listen_page OUT.html --files OUT/*.wav        then let the user hear them, all equally loud

    CAST.json: {"out": "cast", "takes": 2, "seed": 1,
      "text": "Every living thing you have ever seen carries the same quiet signal inside its cells. This is its
      story.", "voices": {"calm": "A female narrator of science documentaries, in her forties, neutral American accent.
      Her voice is
                          low and warm, close to the microphone, clear and calm.",
                 "professor": "A male professor in his sixties who loves his subject, lively, a slight smile, ..."}}
    Also: "language": "English", "batch": 8, "cap_gb": 7, "kw": {...}

Describe age, pitch, accent, distance to the microphone and manner. DO NOT NAME OR DESCRIBE A REAL PERSON ("like ..."):
the kit imitates nobody. Take a text of 10 to 20 s in the mood of the film: the chosen take becomes the reference from
which narrate goes on for the whole film, so its pace and mood stay. Beside each file lies NAME_TAKE.json with its words
and "invented": true; narrate reads that.

Every take is another person, also with the same words: choose ONE take, not a description.

Needs an NVIDIA card (7 GB are enough); tested like narrate: without a card, against a stand-in.
"""

# kit: runs=voice needs=qwen3-tts-voicedesign card=yes test=test_narrate from=qwen3-tts

import json
import os
import re
import sys

import numpy as np
import soundfile as sf

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import narrate


def jobs(J):
    """every voice, every take"""
    return [dict(id="%s_%d" % (n, k), text=J["text"], how=how) for n, how in J["voices"].items()
            for k in range(1, J.get("takes", 2) + 1)]


def check(J):
    wrong = ["%s: a name of letters, digits and _" % n for n in J["voices"] if not re.fullmatch(r"\w+", n)]
    wrong += ["%s: say more: age, pitch, accent, manner" % n for n, h in J["voices"].items() if len(h.split()) < 6]
    for n, h in J["voices"].items():
        m = re.search(r"\b([Ll]ike|[Ii]n the style of|[Ii]mitat\w+|[Ii]mpression of|[Vv]oice of) [A-Z]\w+", h)
        if m:
            wrong.append('%s: "%s" points to a real person. Describe the voice itself' % (n, m[0]))
    s = narrate.syllables(J["text"]) / narrate.PACE
    if not 6 <= s <= 30:
        wrong.append("the text takes about %.0f s; 10 to 20 are right for a reference" % s)
    return wrong


def record(J, torch, m):
    def speak(b, i):
        torch.manual_seed(J.get("seed", 1) + i)
        W, sr = m.generate_voice_design(text=[j["text"] for j in b], language=[J.get("language", "English")] * len(b),
                                        instruct=[j["how"] for j in b], **J.get("kw", {}))
        for j, x in zip(b, W):
            p = "%s/%s" % (J["out"], j["id"])
            with open(p + ".json", "w", encoding="utf-8", newline="\n") as f:
                json.dump(dict(invented=True, how=j["how"], text=j["text"], model="Qwen3-TTS 1.7B VoiceDesign"), f,
                          indent=1, ensure_ascii=False)
            sf.write(p + ".wav", np.asarray(x, np.float32), sr)
        return sum(len(x) / sr for x in W)

    return narrate.groups(narrate.missing(dict(J, jobs=jobs(J))), J.get("batch", 8), speak, torch)


def main():
    a = [q for q in sys.argv[1:] if not q.startswith("--")]
    if not a:
        sys.exit(__doc__)
    with open(a[0], encoding="utf-8") as f:
        J = json.load(f)
    wrong = check(J)
    print("%d voices, %d takes" % (len(J["voices"]), len(jobs(J))))
    if wrong:
        sys.exit("FIRST CORRECT:\n  " + "\n  ".join(wrong))
    if "--check" in sys.argv:
        return print("nothing wrong")
    os.makedirs(J["out"], exist_ok=True)
    print("DONE: %.0f s of speech in %s" % (record(J, *narrate.model("VoiceDesign", J.get("cap_gb", 7))), J["out"]))


if __name__ == "__main__":
    main()
