"""ReconcileDesk · локальный анализ повторов в отзывах. Python 3.10+."""
import argparse
import csv
import re
from collections import Counter
from html import escape
from pathlib import Path

# Four functions from Matt Van Horn's last30days-skill, MIT (see LICENSE).
# skills/last30days/scripts/lib/dedupe.py @ 736e2ea715d52645f14542f448980166d49d5a05
def normalize_text(text: str) -> str:
    text = re.sub(r"[^\w\s]", " ", text.lower())
    return re.sub(r"\s+", " ", text).strip()


def _ngrams_of_normalized(norm: str, n: int = 3) -> set[str]:
    if len(norm) < n:
        return {norm} if norm else set()
    return {norm[index:index + n] for index in range(len(norm) - n + 1)}


def get_ngrams(text: str, n: int = 3) -> set[str]:
    return _ngrams_of_normalized(normalize_text(text), n)


def jaccard_similarity(left: set[str], right: set[str]) -> float:
    if not left or not right:
        return 0.0
    union = left | right
    if not union:
        return 0.0
    return len(left & right) / len(union)


# End upstream excerpt.


def load(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        header = stream.readline()
        stream.seek(0)
        reader = csv.DictReader(stream, delimiter=";" if ";" in header else ",")
        if not {"source", "text"} <= set(reader.fieldnames or []):
            raise ValueError("Нужны колонки source и text")
        rows = []
        for i, row in enumerate(reader, 1):
            text = (row.get("text") or "").strip()
            if not normalize_text(text):
                continue
            if len(text) > 2000 or len(rows) >= 500:
                raise ValueError("Лимит — 500 отзывов по 2000 символов")
            rows.append((i, (row.get("source") or "").strip() or "Без источника", text))
        if not rows:
            raise ValueError("Нет отзывов для анализа")
        return rows


def groups(rows, threshold):
    if not 0 < threshold <= 1:
        raise ValueError("Порог должен быть больше 0 и не выше 1")
    clusters = []
    for row in rows:
        norm = normalize_text(row[2].replace("Ё", "Е").replace("ё", "е"))
        grams = get_ngrams(norm)
        best, match = 0, None
        for ref, tokens, members in clusters:
            score = 1 if ref == norm else (0 if min(len(norm), len(ref)) < 12
                                           else jaccard_similarity(grams, tokens))
            if score >= threshold and score > best:
                best, match = score, members
        if match is None:
            clusters.append((norm, grams, [(row, 1)]))
        else:
            match.append((row, best))
    return sorted((c[2] for c in clusters), key=len, reverse=True)


def report(rows, threshold):
    result = groups(rows, threshold)
    count = len(rows) - len(result)
    parts = ['''<!doctype html><html lang="ru"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ReconcileDesk · Обзор отзывов</title>
<style>body{max-width:840px;margin:5vh auto;padding:0 5%;background:#f4f5ef;
color:#153b35;font:16px/1.55 system-ui;overflow-wrap:anywhere}h1{font-size:clamp(30px,6vw,50px);
letter-spacing:-.05em;margin:12px 0}header{background:#123d35;color:white;
padding:24px;border-radius:16px}strong{color:#cbf88c}article{background:white;
margin:12px 0;padding:18px;border-radius:12px}p{margin:6px 0 14px}small{color:#44665e}
b{font-size:14px;letter-spacing:.05em}summary{cursor:pointer}</style>
<body><b>RECONCILEDESK &nbsp; / &nbsp; ОБЗОР ОТЗЫВОВ</b><h1>Повторы в отзывах</h1>''',
             f'<header><strong>{count} из {len(rows)}</strong> · возможные повторы после первого отзыва'
             f'<br>Групп с повторами — {sum(len(g)>1 for g in result)} · порог сходства {threshold:.1%}</header>',
             '<p>Сверьте смысл вручную. Похожая формулировка может выражать противоположное мнение. '
             'Номера соответствуют порядку записей без заголовка CSV.</p>',
             '<h2>Источники</h2>',
             ' · '.join(f'{escape(k)} — {v}' for k, v in Counter(r[1] for r in rows).most_common()),
             '<h2>На проверку</h2>']
    if not count:
        parts.append('<p>Совпадений при этом пороге нет.</p>')
    parts.append('<section>')
    for group in result:
        if len(group) == 1:
            continue
        parts.append(f'<article><b>Группа из {len(group)} отзывов</b><hr>')
        for j, ((i, source, text), score) in enumerate(group):
            label = f'{score:.1%} сходства с первым' if j else 'Образец'
            parts.append(f'<small>№ {i} · {escape(source)} · {label}</small><p>{escape(text)}</p>')
        parts.append('</article>')
    parts.append('</section><details><summary>Одиночные отзывы</summary>')
    for group in result:
        if len(group) == 1:
            (i, source, text), _ = group[0]
            parts.append(f'<article>№ {i} · {escape(source)}<p>{escape(text)}</p></article>')
    return ''.join(parts) + '</details></body></html>'


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", nargs="?", default="demo.csv")
    parser.add_argument("--threshold", type=float, default=.80)
    parser.add_argument("--out", type=Path, default=Path("report.html"))
    args = parser.parse_args()
    try:
        if args.out.suffix.lower() != ".html":
            raise ValueError("Выберите файл с расширением .html")
        args.out.write_text(report(load(args.csv), args.threshold), encoding="utf-8")
        print(args.out.resolve())
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(str(exc))
