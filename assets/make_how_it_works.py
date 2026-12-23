"""Draw how-it-works.gif and how-it-works.png from a real check of the example release.

    uv run --with pillow assets/make_how_it_works.py

It runs a copy of check.sh that writes down each fingerprint, once on the real file and once
after one letter changed. Each code in the picture comes from those two runs.
"""

import base64
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageColor, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
RELEASE = ROOT / "example/release/tinycat-1.0.0"
OUT = ROOT / "assets"

PAPER, INK, BLUE, TAN = "#F6F0E4", "#14263D", "#5B7A99", "#C9A877"
GOOD, BAD, FAINT = "#3F7D58", "#B4532A", "#DAD9D2"
W, H, S = 1200, 900, 2


def trace(key, file, sig, tmp):
    """Run the check and return its answer with every fingerprint that it made."""
    script = (ROOT / "check.sh").read_text()
    note = 'line = floor; for (i = 0; i < n; i++) line = line " " done[i]; print line > ENVIRON["TRACE"]'
    for old, new in (
        ("    # Step 1.", '    print "D", d > ENVIRON["TRACE"]\n    # Step 1.'),
        ("    close(cmd) }\n", f"    close(cmd); {note} }}\n"),
    ):
        if script.count(old) != 1:
            raise SystemExit(f"check.sh changed, so the trace no longer fits: {old!r}")
        script = script.replace(old, new)
    (tmp / "traced.sh").write_text(script)
    env = {**os.environ, "TRACE": str(tmp / "trace.txt")}
    command = ["sh", tmp / "traced.sh", key, file, sig]
    run = subprocess.run(
        command, env=env, capture_output=True, text=True, check=False
    )  # BAD exits with 1
    first, *rest = (tmp / "trace.txt").read_text().splitlines()
    steps = [line.split() for line in rest]
    floors = [[s[1:] for s in steps[14:] if s[0] == str(f)] for f in range(7)]
    joined = steps[13][1]
    return {
        "answer": run.stderr.split(":")[0],
        "picks": re.findall("...", first.split()[1])[:14],
        "climb": [s[1:] for s in steps[:13]],
        "joined": joined,
        "floors": [f[-1][0] for f in floors],
        "sizes": [sum(map(len, f)) for f in floors],
        "chains": [chain_starts(c) for c in [joined] + [f[-1][0] for f in floors[:-1]]],
        "total": 3
        + sum(len(s) - 1 for s in steps),  # 3 more fingerprint the file itself
    }


def chain_starts(code):
    """Where the script picks up each of the 35 chains. The last 3 come from a checksum."""
    digits = [int(c, 16) for c in code]
    return digits + [int(c, 16) for c in f"{sum(15 - d for d in digits):03x}"]


def font(size, weight="mono"):
    if weight == "mono":
        return ImageFont.truetype(
            str(Path.home() / "Library/Fonts/JetBrainsMonoNerdFont-SemiBold.ttf"),
            size * S,
        )
    for i in range(12):
        f = ImageFont.truetype(
            "/System/Library/Fonts/Avenir Next.ttc", size * S, index=i
        )
        if f.getname()[1] == weight:
            return f
    raise SystemExit(f"Avenir Next has no {weight}")


CODE, BIG_CODE, CAT, BIG_CAT = font(24), font(27), font(23), font(38)
TITLE, LABEL, VERDICT = font(46, "Demi Bold"), font(26, "Medium"), font(54, "Bold")

COLS = [600 + (i - 6.5) * 78 for i in range(14)]
KEY_Y, TOP_Y, STEP = 144, 207, 41  # the key, the 7th floor, the height of a floor
JOIN_Y, CLIMB_TOP, CLIMB_LOW = 497, 555, 643
CHIP_Y, MARK_Y, PRINT_Y = 681, 719, 751


def floor_y(f):
    return TOP_Y + (6 - f) * STEP


class Frame:
    def __init__(self):
        self.im = Image.new("RGB", (W * S, H * S), PAPER)
        self.d = ImageDraw.Draw(self.im)

    def text(self, x, y, s, f, fill=INK, anchor="mm"):
        self.d.text((x * S, y * S), s, font=f, fill=fill, anchor=anchor)

    def box(self, x0, y0, x1, y1, fill=None, line=None, r=0):
        xy = (x0 * S, y0 * S, x1 * S, y1 * S)
        self.d.rounded_rectangle(
            xy, r * S, fill=fill, outline=line, width=2 * S if line else 0
        )

    def line(self, x0, y0, x1, y1, fill, w=2):
        self.d.line((x0 * S, y0 * S, x1 * S, y1 * S), fill=fill, width=int(w * S))


