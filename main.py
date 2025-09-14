#!/usr/bin/env python3
"""
screenpattern: Generate programmatic display test patterns for arbitrary screen sizes.
"""
import argparse
import os
import random
from PIL import Image, ImageDraw
import colorsys

def ensure_dir(path: str) -> None:
    if path and not os.path.exists(path):
        os.makedirs(path, exist_ok=True)

def qlevels(depth: int) -> int:
    return max(1, min(8, int(depth)))

def qvalue(levels: int) -> int:
    # levels is bit depth (1..8)
    steps = (1 << levels) - 1
    return int(round(random.randint(0, steps) * (255.0 / steps)))

def rand_color(mode: str, depth: int):
    levels = qlevels(depth)
    if mode == "mono":
        v = qvalue(levels)
        return v
    return (qvalue(levels), qvalue(levels), qvalue(levels))

def color_distance_sq(a, b) -> int:
    return sum((int(x) - int(y)) ** 2 for x, y in zip(a, b))

def contrasting_pair(depth: int):
    # Try to pick two sufficiently different colors for visibility
    a = (qvalue(qlevels(depth)), qvalue(qlevels(depth)), qvalue(qlevels(depth)))
    for _ in range(16):
        b = (qvalue(qlevels(depth)), qvalue(qlevels(depth)), qvalue(qlevels(depth)))
        if color_distance_sq(a, b) >= 80**2:
            return a, b
    return a, b  # fall back

def reduce_bit_depth(img: Image.Image, depth: int, mode: str) -> Image.Image:
    depth = qlevels(depth)
    if mode == "mono" and depth == 1:
        return img.convert("1")
    levels = (1 << depth) - 1
    def scale_val(i: int) -> int:
        v = round(i * levels / 255.0)
        return int(round(v * (255.0 / levels)))
    lut = [scale_val(i) for i in range(256)]
    if img.mode == "L":
        return img.point(lut)
    if img.mode == "RGB":
        r, g, b = img.split()
        return Image.merge("RGB", (r.point(lut), g.point(lut), b.point(lut)))
    return img

