# Pro Tool core - the name generator, rate-limit pacer, webhook messages and token encryption.
#
# Based on DSV by suenerve (https://github.com/suenerve/DSV)
# Original author credit is required wherever this code is used.
# Original license: NON-commercial use only.
#
# NOTE: Automating a user account is against Discord's Terms of Service and can get
# the account suspended. Use an alt account and a generous delay. Use at your own risk.

import base64
import ctypes
import datetime
import itertools
import random
import re
import sys
import time
import unicodedata

CREDIT = "Based on DSV by suenerve (github.com/suenerve/DSV) - non-commercial use"
ME_URL = "https://discord.com/api/v9/users/@me"
CHECK_URL = "https://discord.com/api/v9/users/@me/pomelo-attempt"
IS_WINDOWS = sys.platform.startswith("win")
# Only real Discord webhook URLs are ever contacted (the URL is user-supplied).
WEBHOOK_RE = re.compile(r"^https://(?:(?:ptb|canary)\.)?discord(?:app)?\.com/api(?:/v\d+)?"
                        r"/webhooks/\d+/[A-Za-z0-9_\-]+/?(?:\?.*)?$")
MAX_ACCOUNTS = 50      # saved tokens in the account list
MAX_PRESETS = 30       # saved search presets
MAX_WORDS = 8          # most words a single name may be built from
MIN_INTERVAL = 0.001   # 1 ms: shortest delay between checks; Discord's own rate limits (429 / X-RateLimit headers) still pace them
MAX_INTERVAL = 120.0   # longest the pacer will stretch the delay after repeated 429s
MAX_DELAY = 600.0      # longest delay that can be set
# Real spell-check dictionaries (Hunspell .dic) from github.com/wooorm/dictionaries.
DICT_URL = "https://raw.githubusercontent.com/wooorm/dictionaries/main/dictionaries/{code}/index.dic"
# Only Latin-script languages: Discord usernames allow just a-z, 0-9, "_" and ".", so words in
# Cyrillic, Greek, Hebrew, Korean, etc. could never be valid names. Accents are folded (e -> e).
LANGUAGES = [
    ("Basque", "eu"), ("Breton", "br"), ("Catalan", "ca"), ("Croatian", "hr"), ("Czech", "cs"),
    ("Danish", "da"), ("Dutch", "nl"), ("English", "en"), ("English (Australia)", "en-AU"),
    ("English (Canada)", "en-CA"), ("English (South Africa)", "en-ZA"),
    ("English (United Kingdom)", "en-GB"), ("Esperanto", "eo"), ("Estonian", "et"),
    ("Faroese", "fo"), ("French", "fr"), ("Friulian", "fur"), ("Galician", "gl"),
    ("German", "de"), ("Hungarian", "hu"), ("Icelandic", "is"), ("Interlingua", "ia"),
    ("Interlingue", "ie"), ("Irish", "ga"), ("Italian", "it"), ("Kinyarwanda", "rw"),
    ("Klingon (Latin script)", "tlh-Latn"), ("Latin", "la"), ("Latvian", "lv"),
    ("Lithuanian", "lt"), ("Low German", "nds"), ("Luxembourgish", "lb"),
    ("Norwegian Bokm\u00e5l", "nb"), ("Norwegian Nynorsk", "nn"), ("Occitan", "oc"),
    ("Polish", "pl"), ("Portuguese", "pt"), ("Portuguese (Portugal)", "pt-PT"),
    ("Romanian", "ro"), ("Scottish Gaelic", "gd"), ("Serbian (Latin script)", "sr-Latn"),
    ("Slovak", "sk"), ("Slovenian", "sl"), ("Spanish", "es"), ("Spanish (Argentina)", "es-AR"),
    ("Spanish (Mexico)", "es-MX"), ("Swedish", "sv"), ("Turkish", "tr"), ("Turkmen", "tk"),
    ("Vietnamese", "vi"), ("Welsh", "cy"), ("Western Frisian", "fy"),
]
LANG_NAMES = {code: name for name, code in LANGUAGES}
KEEP_CAPS = {"de", "lb", "nds", "tlh-Latn"}   # capital letters are meaningful (German nouns etc.)