def draw(
    run,
    root,
    pieces,
    caption,
    word="Hello!",
    prints=0,
    marks=0,
    chips=0,
    level=-1,
    join=0,
    floors=0.0,
    count=0,
    verdict=False,
):
    """One picture. The numbers say how far each part has come."""
    f = Frame()
    bad = run["answer"] == "BAD"
    tone, code = (BAD, BAD) if bad else (BLUE, INK)
    f.text(60, 60, caption, TITLE, anchor="lm")
    if count:
        f.text(1140, 62, "fingerprints", LABEL, BLUE, "rm")
        f.text(976, 61, f"{count:,}", BIG_CODE, INK, "rm")

    f.text(100, KEY_Y, "key", LABEL, BLUE, "lm")
    f.box(
        338, KEY_Y - 23, 862, KEY_Y + 23, line=GOOD if verdict and not bad else INK, r=6
    )
    f.text(600, KEY_Y, root, BIG_CODE)
    if verdict:
        f.text(1000, KEY_Y, run["answer"], VERDICT, BAD if bad else GOOD)

    for n in range(7):
        y, done = floor_y(n), max(0.0, min(1.0, floors - n))
        for c, start in enumerate(run["chains"][n]):
            x, low, unit = 100 + c * 6, y + 13, 26 / 15
            f.box(x, low - 26, x + 3.5, low, FAINT)
            if done:
                f.box(
                    x,
                    low - unit * (start + (15 - start) * min(1, done * 1.5)),
                    x + 3.5,
                    low,
                    tone,
                )
                if start:
                    f.box(x, low - unit * start, x + 3.5, low, TAN)
        for p in range(9):
            on = done * 9 >= p + 1
            f.box(890 + p * 23, y - 6, 902 + p * 23, y + 6, tone if on else FAINT)
        if done == 1:
            if n == 6:
                f.text(600, y, run["floors"][n], BIG_CODE, BAD if bad else GOOD)
            else:
                f.text(600, y, run["floors"][n][:8], CODE, code)
        else:
            f.line(545, y, 655, y, FAINT, 3)

    for i, x in enumerate(COLS):
        f.line(
            x,
            CLIMB_TOP - 16,
            600 + (x - 600) * 0.07,
            JOIN_Y + 18,
            tone if join else FAINT,
            2,
        )
        for up in range(12):
            y = CLIMB_LOW + 14 - up * 9.2
            if level < 12 or up < 10:
                f.line(x - 14, y, x + 14, y, tone if level > up else FAINT, 3)
        if level >= 0:
            y = CLIMB_LOW + (CLIMB_TOP - CLIMB_LOW) * level / 12
            f.box(x - 32, y - 14, x + 32, y + 15, PAPER)
            f.text(x, y, run["climb"][level][i][:4], CODE, code)
        if i < chips:
            f.box(x - 35, CHIP_Y - 18, x + 35, CHIP_Y + 18, TAN, r=4)
            f.text(x, CHIP_Y, pieces[i][:4], CODE)
        f.line(x - 30, MARK_Y, x + 30, MARK_Y, FAINT, 4)
        if i < marks:
            at = x - 30 + 60 * int(run["picks"][i], 16) / 4095
            f.box(at - 4, MARK_Y - 9, at + 4, MARK_Y + 9, tone)
        if i < prints:
            f.text(x, PRINT_Y, run["picks"][i], BIG_CODE, code)
    if join:
        f.text(600, JOIN_Y, run["joined"][:8], CODE, code)

    f.box(390, 780, 810, 872, None, INK, 6)
    for row, art in enumerate((r" /\_/\ ", "( o.o )", " > ^ < ")):
        f.text(420, 800 + row * 26, art, CAT, anchor="lm")
    for i, letter in enumerate(word):
        hot = letter != "Hello!"[i]
        x = 600 + i * 26
        if hot:
            f.box(x - 14, 804, x + 14, 848, BAD, r=4)
        f.text(x, 826, letter, BIG_CAT, PAPER if hot else INK)
    return f.im.resize((W, H), Image.LANCZOS)