def pattern_checkered(width: int, height: int, mode: str, depth: int) -> Image.Image:
    tile = max(4, min(width, height) // 12)
    if mode == "mono":
        img = Image.new("L", (width, height), 255)
        draw = ImageDraw.Draw(img)
        for y in range(0, height, tile):
            for x in range(0, width, tile):
                if ((x // tile) + (y // tile)) % 2 == 0:
                    draw.rectangle([x, y, x + tile - 1, y + tile - 1], fill=0)
        return img
    # color: alternate two random contrasting colors for clarity
    cA, cB = contrasting_pair(depth)
    img = Image.new("RGB", (width, height), cB)
    draw = ImageDraw.Draw(img)
    for y in range(0, height, tile):
        for x in range(0, width, tile):
            if ((x // tile) + (y // tile)) % 2 == 0:
                draw.rectangle([x, y, x + tile - 1, y + tile - 1], fill=cA)
    return img

def pattern_gradient(width: int, height: int, mode: str) -> Image.Image:
    if mode == "mono":
        img = Image.new("L", (width, height))
        for x in range(width):
            val = int(round(255 * x / max(1, width - 1)))
            for y in range(height):
                img.putpixel((x, y), val)
        return img
    img = Image.new("RGB", (width, height))
    for x in range(width):
        hue = x / max(1, width - 1)
        r, g, b = colorsys.hsv_to_rgb(hue, 1.0, 1.0)
        color = (int(r * 255), int(g * 255), int(b * 255))
        for y in range(height):
            img.putpixel((x, y), color)
    return img

def pattern_rule30(width: int, height: int, mode: str, depth: int) -> Image.Image:
    mono = (mode == "mono")
    if mono:
        img = Image.new("L", (width, height), 255)
        on = 0
        off = 255
    else:
        # choose a background and then assign a random "on" color per row
        bg = (255, 255, 255)
        img = Image.new("RGB", (width, height), bg)
    row = [0] * width
    if width > 0:
        row[width // 2] = 1
    rule = 0b00011110
    for y in range(height):
        on_color = rand_color(mode, depth) if not mono else None
        for x in range(width):
            if row[x]:
                if mono:
                    img.putpixel((x, y), on)
                else:
                    img.putpixel((x, y), on_color)
            else:
                if mono:
                    img.putpixel((x, y), off)
                # else: background already set
        nxt = [0] * width
        for x in range(width):
            a = row[x - 1] if x > 0 else 0
            b = row[x]
            c = row[x + 1] if x < width - 1 else 0
            idx = (a << 2) | (b << 1) | c
            nxt[x] = (rule >> idx) & 1
        row = nxt
    return img

def pattern_life(width: int, height: int, mode: str, depth: int) -> Image.Image:
    mono = (mode == "mono")
    if mono:
        img = Image.new("L", (width, height), 0)
        live = 255
        dead = 0
    else:
        img = Image.new("RGB", (width, height), (0, 0, 0))
    g = [[1 if random.random() < 0.12 else 0 for _ in range(width)] for _ in range(height)]
    steps = max(8, min(40, (width * height) // 15000))
    for _ in range(steps):
        ng = [[0] * width for _ in range(height)]
        for y in range(height):
            for x in range(width):
                n = 0
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        if dx == 0 and dy == 0:
                            continue
                        yy = y + dy
                        xx = x + dx
                        if 0 <= xx < width and 0 <= yy < height and g[yy][xx]:
                            n += 1
                if g[y][x] == 1 and n in (2, 3):
                    ng[y][x] = 1
                elif g[y][x] == 0 and n == 3:
                    ng[y][x] = 1
        g = ng
    if mono:
        for y in range(height):
            for x in range(width):
                img.putpixel((x, y), live if g[y][x] else dead)
    else:
        for y in range(height):
            for x in range(width):
                if g[y][x]:
                    img.putpixel((x, y), rand_color(mode, depth))
    return img

def pattern_random(width: int, height: int, mode: str, depth: int) -> Image.Image:
    levels = qlevels(depth)
    if mode == "mono":
        img = Image.new("L", (width, height))
        for y in range(height):
            for x in range(width):
                img.putpixel((x, y), qvalue(levels))
        return img
    img = Image.new("RGB", (width, height))
    for y in range(height):
        for x in range(width):
            img.putpixel((x, y), rand_color(mode, depth))
    return img

def make_image(width: int, height: int, mode: str, depth: int, pattern: str) -> Image.Image:
    pattern = pattern.lower()
    mode = mode.lower()
    if pattern == "checkered":
        img = pattern_checkered(width, height, mode, depth)
    elif pattern == "gradient":
        img = pattern_gradient(width, height, mode)
    elif pattern == "rule30":
        img = pattern_rule30(width, height, mode, depth)
    elif pattern == "life":
        img = pattern_life(width, height, mode, depth)
    elif pattern == "random":
        img = pattern_random(width, height, mode, depth)
    else:
        raise SystemExit(f"Unsupported pattern: {pattern}")
    img = reduce_bit_depth(img, depth, mode)
    return img

def main():
    p = argparse.ArgumentParser(
        prog="screenpattern",
        description="Generate programmatic display test patterns (mono/color, bit depth, styles).",
    )
    p.add_argument("--height", type=int, required=True)
    p.add_argument("--width", type=int, required=True)
    p.add_argument("--mode", choices=["mono", "color"], default="color")
    p.add_argument("--depth", type=int, default=8)
    p.add_argument("--pattern", choices=["checkered", "gradient", "rule30", "life", "random"], default="checkered")
    p.add_argument("--seed", type=int, default=None)
    p.add_argument("--output", default=".")
    args = p.parse_args()

    if args.height <= 0 or args.width <= 0:
        raise SystemExit("height and width must be positive integers")
    if not (1 <= args.depth <= 8):
        raise SystemExit("depth must be between 1 and 8 bits")

    if args.seed is None:
        random.seed()
    else:
        random.seed(args.seed)

    img = make_image(args.width, args.height, args.mode, args.depth, args.pattern)
    ensure_dir(args.output)
    fname = f"{args.width}x{args.height}_{args.depth}bit_{args.mode}_{args.pattern}.png"
    fpath = os.path.join(args.output, fname)
    img.save(fpath, format="PNG")
    print(f"Saved: {fpath}")

if __name__ == "__main__":
    main()