DEFAULT_HOOK = {
    "content": "", "embed": True, "timestamp": True, "color": "#ff0000",
    "title": "Username `{username}` is available",
    "desc": "Found at {time}. {count} available so far.",
    "footer": "DSV GUI - based on suenerve/DSV",
}

HOOK_TEMPLATES = (
    ("Default card", {}),
    ("Plain text", {"content": "Username `{username}` is available!", "embed": False}),
    ("Short card", {"title": "{username}", "desc": "", "footer": "", "timestamp": False}),
    ("Loud (@here)", {"content": "@here `{username}` is AVAILABLE", "title": "{username}",
                      "desc": "{length} characters - found at {time}", "color": "#ffcc00"}),
)

THEME_VERSION = 2      # themes saved by the older blue UI (no "v") are ignored
BASE_HUE = 0.0
DEFAULT_THEME = {"hue": BASE_HUE, "sat": 1.0, "val": 1.0, "lift": 0.0, "mode": "dark"}


def fmt_duration(secs):
    secs = int(secs)
    if secs < 60:
        return f"{secs}s"
    if secs < 3600:
        return f"{secs // 60}m {secs % 60}s"
    if secs < 86400:
        return f"{secs // 3600}h {(secs % 3600) // 60}m"
    return f"{secs // 86400}d {(secs % 86400) // 3600}h"


def render_template(tpl, ctx):
    """Fill {placeholders} in a webhook text; unknown braces are left alone. '\\n' = new line."""
    out = tpl.replace("\\n", "\n")
    for k, v in ctx.items():
        out = out.replace("{" + k + "}", str(v))
    return out


def sniff_image(data):
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8"):
        return "image/jpeg"
    if data[:4] == b"GIF8":
        return "image/gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None



# --------------------------------------------- Windows-only secret protection
if IS_WINDOWS:
    from ctypes import wintypes

    class _BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    def _to_blob(data):
        buf = ctypes.create_string_buffer(data, len(data))
        return _BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), buf

    def dpapi_encrypt(data):
        blob_in, _keep = _to_blob(data)
        blob_out = _BLOB()
        if not ctypes.windll.crypt32.CryptProtectData(
                ctypes.byref(blob_in), None, None, None, None, 0, ctypes.byref(blob_out)):
            raise OSError("CryptProtectData failed")
        try:
            return ctypes.string_at(blob_out.pbData, blob_out.cbData)
        finally:
            ctypes.windll.kernel32.LocalFree(blob_out.pbData)

    def dpapi_decrypt(data):
        blob_in, _keep = _to_blob(data)
        blob_out = _BLOB()
        if not ctypes.windll.crypt32.CryptUnprotectData(
                ctypes.byref(blob_in), None, None, None, None, 0, ctypes.byref(blob_out)):
            raise OSError("CryptUnprotectData failed")
        try:
            return ctypes.string_at(blob_out.pbData, blob_out.cbData)
        finally:
            ctypes.windll.kernel32.LocalFree(blob_out.pbData)
else:
    def dpapi_encrypt(data):
        raise OSError("DPAPI is only available on Windows")

    dpapi_decrypt = dpapi_encrypt


def protect(text):
    """Encrypt for this Windows user (DPAPI). Elsewhere: only base64 (NOT secure)."""
    if IS_WINDOWS:
        return "dpapi:" + base64.b64encode(dpapi_encrypt(text.encode("utf-8"))).decode()
    return "plain:" + base64.b64encode(text.encode("utf-8")).decode()


def unprotect(blob):
    kind, _, payload = blob.partition(":")
    raw = base64.b64decode(payload)
    if kind == "dpapi":
        return dpapi_decrypt(raw).decode("utf-8")
    if kind == "plain":
        return raw.decode("utf-8")
    raise ValueError("unknown format")


