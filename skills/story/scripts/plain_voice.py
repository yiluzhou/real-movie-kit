"""Reads a narrator's text (English) and names the sentences that sound written by a machine or are hard to follow by
ear.

It changes nothing. A finding is a place to look, not an order.

    python kit.py run plain_voice TEXT.txt|.md [--limit 16]    one sentence after the other; of a Markdown table the
                                                               last column is read. --limit: words a sentence may have
    python kit.py run plain_voice --test                       1 s, ends with ALL RIGHT

Signs marked * were measured by shiujan on Chinese texts (629 articles, then 270 pairs on the same subject, one by a
person, one by a machine); that they hold for English is our assumption. The others are for the EAR, because a film
cannot be read twice.

What is NOT a sign, however often one hears it: questions (people ask 17 times more of them than machines),
comparisons with everyday things, short links like "so" and "but", sentences of uneven length. Keep them.

Change as little as possible, lose no fact, no number, no "may" or "about"; and never roughen a text only to look
human. Page: references/words-that-sound-human.md
"""

# Findings from "Lieflat Less AI Tone" by shiujan (CC BY-NC 4.0,
# https://github.com/larashero3-dotcom/lieflat-less-ai-tone), told in own words; patterns for English and code are own.

# kit: runs=python card=no test=self:--test from=lieflat-less-ai-tone

import sys, re, collections
import os

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

RULES = [
 ('* sets up a mistake nobody made, then corrects it: say the right thing at once',
     r"\b(it|this|that|they|he|she)('s| is|'re| are| was| were)? ?(n't|not)\b[^.!?]{2,70}[.;,–—-]+ "
     r"?(it|this|that|they|he|she|but|rather)\b('s| is|'re| are| was)?|\bnot (just|only|merely|simply)\b.{2,"
     r"60}\bbut\b|\b(isn't|aren't|wasn't) (about|a matter of)\b|\byou (might|may|would) think\b|\bat first "
     r"glance\b|\bcontrary to\b"),
 ('* announces the point instead of making it', r"\b(here'?s|here is|here comes) the "
                                                r"(thing|catch|twist|trick|key|point|best part)\b|\bthe "
                                                r"(key|point|truth|answer|result|catch|secret|bottom line|good "
                                                r"news|bad news) (is|was)( simple)?( this)? ?:|\b(simply put|put "
                                                r"simply|in short|in other words|in essence|let'?s be honest|think "
                                                r"about it|the bottom line)\b"),
 ('* signpost at the beginning (however, therefore, moreover): begin with the thing itself',
     r"^(however|therefore|moreover|furthermore|additionally|consequently|thus|hence|notably|importantly|interestingly|remarkably|ultimately|indeed)\b"),
 ('* three or more things in a row: which one matters? Give the others their own moment', r"\b[\w'-]+, [\w'-]+( [\w'-]+)?, (and|or) [\w'-]+( [\w'-]+)?(?=[.,;:!?]|$)"),
 ('word nobody says aloud', r"\b(delve|tapestry|testament|intricate|crucial|pivotal|realm|unlock|unveil|harness|seamless(ly)?|revolutioni[sz]\w*|game[- ]changer|paradigm|showcase|underscore|foster|leverage|myriad|plethora|boast(s|ed)?|embark|elevate|cutting[- ]edge|groundbreaking|ever[- ](changing|evolving)|dance(s)? (of|between)|symphony of|journey (of|into|through))\b"),
 ('* "for ... , when it comes to ..." in front of the real subject', r"^(when it comes to|in terms of|with regard to|as for)\b"),
]


def sentences(t):
    out = []
    for l in t.splitlines():
        l = l.strip()
        if l.startswith('|'):
            c = [q.strip() for q in l.strip('|').split('|')]
            l = c[-1]
            if not l or set(l) <= set('-: ') or l.lower() in ('words', 'text') or l == '(no words)':
                continue
        if l.startswith(('#', '```')):
            continue
        l = re.sub(r'\*\([^)]*\)\*|\([\d.]+( ?s)?\)', ' ', l)
        l = re.sub(r'[*_`]', '', l)
        out += [q.strip() for q in re.split(r'(?<=[.!?])["\u201d\']?\s+', l) if re.search(r'[A-Za-z]{2}', q)]
    return out


words = lambda s: re.findall(r"[A-Za-z][A-Za-z'\u2019-]*|\d[\d.,]*", s)


