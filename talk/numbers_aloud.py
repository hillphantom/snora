"""Numbers as words, for her voice only. The voice model guesses how long a line takes from its length, so "1872" got
the time of four letters: she rushed it and stumbled. "eighteen seventy-two" gets the time it needs."""
import re

ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()
ORD = {"one": "first", "two": "second", "three": "third", "five": "fifth", "eight": "eighth", "nine": "ninth", "twelve": "twelfth"}
MONEY = {"$": ("dollar", "dollars"), "€": ("euro", "euros"), "£": ("pound", "pounds")}
BIG = r"(?:hundred|thousand|million|billion|trillion)"


def cardinal(n):
    if n < 20: return ONES[n]
    if n < 100: return TENS[n // 10] + ("-" + ONES[n % 10] if n % 10 else "")
    if n < 1000: return ONES[n // 100] + " hundred" + (" " + cardinal(n % 100) if n % 100 else "")
    for size, name in ((10**12, "trillion"), (10**9, "billion"), (10**6, "million"), (1000, "thousand")):
        if n >= size: return cardinal(n // size) + " " + name + (" " + cardinal(n % size) if n % size else "")


def year(n):
    """1872 -> eighteen seventy-two, 1905 -> nineteen oh five, 3500 -> thirty-five hundred, 2005 -> two thousand five."""
    a, b = divmod(n, 100)
    if a % 10 == 0 and b < 10: return cardinal(n)
    return cardinal(a) + (" hundred" if b == 0 else " oh " + ONES[b] if b < 10 else " " + cardinal(b))


def whole(s):
    if "," in s: return cardinal(int(s.replace(",", "")))
    if (s[0] == "0" and len(s) > 1) or len(s) > 9: return " ".join(ONES[int(d)] for d in s)     # codes, phone numbers
    return year(int(s)) if len(s) == 4 else cardinal(int(s))


def number(s):
    a, _, b = s.partition(".")
    return whole(a) + (" point " + " ".join(ONES[int(d)] for d in b) if b else "")


def ending(words, change):                              # change only the last word: twenty-one -> twenty-first
    head, last = re.fullmatch(r"(.*[ -])?(\w+)", words).groups()
    return (head or "") + change(last)


def ordinal(w): return ORD.get(w) or (w[:-1] + "ieth" if w.endswith("y") else w + "th")
def plural(w): return w[:-1] + "ies" if w.endswith("y") else w + ("es" if w.endswith("x") else "s")


N = r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?"


def money(m):
    one, many = MONEY[m[1]]; s, big = m[2], m[3]
    if big: return f"{number(s)} {big} {many}"
    a, _, c = s.partition(".")
    out = f"{whole(a)} {one if a == '1' else many}"
    return out + (f" {cardinal(int(c))}" if len(c) == 2 and int(c) else f" point {number(c)}" if c and len(c) != 2 else "")


def clock(m):
    h, mi = int(m[1]), int(m[2])
    return cardinal(h) + (" o'clock" if mi == 0 and not m[3] else "" if mi == 0 else " oh " + ONES[mi] if mi < 10 else " " + cardinal(mi)) + (m[3] or "")


def aloud(t):
    if not re.search(r"\d", t): return t
    t = re.sub(rf"([$€£])({N})(?:\s+({BIG})\b)?", money, t)
    t = re.sub(r"\b([01]?\d|2[0-3]):([0-5]\d)(\s*[ap]\.?m\b)?", clock, t, flags=re.I)
    t = re.sub(r"(?<=\d)\s*[–—-]\s*(?=\d)", " to ", t)                                          # 1939-1945
    t = re.sub(rf"({N})\s*%", lambda m: number(m[1]) + " percent", t)
    t = re.sub(r"\s*°\s*([CF])\b", lambda m: " degrees " + {"C": "Celsius", "F": "Fahrenheit"}[m[1]], t).replace("°", " degrees")
    t = re.sub(r"(\d+)(?:st|nd|rd|th)\b", lambda m: ending(cardinal(int(m[1])), ordinal), t)
    t = re.sub(r"['’]?\b(\d{1,4})['’]?s\b", lambda m: ending(whole(m[1]), plural), t)             # 1980s, '80s
    t = re.sub(r"(?<![A-Za-z])-(?=\d)", "minus ", t)
    t = re.sub(r"(?<=[A-Za-z])-?(?=\d)", " ", t)                                                 # B60 -> B sixty
    t = re.sub(N, lambda m: number(m[0]) + (" " if t[m.end():m.end() + 1].isalpha() else ""), t)   # 3D -> three D
    return t
