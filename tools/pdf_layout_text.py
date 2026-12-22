#!/usr/bin/env python3
"""Собирает текстовый слой PDF в порядке чтения по координатам символов.

Во многих сканах с готовым OCR строки в текстовом слое перемешаны. Скрипт не распознаёт
текст заново: он берёт символы слоя с координатами, выравнивает наклон страницы, собирает
строки сверху вниз и слева направо. Буквы не исправляются и не добавляются.
Двухколоночные участки (устойчивый пустой промежуток у середины) выводятся колонка за колонкой.

Запуск (нужен пакет pypdfium2):
  python tools/pdf_layout_text.py <вход.pdf | папка> <выход.txt | папка> [-j процессов]
Формат: каждая страница начинается строкой «=== стр. N / M ===» (N — страница PDF).
"""
import argparse, ctypes, os, statistics as st, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import pypdfium2 as pdfium
import pypdfium2.raw as raw

HYPHENS = {0x02, 0xFFFE, 0xAD}  # так pdfium отдаёт перенос в конце строки


def segments(tp):
    """Непрерывные куски строк: [(символ, l, b, r, t), …]."""
    segs, cur, space = [], [], False
    l, r, b, t = (ctypes.c_double() for _ in range(4))
    for i in range(tp.count_chars()):
        u = raw.FPDFText_GetUnicode(tp.raw, i)
        if u in (10, 13):
            if cur: segs.append(cur)
            cur, space = [], False
            continue
        if u in (32, 9, 0xA0):
            space = True
            continue
        if u == 0: continue
        raw.FPDFText_GetCharBox(tp.raw, i, l, r, b, t)
        c = ('-' if u in HYPHENS else chr(u), l.value, b.value, r.value, t.value)
        if cur:
            p = cur[-1]
            h = max(p[4] - p[2], c[4] - c[2], 4)
            # скачок на другую строку, назад или далеко вправо — новый кусок
            overlap = min(p[4], c[4]) - max(p[2], c[2])
            if overlap < -0.35 * h or c[1] < p[1] - 1.5 * h or c[1] > p[3] + 3 * h:
                segs.append(cur); cur = [(' ', c[1], c[2], c[1], c[4])] if space else []
            elif space: cur.append((' ', p[3], p[2], c[1], p[4]))
        cur.append(c); space = False
    if cur: segs.append(cur)
    return segs


def mid(seg):
    """Середина строчных букв куска: медиана, чтобы не мешали выносные элементы."""
    return st.median((c[2] + c[4]) / 2 for c in seg if c[0] != ' ')


def skew(segs):
    s = []
    for g in segs:
        k = [c for c in g if c[0].isalpha()]
        if len(k) < 24: continue
        n = len(k) // 3
        x = lambda q: st.mean((c[1] + c[3]) / 2 for c in q)
        y = lambda q: st.median(c[2] for c in q)
        dx = x(k[-n:]) - x(k[:n])
        if dx > 40: s.append((y(k[-n:]) - y(k[:n])) / dx)
    m = st.median(s) if len(s) >= 4 else 0.0
    return m if abs(m) < 0.06 else 0.0


def render(line):
    out, prev = '', None
    for x0, x1, h, text in sorted(line):
        if prev is not None: out += ' ' if x0 - prev > 0.12 * h or text[0] == ' ' else ''
        out += text; prev = x1
    return ' '.join(out.split())