def story(good, bad, root, pieces):
    """Every frame with the time that it stays, in milliseconds."""
    frames = []

    def show(ms, run, caption, **state):
        frames.append((draw(run, root, pieces, caption, **state), ms))

    def climb(run, caption, pace, parts, **state):
        count = 3
        for level in range(13):
            count += 14
            show(pace, run, caption, level=level, count=count, **state)
        state |= {"level": 12, "join": 1}
        count += 1
        show(pace * 4, run, caption, count=count, **state)
        for n in range(7):
            for part in range(1, parts + 1):
                now = count + run["sizes"][n] * part // parts
                show(70, run, caption, floors=n + part / parts, count=now, **state)
            count += run["sizes"][n]
        assert count == run["total"]

    say = "The file gets a fingerprint."
    show(600, good, say)
    for i in range(1, 15):
        show(60 if i < 14 else 1000, good, say, prints=i)
    say = "It picks 14 secret numbers."
    for i in range(1, 15):
        show(60 if i < 14 else 1300, good, say, prints=14, marks=i, chips=i)
    here = {"prints": 14, "marks": 14, "chips": 14}
    climb(good, "They join until one remains.", 80, 4, **here)
    end = {**here, "level": 12, "join": 1, "floors": 7, "verdict": True}
    show(2500, good, "It equals the key.", count=good["total"], **end)
    still = frames[-1][0]

    say, word = "Change one letter.", "Hellp!"
    show(1000, bad, say, word=word, chips=14)
    for i in range(1, 15):
        show(40 if i < 14 else 700, bad, say, word=word, chips=14, prints=i)
    say = "It picks other numbers."
    for i in range(1, 15):
        show(30 if i < 14 else 700, bad, say, word=word, chips=14, prints=14, marks=i)
    climb(bad, say, 50, 2, word=word, **here)
    show(2500, bad, "It does not match.", word=word, count=bad["total"], **end)
    return frames, still


def flat_palette():
    """The exact colors, with the in-between shades that smooth edges need."""
    pairs = [(c, PAPER) for c in (INK, BLUE, TAN, GOOD, BAD, FAINT)] + [
        (INK, TAN),
        (BLUE, TAN),
        (BAD, TAN),
    ]
    shades = []
    for a, b in pairs:
        a, b = ImageColor.getrgb(a), ImageColor.getrgb(b)
        for step in range(8):
            shades += [round(p + (q - p) * step / 7) for p, q in zip(a, b)]
    return shades


def main():
    key = re.search(
        r'^PQ_OWNER="(\S{56})"$',
        (ROOT / "example/install.sh").read_text(),
        re.MULTILINE,
    )[1]
    sig = RELEASE.with_name(RELEASE.name + ".minisig2")
    # Both start with 10 bytes that name the key. The end of the key is the code that the check must reach.
    root = base64.b64decode(key)[-16:].hex()
    raw = base64.b64decode(sig.read_text().splitlines()[1])[10:]
    pieces = [raw[16 + i * 208 :][:16].hex() for i in range(14)]
    with tempfile.TemporaryDirectory() as folder:
        tmp = Path(folder)
        changed = tmp / RELEASE.name
        changed.write_text(RELEASE.read_text().replace("Hello!", "Hellp!"))
        good, bad = trace(key, RELEASE, sig, tmp), trace(key, changed, sig, tmp)
    assert (good["answer"], bad["answer"]) == ("GOOD", "BAD")
    assert good["floors"][6] == root != bad["floors"][6]

    frames, still = story(good, bad, root, pieces)
    still.save(OUT / "how-it-works.png", optimize=True)
    palette = Image.new("P", (1, 1))
    palette.putpalette(flat_palette())
    images = [
        im.quantize(palette=palette, dither=Image.Dither.NONE) for im, _ in frames
    ]
    gif = OUT / "how-it-works.gif"
    images[0].save(
        gif,
        save_all=True,
        append_images=images[1:],
        duration=[ms for _, ms in frames],
        loop=0,
    )
    if shutil.which("gifsicle"):
        subprocess.run(["gifsicle", "-O3", "--batch", gif], check=True)
    seconds = sum(ms for _, ms in frames) / 1000
    print(f"{len(frames)} frames, {seconds:.1f} s, {gif.stat().st_size / 1e6:.2f} MB")
    print(
        f"fingerprints: {good['total']:,} for the real file, {bad['total']:,} for the changed one"
    )


if __name__ == "__main__":
    main()
