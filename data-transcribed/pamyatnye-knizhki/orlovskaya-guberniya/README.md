# Памятные книжки Орловской губернии — тексты

Зеркалирует [`data/pamyatnye-knizhki/orlovskaya-guberniya/`](../../../data/pamyatnye-knizhki/orlovskaya-guberniya/), там же описание изданий и ссылки. UTF-8; каждая страница начинается строкой `=== стр. N / M ===` (N — страница PDF, не печатная).

| Файл | Страниц | Метод | Дата |
|---|---:|---|---|
| `1868.txt` | 260 | сборка готового текстового слоя по координатам, [`tools/pdf_layout_text.py`](../../../tools/pdf_layout_text.py) | 2026-12-30 |
| `vision/1860.txt` | 221 | распознавание Apple Vision, 500 dpi, [`tools/pdf_vision_ocr.py`](../../../tools/pdf_vision_ocr.py) | 2026-12-30 |
| `vision/1864.txt` | 303 | то же | 2026-12-30 |
| `vision/1868.txt` | 260 | то же, независимый второй текст | 2026-12-30 |

У 1860 и 1864 годов текстового слоя в PDF нет, поэтому есть только текст Vision.

Воспроизвести:

- `python tools/pdf_layout_text.py data/pamyatnye-knizhki/orlovskaya-guberniya/1868.pdf data-transcribed/pamyatnye-knizhki/orlovskaya-guberniya/1868.txt`
- `python tools/pdf_vision_ocr.py data/pamyatnye-knizhki/orlovskaya-guberniya data-transcribed/pamyatnye-knizhki/orlovskaya-guberniya/vision`

## Ограничения

- **Это OCR без вычитки.** Метки `[?]` и `[нрзб]` не проставлены; имена, даты и цифры сверять со сканом.
- Фамилии в адрес-календарях набраны курсивом (1860, 1864) или жирным (1868) и читаются хуже остального текста. Vision часто ставит «ь» вместо «ъ» на конце слов и путает «ѣ», «и/н/п», «в/б».
- В `1868.txt` конечный «ъ» часто прочитан как «®» или «*», разрядка разбивает слова пробелами («ДУХОВНА Я»).
- В тексты 1860 и 1864 годов попадает водяной знак сайта (`BlackSearcher.RU`).
- Почти без букв в тексте Vision: 1860, страница PDF 143 (повёрнутая складная таблица), 1864, страница 40, и 1868, страница 80 (таблицы цифр); 1868, страницы 2, 146 и 158 — на скане пустые, просвечивает оборот.