def split_columns(lines, width):
    """Делит страницу на блоки; блок с пустым промежутком у середины — две колонки."""
    def gutter(line):
        a = sorted(line); best = None
        for p, q in zip(a, a[1:]):
            if q[0] - p[1] > 0.018 * width and q[0] > 0.4 * width and p[1] < 0.6 * width:
                if best is None or q[0] - p[1] > best[1] - best[0]: best = (p[1], q[0])
        if best is None: return None
        n = lambda q: sum(c.isalpha() for s in q for c in s[3])
        L = n(s for s in a if s[1] <= best[0] + 0.1); R = n(a) - L
        return best if L >= 6 and R >= 6 else None  # буквы: таблицы с цифрами не режем
    one_side = lambda ln, lo, hi: all(s[1] <= hi for s in ln) or all(s[0] >= lo for s in ln)
    out, i = [], 0
    while i < len(lines):
        j, lo, hi = i, 0.0, width
        left, right = [], []
        while j < len(lines):
            g = gutter(lines[j])
            if g is None or min(hi, g[1]) - max(lo, g[0]) < 0.012 * width: break
            # строка списка: правая часть начинается у края правой колонки, левая — у края левой;
            # подзаголовок внутри левой колонки допустим, если справа от него большой промежуток
            x = min(s[0] for s in lines[j])
            if right and abs(g[1] - st.median(right)) > 0.04 * width: break
            if abs(x - (st.median(left) if left else x)) > 0.04 * width and g[1] - g[0] < 0.05 * width: break
            if not left and g[1] - g[0] < 0.05 * width and j + 1 < len(lines) \
                    and abs(min(s[0] for s in lines[j + 1]) - x) > 0.04 * width: break  # заголовок над списком
            left.append(x); right.append(g[1])
            lo, hi = max(lo, g[0]), min(hi, g[1]); j += 1
        if j - i >= 6:
            while j < len(lines) and one_side(lines[j], lo, hi): j += 1  # хвост более длинной колонки
            m = (lo + hi) / 2
            out += [[s for s in ln if s[0] < m] for ln in lines[i:j]]
            out += [[s for s in ln if s[0] >= m] for ln in lines[i:j]]
            i = j
        else:
            out.append(lines[i]); i += 1
    return [ln for ln in out if ln]


def page_text(page):
    tp = page.get_textpage(); segs = [s for s in segments(tp) if any(c[0] != ' ' for c in s)]
    if not segs: return ''
    k = skew(segs); items = []
    for s in segs:
        x0, x1 = min(c[1] for c in s), max(c[3] for c in s)
        h = st.median(c[4] - c[2] for c in s if c[0] != ' ') or 5
        items.append((mid(s) - k * (x0 + x1) / 2, x0, x1, max(h, 4), ''.join(c[0] for c in s)))
    # длинные куски задают строки, короткие (знаки, обрывки) присоединяются к ближайшей
    lines = []
    for y, x0, x1, h, t in sorted(items, key=lambda q: -len(q[4])):
        best = None
        for ln in lines:
            d = abs(ln['y'] - y)
            if d < 0.62 * max(min(h, ln['h'] * 1.5), 4) and (best is None or d < best[0]):
                if all(min(x1, s[1]) - max(x0, s[0]) < 0.35 * (x1 - x0) or len(t) < 2 for s in ln['s']): best = (d, ln)
        if best: best[1]['s'].append((x0, x1, h, t))
        else: lines.append({'y': y, 'h': h, 's': [(x0, x1, h, t)]})
    lines.sort(key=lambda q: -q['y'])
    return '\n'.join(filter(None, map(render, split_columns([q['s'] for q in lines], page.get_width()))))


def convert(job):
    src, dst = job
    doc = pdfium.PdfDocument(src); n = len(doc); out = []; empty = 0
    for i in range(n):
        t = page_text(doc[i]); empty += not t
        out.append(f'=== стр. {i + 1} / {n} ===\n{t}'.rstrip())
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text('\n'.join(out) + '\n', encoding='utf-8')
    return src.name, n, empty


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('src', type=Path); ap.add_argument('dst', type=Path)
    ap.add_argument('-j', type=int, default=4)
    a = ap.parse_args()
    if a.src.is_dir():
        jobs = [(p, a.dst / p.relative_to(a.src).with_suffix('.txt')) for p in sorted(a.src.rglob('*.pdf'))]
    else: jobs = [(a.src, a.dst)]
    pages = empty = 0
    with ProcessPoolExecutor(a.j) as ex:
        for name, n, e in ex.map(convert, jobs):
            pages += n; empty += e
            print(f'{name}: {n} стр.' + (f', без текста: {e}' if e else ''))
    print(f'Файлов: {len(jobs)}, страниц: {pages}, без текста: {empty}')


if __name__ == '__main__':
    main()
