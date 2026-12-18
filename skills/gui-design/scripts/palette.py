"""Inspect sRGB pairs, hue candidates or a blurred spatial color map."""
import argparse
import colorsys
import json
import re
from math import dist


def rgb(value):
    if not re.fullmatch(r"#?[0-9a-fA-F]{6}", value):
        raise argparse.ArgumentTypeError("Use six hex digits, e.g. 172554")
    return tuple(bytes.fromhex(value.lstrip("#")))


def hex_color(c):
    return "#" + bytes(c).hex()


def luminance(c):
    def linear(v):
        x = v / 255
        return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4
    return sum(w * linear(v) for w, v in zip((.2126, .7152, .0722), c))


def check(a, b):
    lo, hi = sorted(map(luminance, (a, b)))
    ratio = (hi + .05) / (lo + .05)
    return {"ratio": round(ratio, 4), "at_least_4.5": ratio >= 4.5, "at_least_3": ratio >= 3}


def wheel(seed):
    h, light, sat = colorsys.rgb_to_hls(*(v / 255 for v in seed))
    if sat == 0:
        return {"neutral": hex_color(seed), "hint": "Choose a chromatic seed for hue rotation"}
    def at(offset):
        f = colorsys.hls_to_rgb((h + offset / 360) % 1, light, sat)
        return hex_color(tuple(round(v * 255) for v in f))
    return {"seed": at(0), "adjacent": [at(-30), at(30)], "opposite": at(180),
            "split": [at(150), at(210)]}


def color_groups(im):
    # Work from unblurred swatches so that thin accents survive spatial averaging.
    indexed = im.quantize(colors=128)
    colors = indexed.getpalette()
    samples = sorted(((n, tuple(colors[3*i:3*i+3])) for n, i in indexed.getcolors()), reverse=True)
    total = im.width * im.height
    groups = {}
    for n, color in samples:
        nearest = min(groups, key=lambda c: dist(c, color), default=None)
        if nearest is None or (len(groups) < 6 and dist(nearest, color) > 42):
            nearest = color
        groups[nearest] = groups.get(nearest, 0) + n
    ranked = sorted(groups.items(), key=lambda item: -item[1])
    # Favor chromatic ink with enough area to avoid picking a single noisy pixel.
    candidates = [(n, c) for n, c in samples if n >= total * .0005 and max(c) - min(c) >= 36]
    accent = max(candidates, key=lambda pair: (max(pair[1])-min(pair[1])) * pair[0]**.2,
                 default=None)
    return {"approx_area": {hex_color(c): round(n / total, 5) for c, n in ranked},
            "accent_candidate": hex_color(accent[1]) if accent else None}


def analyze(path):
    from PIL import Image, ImageFilter, ImageOps
    with Image.open(path) as src:
        im = ImageOps.exif_transpose(src).convert("RGBA")
    im.thumbnail((1500, 1500))
    bg = Image.new("RGBA", im.size, "white")
    bg.alpha_composite(im)
    image = bg.convert("RGB")
    blurred = image.filter(ImageFilter.GaussianBlur(.04 * min(im.size)))
    grid = blurred.resize((5, 5), Image.Resampling.BOX)
    return {"matte": "#ffffff", "rows": [[hex_color(grid.getpixel((x, y))) for x in range(5)]
                                           for y in range(5)],
            **color_groups(image)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="cmd", required=True)
    pair = commands.add_parser("check")
    pair.add_argument("foreground", type=rgb)
    pair.add_argument("background", type=rgb)
    commands.add_parser("wheel").add_argument("seed", type=rgb)
    commands.add_parser("image").add_argument("path")
    a = parser.parse_args()
    if a.cmd == "check":
        result = check(a.foreground, a.background)
    elif a.cmd == "wheel":
        result = wheel(a.seed)
    else:
        result = analyze(a.path)
    print(json.dumps(result, indent=2))
