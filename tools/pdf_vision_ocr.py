#!/usr/bin/env python3
"""Распознаёт печатные PDF через Apple Vision (только macOS): папка PDF → папка .txt с теми же именами.

Запуск: python tools/pdf_vision_ocr.py <папка_pdf> <папка_txt> [-j 2] [--dpi 500]
Нужны swiftc (Xcode Command Line Tools) и пакет pypdfium2. Один процесс занимает около 0,4 ГБ памяти.
Готовые файлы пропускаются, поэтому прерванный запуск можно повторить той же командой.
"""
import argparse, os, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pypdfium2

SWIFT = Path(__file__).with_name('pdf_vision_ocr.swift')


def ocr(exe, pdf, out, dpi):
    n = len(pypdfium2.PdfDocument(pdf))
    r = subprocess.run([exe, str(pdf), '1', str(n), str(dpi)], capture_output=True, text=True)
    pages = [int(x) for x in re.findall(r'^=== стр\. (\d+) / \d+ ===$', r.stdout, re.M)]
    if r.returncode or pages != list(range(1, n + 1)):
        print('ОШИБКА', pdf.name, f'страниц {len(pages)} из {n}', r.stderr.strip()[-300:], file=sys.stderr, flush=True)
        return False
    tmp = out.with_suffix('.tmp'); tmp.write_text(r.stdout, encoding='utf-8'); os.replace(tmp, out)
    print(out.name, n, flush=True)
    return True


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('src', type=Path); p.add_argument('dst', type=Path)
    p.add_argument('-j', type=int, default=2); p.add_argument('--dpi', type=int, default=500)
    o = p.parse_args()
    o.dst.mkdir(parents=True, exist_ok=True)
    todo = [(f, o.dst / (f.stem + '.txt')) for f in sorted(o.src.glob('*.pdf'))]
    with tempfile.TemporaryDirectory() as d, ThreadPoolExecutor(o.j) as ex:
        exe = os.path.join(d, 'vocr')
        subprocess.run(['swiftc', '-O', '-o', exe, str(SWIFT)], check=True)
        ok = list(ex.map(lambda t: ocr(exe, *t, o.dpi), [t for t in todo if not t[1].exists()]))
    sys.exit(not all(ok))


if __name__ == '__main__':
    main()
