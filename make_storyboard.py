"""Build a 3x6 storyboard contact sheet from preview stills.

Each panel is stamped with the timeline timestamp and the spoken caption word
active at that frame, using word timings from story_config.json.
"""
import json
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
CONFIG = json.loads((ROOT / 'story_config.json').read_text())
BUILD = ROOT / 'build'
OUT = BUILD / 'preview_sheet.jpg'
FPS = CONFIG['fps']
WORDS = CONFIG['words']

FONT_BOLD = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
PANEL_W, PANEL_H, LABEL_H = 240, 427, 38
COLS, ROWS = 3, 6
GAP = 8
BG = '#111111'
LABEL_BG = '#0B0F1A'
GOLD = '#FFDD33'
WHITE = '#FFFFFF'


def word_at(frame):
    t = (frame - 1) / FPS
    for w in WORDS:
        if w['start'] <= t < w['end']:
            return t, w['text']
    # Pause between words: use the nearest word so every panel is labelled.
    prev = None
    nxt = None
    for w in WORDS:
        if w['end'] <= t:
            prev = w
        if w['start'] > t and nxt is None:
            nxt = w
    chosen = prev or nxt or WORDS[0]
    return t, chosen['text']


def frame_no(path):
    m = re.search(r'(\d+)', path.stem)
    return int(m.group(1)) if m else 0


def main():
    shots = sorted(BUILD.glob('shot_*.png'), key=frame_no)
    if not shots:
        raise SystemExit('No preview stills found in build/shot_*.png')
    try:
        font = ImageFont.truetype(FONT_BOLD, 22)
        font_small = ImageFont.truetype(FONT_BOLD, 18)
    except OSError:
        font = ImageFont.load_default()
        font_small = font
    cell_w, cell_h = PANEL_W, PANEL_H + LABEL_H
    sheet_w = COLS * cell_w + (COLS + 1) * GAP
    sheet_h = ROWS * cell_h + (ROWS + 1) * GAP
    sheet = Image.new('RGB', (sheet_w, sheet_h), BG)
    draw = ImageDraw.Draw(sheet)
    for i, path in enumerate(shots[: COLS * ROWS]):
        frame = frame_no(path)
        t, word = word_at(frame)
        col, row = i % COLS, i // COLS
        x = GAP + col * (cell_w + GAP)
        y = GAP + row * (cell_h + GAP)
        img = Image.open(path).convert('RGB')
        img = img.resize((PANEL_W, PANEL_H), Image.LANCZOS)
        caption_draw = ImageDraw.Draw(img)
        word = word.upper()
        caption_fill = '#FFFFFF' if i % 2 == 0 else '#00FFFF'
        caption_draw.text((PANEL_W // 2, int(PANEL_H * .82)), word, font=font, anchor='mm', fill=caption_fill, stroke_width=3, stroke_fill='#000000')
        sheet.paste(img, (x, y + LABEL_H))
        draw.rectangle([x, y, x + cell_w, y + LABEL_H], fill=LABEL_BG)
        label = f'{t:05.1f}s  {word}'
        # Gold timestamp, white word.
        stamp = f'{t:05.1f}s'
        draw.text((x + 8, y + 8), stamp, font=font_small, fill=GOLD)
        tw = draw.textlength(stamp, font=font_small)
        draw.text((x + 14 + tw, y + 8), word, font=font_small, fill=WHITE)
        draw.rectangle([x, y, x + cell_w - 1, y + cell_h - 1], outline='#2A3348', width=1)
    sheet.save(OUT, quality=90)
    print(f'STORYBOARD_COMPLETE {OUT} panels={min(len(shots), COLS*ROWS)} size={sheet.size}')


if __name__ == '__main__':
    main()