def look(S, limit=16):
    F = []
    low = [s.replace('\u2019', "'") for s in S]
    for i, s in enumerate(low):
        for why, r in RULES:
            m = re.search(r, s, re.I)
            if m:
                F.append((i, why, m.group(0).strip()))
        n = len(words(s))
        if n > limit:
            F.append((i,
                    'long for the ear (%d words): the listener has to hold the beginning until the end comes' % n,
                    ''))
        d = len(re.findall('[\u2014\u2013]', s))
        if d:
            F.append((i, 'dash: the voice cannot speak it, make two sentences or a comma', ''))
    for i in range(len(low) - 1):  # the same build again and again
        a, b = [[w.lower() for w in words(q)[:3]] for q in low[i:i + 2]]
        if len(a) == 3 and a == b:
            F.append((i + 1,
                    '* begins with the same three words as the sentence before (fine once, as music; a habit when often)',
                    ' '.join(a)))
        if i + 2 < len(low):
            c = [w.lower() for w in words(low[i + 2])[:2]]
            if len(c) == 2 and a[:2] == b[:2] == c:
                F.append((i + 2, '* third sentence in a row with the same beginning', ' '.join(c)))
    # one thing, one name: words of four families that are often used by turns for the same thing
    fam = [('coating', 'layer', 'film', 'covering', 'sheet'), ('trick', 'mechanism', 'method', 'way', 'strategy'),
        ('show', 'reveal', 'demonstrate', 'prove'), ('cells', 'units', 'structures'),
        ('grow', 'increase', 'rise', 'expand', 'improve'), ('part', 'component', 'element', 'piece'),
        ('test', 'experiment', 'trial', 'study')]
    full = ' '.join(low).lower()
    R = []
    for f in fam:
        c = {w: len(re.findall(r'\b%ss?\b' % w, full)) for w in f}
        c = {w: n for w, n in c.items() if n}
        if len(c) >= 3:
            R.append(', '.join('%s %d' % q for q in c.items()))
    return sorted(F), R


def report(S, limit):
    F, R = look(S, limit)
    n = max(1, len(S))
    W = [len(words(s)) for s in S]
    print('%d sentences, %d words, %.1f words a sentence (longest %d), %d questions, %d with a number' % (len(S),
            sum(W), sum(W) / n, max(W), sum(s.rstrip('"\u201d').endswith('?') for s in S),
            sum(
                bool(
                    re.search(
                    r'\d|\b(two|three|four|five|six|seven|eight|nine|ten|hundred|thousand|million|billion|half)\b', s,
                    re.I)) for s in S)))
    for i, why, m in F:
        print('  %3d  "%s"\n       %s%s' % (i + 1, S[i] if len(S[i]) < 130 else S[i][:127] + '...', why,
                ' [%s]' % m if m else ''))
    for r in R:
        print('  one thing, one name? used side by side: %s' % r)
    print('%d places to look at%s' % (len(F) + len(R),
            '' if F or R
            else ': nothing that sounds like a machine. Now read it ALOUD, and let somebody retell it who knows nothing'))
    return F, R


def test():
    bad = 0
    G = ["That is your front door.", "It swings with every guest you have.", "And nobody ever oils it!",
        "So what keeps it quiet?", "It works like the hinge of a mussel.", "Two small pins wait here."]
    F, R = look(G)
    ok = not F and not R
    bad += not ok
    print('a good spoken text is left alone', 'ok' if ok else F)
    for s, w in (("It's not a machine. It's a living thing.", 'mistake'),
        ("This is not just fast, but also cheap.", 'mistake'), ("The key is this: water.", 'announces'),
        ("Here's the twist.", 'announces'), ("However, the cell waits.", 'signpost'),
        ("They found salt, sugar, and iron.", 'three or more'), ("We delve into the cell.", 'aloud'),
        ("When it comes to bones, water wins.", 'front of'), ("The coating holds \u2014 for years.", 'dash'),
        ("A very long sentence that goes on and on until the listener has long forgotten what it was about at all.",
            'long')):
        F, _ = look(sentences(s)) if w != 'mistake' else look([s])
        ok = any(w in f[1] for f in F)
        bad += not ok
        print('%-46s %s' % (s[:44], 'found' if ok else 'MISSED %s' % F))
    F, _ = look(["It can bend a bit.", "It can bend back.", "It can break too."])
    ok = any('third' in f[1] or 'same three' in f[1] for f in F)
    bad += not ok
    print('same beginning in a row', 'found' if ok else 'MISSED')
    S = sentences(
        '| 1 | 0:00 | 5 s | That is it. *(0.8)* So what? |\n|---|---|---|---|\n| 2 | 0:05 | 3 s | (no words) |')
    ok = S == ['That is it.', 'So what?']
    bad += not ok
    print('reads the last column of a table', 'ok' if ok else S)
    print('ALL RIGHT' if not bad else '%d WRONG' % bad)
    return bad


if __name__ == '__main__':
    A = sys.argv[1:]
    if not A:
        sys.exit(__doc__)
    if A[0] == '--test':
        sys.exit(test())
    report(sentences(open(A[0], encoding='utf-8').read()), int(A[A.index('--limit') + 1]) if '--limit' in A else 16)