# ------------------------------------------------------------ pacer
class Pacer:
    """Decides when the next check may be sent.

    Every check waits a random time between the user's minimum and maximum delay, so the
    requests don't arrive on a robotic fixed beat. If Discord answers 429 (rate limited) the
    whole range is stretched x1.5 (up to MAX_INTERVAL) and eases back to the user's range after
    a clean streak. Discord's rate-limit headers are honoured too, so it waits *before* a 429
    when the bucket is empty. Request time counts towards the delay (it is not added on top).
    """
    STREAK_TO_EASE = 25

    def __init__(self, dmin, dmax):
        self.dmin = max(MIN_INTERVAL, float(dmin))
        self.dmax = max(self.dmin, float(dmax))
        self.factor = 1.0
        self.streak = 0
        self.next_at = time.monotonic()

    @property
    def interval(self):
        """Average seconds between checks right now (for display)."""
        return (self.dmin + self.dmax) / 2.0 * self.factor

    def _gap(self):
        return random.uniform(self.dmin, self.dmax) * self.factor

    def wait_time(self):
        return max(0.0, self.next_at - time.monotonic())

    def ok(self, headers):
        self.streak += 1
        if self.streak >= self.STREAK_TO_EASE:
            self.streak = 0
            self.factor = max(1.0, self.factor * 0.9)
        now, gap = time.monotonic(), self._gap()
        self.next_at = max(self.next_at, now - gap) + gap
        # bucket empty? sleep until it resets instead of provoking a 429
        try:
            if int(headers.get("X-RateLimit-Remaining", "1")) == 0:
                reset = float(headers.get("X-RateLimit-Reset-After", "0"))
                self.next_at = max(self.next_at, now + reset + 0.1)
        except (TypeError, ValueError):
            pass

    def limited(self, retry_after):
        self.streak = 0
        self.factor = min(self.factor * 1.5, max(1.0, MAX_INTERVAL / ((self.dmin + self.dmax) / 2.0)))
        self.next_at = time.monotonic() + retry_after + random.uniform(0.2, 0.8)


# ------------------------------------------------------------ dictionaries
_FOLD = {"\u00df": "ss", "\u00e6": "ae", "\u0153": "oe", "\u00f8": "o", "\u0111": "d",
         "\u0142": "l", "\u0131": "i", "\u00fe": "th", "\u00f0": "d"}


def fold_text(text):
    """Lower-case, strip accents; None if it can't appear in a Discord username."""
    w = "".join(_FOLD.get(ch, ch) for ch in text.lower())
    w = "".join(ch for ch in unicodedata.normalize("NFKD", w) if not unicodedata.combining(ch))
    if not w or ".." in w:
        return None
    if not all(("a" <= ch <= "z") or ("0" <= ch <= "9") or ch in "_." for ch in w):
        return None   # apostrophes, hyphens, spaces, non-Latin letters...
    return w


def fold_word(word):
    w = fold_text(word)
    return w if w and 2 <= len(w) <= 32 else None


def parse_wordlist(text, skip_caps):
    """Parse a Hunspell .dic (or a plain one-word-per-line file) into unique usable words."""
    seen, out = set(), []
    for n, line in enumerate(text.splitlines()):
        line = line.strip().lstrip("\ufeff")
        if not line or line.startswith(("#", "\t")):
            continue
        if n == 0 and line.isdigit():      # Hunspell header: number of entries
            continue
        word = line.split()[0]
        cut = word.find("/")               # "word/FLAGS" - drop the affix flags
        while cut > 0 and word[cut - 1] == "\\":   # escaped slash
            cut = word.find("/", cut + 1)
        if cut > 0:
            word = word[:cut]
        if skip_caps and word[:1].isupper():
            continue                       # proper nouns
        if len(word) > 1 and word.isupper() and not any(c.islower() for c in word):
            continue                       # abbreviations such as USA
        w = fold_word(word)
        if w and w not in seen:
            seen.add(w)
            out.append(w)
    return out


