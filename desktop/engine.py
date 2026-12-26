"""Local-only passage retrieval, extractive answers and explicit session actions."""
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from threading import RLock
import json
import math
import os
import platform
import re
import stat
import subprocess
import unicodedata

ROOT = Path(__file__).resolve().parent
WEB = ROOT.parent / "web" if (ROOT.parent / "web").exists() else ROOT.parent / "out/web"
STOP = set("and are for from how can you what when which who where why that with does this about please the into have will its these our search find tell show summarize summarise summary".split())


def terms(text):
    text = unicodedata.normalize("NFD", text.lower())
    return re.findall("[a-z0-9]+", "".join(c for c in text if not unicodedata.combining(c)))


def dot(a, b):
    return sum(x*y for x, y in zip(a, b))


def unit(values):
    length = math.sqrt(dot(values, values)) or 1
    return tuple(x/length for x in values)


class Encoder:
    """Mean-pooled WordPiece vectors from the MIT-licensed Potion model in Still."""
    def __init__(self, folder=WEB / "still/vendor/ideas"):
        self.words = json.loads((folder/"words.json").read_text())
        data = memoryview((folder/"potion.bin").read_bytes())
        n = len(self.words)
        if not n or len(data) != 260*n:
            raise ValueError("Model and vocabulary sizes do not match")
        self.scales = data[:4*n].cast("f")
        self.weights = data[4*n:].cast("b")

    @lru_cache(12000)
    def pieces(self, word):
        if len(word) > 100:
            return ()
        result, start = [], 0
        while start < len(word):
            for end in range(len(word), start, -1):
                token = ("" if start == 0 else "##") + word[start:end]
                if token in self.words:
                    result.append(self.words[token])
                    start = end
                    break
            else:
                return ()
        return tuple(result)

    def encode(self, text):
        counts = Counter(i for w in terms(text)[:512] for i in self.pieces(w))
        vec = [0.] * 256
        for i, count in counts.items():
            scale = self.scales[i] * count
            for j, value in enumerate(self.weights[i*256:(i+1)*256]):
                vec[j] += scale * value
        return unit(vec)


def sentences(text):
    for line in text.splitlines():
        for chunk in re.split(r'(?<=[.!?])\s+', line.strip().lstrip('# ')):
            if len(chunk) >= 12:
                for i in range(0, len(chunk), 550):
                    if piece := chunk[i:i+550].strip():
                        yield piece


def read_file(path):
    # A link to a private file outside Documents must never enter the index.
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as f:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size > 8*1024*1024:
            raise ValueError("Only regular files up to 8 MiB are supported")
        return f.read(8*1024*1024)


def file_text(path):
    data = read_file(path)
    if path.suffix.lower() == ".pdf":
        data = subprocess.run(["/usr/bin/pdftotext", "-f", "1", "-l", "40", "-", "-"],
                              input=data, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              timeout=10, check=True).stdout
    return data[:120000].decode("utf-8", errors="replace").replace("\x00", "").strip()


@dataclass
class Passage:
    position: int
    text: str
    vector: tuple
    words: set


class Library:
    def __init__(self, folder, encoder):
        self.folder, self.encoder = Path(folder), encoder
        self.folder.mkdir(parents=True, exist_ok=True)
        self.files, self.lock, self.skipped = {}, RLock(), []

    def refresh(self):
        if self.folder.is_symlink():
            raise ValueError("Documents must be a local folder")
        files, skipped = {}, []
        remaining = 2400
        for p in sorted(self.folder.iterdir()):
            if p.name.startswith(".") or p.suffix.lower() not in (".md", ".txt", ".pdf"):
                continue
            if remaining <= 0 or len(files) >= 80 or p.is_symlink():
                skipped.append(p.name)
                continue
            try:
                text = file_text(p)
                rows = []
                for i, line in enumerate(sentences(text)):
                    if len(rows) >= 240 or not remaining:
                        break
                    words = set(terms(line)) - STOP
                    if words:
                        rows.append(Passage(i, line, self.encoder.encode(line), words))
                        remaining -= 1
                if rows:
                    files[p.name] = (text, rows)
                else:
                    skipped.append(p.name)
            except (OSError, ValueError, subprocess.SubprocessError):
                skipped.append(p.name)
        with self.lock:
            self.files, self.skipped = files, skipped
        return len(files)

    def document(self, name):
        with self.lock:
            return self.files[name][0]

    def search(self, query, limit=3):
        words = set(terms(query)) - STOP
        if not words:
            return []
        q = self.encoder.encode(query)
        scored = []
        with self.lock:
            for name, (_, rows) in self.files.items():
                for row in rows:
                    count = len(words & row.words)
                    cosine = dot(row.vector, q)
                    if not count and cosine < .53:
                        continue
                    score = .55*cosine + .45*count/len(words)
                    if score > .19:
                        scored.append((score, name, row.position, row.text))
        seen, result = set(), []
        for score, name, position, text in sorted(scored, reverse=True):
            if text.casefold() in seen:
                continue
            seen.add(text.casefold())
            result.append(dict(name=name, text=text, line=position+1))
            if len(result) == limit:
                break
        return result

    def summary(self, name):
        with self.lock:
            items = self.files[name][1]
        rows = [r for r in items if len(r.text) >= 25] or items
        centroid = unit([sum(col) for col in zip(*(r.vector for r in rows))])
        selected = []
        for _ in range(min(3, len(rows))):
            def score(r):
                redundancy = max((dot(r.vector, s.vector) for s in selected), default=0)
                return dot(r.vector, centroid) - .48*redundancy
            best = max(rows, key=score)
            selected.append(best)
            rows = [r for r in rows if r.text.casefold() != best.text.casefold()]
            if not rows:
                break
        return [r.text for r in sorted(selected, key=lambda r:r.position)]