# ------------------------------------------------------------ name generator
# A "plan" (dict) describes what to generate:
#   lo, hi      total name length (2..32)        chars   allowed characters (no dictionary)
#   words       dictionary word pool, or None    wmin/wmax  words per name (dictionary only)
#   must        text every name has to contain ("" = none). With a dictionary it counts as one
#               of the words; without one it is surrounded by random characters.
#   place       "any" | "start" | "end"          sequential / limit  as in the UI
def parse_name_list(text):
    """Names typed/pasted by the user -> (valid unique names, how many entries were not valid)."""
    seen, out, bad = set(), [], 0
    for part in re.split(r"[\s,;]+", text.strip()):
        if not part:
            continue
        w = fold_word(part)
        if not w:
            bad += 1
        elif w not in seen:
            seen.add(w)
            out.append(w)
    return out, bad


def _group(words):
    by_len = {}
    for w in words:
        by_len.setdefault(len(w), []).append(w)
    return by_len


def _combos(by_len, n, total):
    """Every concatenation of n pool words with exactly `total` characters (shortest-first friendly)."""
    if n == 0:
        if total == 0:
            yield ""
        return
    if not by_len:
        return
    if n == 1:
        yield from by_len.get(total, ())
        return
    lens = sorted(by_len)
    minl, maxl = lens[0], lens[-1]
    for l in lens:
        rest = total - l
        if rest < (n - 1) * minl:
            break
        if rest > (n - 1) * maxl:
            continue
        for w in by_len[l]:
            for tail in _combos(by_len, n - 1, rest):
                yield w + tail


def _ways(h, n, total, memo):
    """How many ordered n-word sequences have `total` characters, given a length histogram."""
    if n == 0:
        return 1 if total == 0 else 0
    key = (n, total)
    if key not in memo:
        if n == 1:
            memo[key] = h.get(total, 0)
        else:
            memo[key] = sum(c * _ways(h, n - 1, total - l, memo) for l, c in h.items() if l < total)
    return memo[key]


def count_names(p):
    """Number of names the plan can produce (an upper bound where duplicates are possible)."""
    lo, hi, must, place = p["lo"], p["hi"], p["must"], p["place"]
    lf = len(must)
    total = 0
    if p["words"] is not None:
        h = {l: len(v) for l, v in _group(p["words"]).items()}
        memo = {}
        for k in range(p["wmin"], p["wmax"] + 1):
            for L in range(lo, hi + 1):
                if not lf:
                    total += _ways(h, k, L, memo)
                elif L >= lf:
                    m = k - 1
                    pos = m + 1 if (place == "any" and m > 0) else 1
                    total += pos * _ways(h, m, L - lf, memo)
    elif lf:
        c = len(p["chars"])
        for L in range(max(lo, lf), hi + 1):
            rest = L - lf
            total += (rest + 1 if place == "any" else 1) * c ** rest
    else:
        total = sum(len(p["chars"]) ** n for n in range(lo, hi + 1))
    return min(total, p["limit"]) if p["limit"] else total


def _dict_names(p):
    by_len = _group(p["words"])
    must, place, lf = p["must"], p["place"], len(p["must"])
    for L in range(p["lo"], p["hi"] + 1):
        for k in range(p["wmin"], p["wmax"] + 1):
            if not lf:
                yield from _combos(by_len, k, L)
                continue
            m, rest = k - 1, L - lf
            if rest < 0:
                continue
            if m == 0:
                if rest == 0:
                    yield must
            elif place == "start":
                for t in _combos(by_len, m, rest):
                    yield must + t
            elif place == "end":
                for t in _combos(by_len, m, rest):
                    yield t + must
            else:
                for pos in range(m + 1):
                    for lt in range(rest + 1):
                        for left in _combos(by_len, pos, lt):
                            for right in _combos(by_len, m - pos, rest - lt):
                                yield left + must + right


def _char_names(p):
    chars, must, place, lf = p["chars"], p["must"], p["place"], len(p["must"])
    for L in range(max(p["lo"], lf), p["hi"] + 1):
        rest = L - lf
        splits = (0,) if place == "start" else (rest,) if place == "end" else range(rest + 1)
        for fill in itertools.product(chars, repeat=rest):
            fill = "".join(fill)
            for sp in splits:
                name = fill[:sp] + must + fill[sp:]
                if ".." in name:
                    continue
                if place == "any" and name.find(must) != sp:
                    continue        # same name already produced with the word at its first position
                yield name


def _sequential_names(p):
    if p["words"] is not None:
        yield from _dict_names(p)
    elif p["must"]:
        yield from _char_names(p)
    else:
        chars = p["chars"]
        for length in range(p["lo"], p["hi"] + 1):
            for combo in itertools.product(chars, repeat=length):
                name = "".join(combo)
                if ".." in name:  # Discord disallows consecutive periods
                    continue
                yield name


def _random_candidate(p):
    lo, hi, must, place, lf = p["lo"], p["hi"], p["must"], p["place"], len(p["must"])
    if p["words"] is not None:
        k = random.randint(p["wmin"], p["wmax"])
        m = k - 1 if lf else k
        parts = random.choices(p["words"], k=m) if m else []
        if lf:
            at = 0 if place == "start" else m if place == "end" else random.randint(0, m)
            parts.insert(at, must)
        name = "".join(parts)
    elif lf:
        lmin = max(lo, lf)
        if lmin > hi:
            return None
        rest = random.randint(lmin, hi) - lf
        fill = "".join(random.choices(p["chars"], k=rest)) if rest else ""
        sp = 0 if place == "start" else rest if place == "end" else random.randint(0, rest)
        name = fill[:sp] + must + fill[sp:]
        if place == "any" and name.find(must) != sp:
            return None
    else:
        name = "".join(random.choices(p["chars"], k=random.randint(lo, hi)))
    if ".." in name or not (lo <= len(name) <= hi):
        return None
    return name


def _random_names(p):
    seen, misses = set(), 0
    while misses < 200000:        # stop once (nearly) everything has been produced
        name = _random_candidate(p)
        if name is None or name in seen:
            misses += 1
            continue
        misses = 0
        seen.add(name)
        yield name


def sample_names(p, n=6, scan=20000):
    """A few example names for the current settings (never scans more than `scan` candidates)."""
    ex, out = p.get("exclude") or (), []
    try:
        for i, name in enumerate(name_stream(dict(p, limit=0, exclude=()))):
            if not any(x in name for x in ex):
                out.append(name)
            if len(out) >= n or i >= scan:
                break
    except Exception:
        pass
    return out


def name_stream(p):
    """Yield candidate usernames for a plan (see above), honouring p['limit']."""
    gen = _sequential_names(p) if p["sequential"] else _random_names(p)
    pre, suf = p.get("prefix", ""), p.get("suffix", "")
    if pre or suf:   # text added to the start / end of every generated name
        gen = (pre + n + suf for n in gen if ".." not in pre + n + suf)
    ex = p.get("exclude") or ()
    if ex:   # names containing any excluded text are skipped
        gen = (n for n in gen if not any(x in n for x in ex))
    limit = p["limit"]
    for i, name in enumerate(gen):
        if limit and i >= limit:
            return
        yield name





def hook_ctx(name, stats):
    """Values available as {placeholders} in the webhook message."""
    return {"username": name, "length": len(name), "time": time.strftime("%H:%M:%S"),
            "date": time.strftime("%Y-%m-%d"), "count": stats.get("available", 0) + 1,
            "checked": stats.get("checked", 0) + 1}


def build_webhook_payload(cfg, ctx):
    """Turn the message settings into the JSON Discord expects (respecting Discord's size limits)."""
    payload = {}
    content = render_template(cfg["content"], ctx).strip()
    if content:
        payload["content"] = content[:2000]
    if cfg["embed"]:
        e = {"color": cfg["color"] & 0xFFFFFF}
        title = render_template(cfg["title"], ctx).strip()
        desc = render_template(cfg["desc"], ctx).strip()
        footer = render_template(cfg["footer"], ctx).strip()
        if title:
            e["title"] = title[:256]
        if desc:
            e["description"] = desc[:4096]
        if footer:
            e["footer"] = {"text": footer[:2048]}
        if cfg["timestamp"]:
            e["timestamp"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
        if set(e) - {"color", "timestamp"}:
            payload["embeds"] = [e]
    if not payload:   # Discord rejects empty messages
        payload["content"] = f"Username `{ctx['username']}` is available"
    return payload