@dataclass(frozen=True)
class Action:
    label: str
    effect: str
    argv: tuple


# No text or file content can become an executable or a command argument.
ACTIONS = {
    "night": Action("Warm the display", "Apply a warm colour curve to this X session.", ("/usr/bin/xgamma","-rgamma","1.0","-ggamma","0.85","-bgamma","0.7")),
    "day": Action("Restore display colours", "Reset all three display channels to 1.0.", ("/usr/bin/xgamma","-gamma","1.0")),
    "awake": Action("Keep the display awake", "Disable the X screen saver for this session.", ("/usr/bin/xset","s","off")),
    "sleep": Action("Set a 5 minute timeout", "Start the X screen saver after five idle minutes.", ("/usr/bin/xset","s","300","300")),
    "left": Action("Use the left-handed mouse layout", "Swap the first and third pointer buttons.", ("/usr/bin/xmodmap","-e","pointer = 3 2 1")),
    "right": Action("Restore the mouse layout", "Return pointer buttons to their defaults.", ("/usr/bin/xmodmap","-e","pointer = default")),
}
PATTERNS = {
    "night": r"(?:turn on |enable |use )?(?:night (?:light|mode)|warm (?:my |the )?(?:screen|display)(?: colours?)?)",
    "day": r"(?:(?:turn off|disable) night (?:mode|light)|(?:restore|reset) (?:the )?(?:screen |display )?colou?rs)",
    "awake": r"(?:keep (?:the |my )?(?:screen|display) (?:awake|on)|(?:turn off|disable) (?:the )?screen ?saver)",
    "sleep": r"(?:(?:enable|restore) (?:the )?screen ?saver|(?:blank|sleep) (?:my |the )?(?:screen|display) after (?:5|five) minutes)",
    "left": r"(?:enable |use |switch to )?(?:a )?left[ -]handed mouse",
    "right": r"(?:(?:restore|reset) (?:the )?mouse(?: layout)?|(?:use )?right[ -]handed mouse)",
}


def intent(prompt):
    clean = re.sub(r"\s+", " ", prompt.strip().casefold().rstrip(".!?"))
    clean = re.sub(r"^(?:can you |could you )?(?:please )?", "", clean)
    return next((k for k, expr in PATTERNS.items() if re.fullmatch(expr,clean)), None)


def perform(key, confirm, run=subprocess.run):
    action = ACTIONS[key]
    if confirm(action) is not True:
        return "Cancelled. No settings changed."
    try:
        run(action.argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE, check=True, timeout=5, shell=False)
    except (OSError, subprocess.SubprocessError):
        return "This display or input driver could not apply the change."
    return "Applied for this session. " + action.label + "."


def status():
    mem = {line.split(':')[0]:int(line.split()[1]) for line in Path('/proc/meminfo').read_text().splitlines() if ':' in line}
    minutes = int(float(Path('/proc/uptime').read_text().split()[0])/60)
    return (f"Linux {platform.release()}   ·   {os.cpu_count()} logical CPUs\n"
            f"{mem['MemAvailable']/1048576:.1f} of {mem['MemTotal']/1048576:.1f} GiB available"
            f"   ·   {minutes} min uptime")
