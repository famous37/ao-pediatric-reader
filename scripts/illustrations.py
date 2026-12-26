"""Create the Ukrainian presentation layer from the checked AO image archive."""
import base64
import hashlib
import html
import json
import re
from pathlib import Path
from xml.etree import ElementTree as ET


def glossary(root):
    texts = [''.join(t.itertext()).strip() for t in root.findall('.//{*}text')]
    if texts[0] == 'Позначення / Labels':
        # Four of the later keys wrap one translation across two text nodes.
        if len(texts) % 2 == 0:
            line = next(i for i, s in enumerate(texts) if s in (
                'відсутній', 'збережений/ослаблений/відсутній', 'tibial nerve)'))
            texts[line-1] += ' ' + texts.pop(line)
        return list(zip(texts[2::2], texts[1::2], strict=True))
    if 'ключ' not in texts[0]:
        return []
    lines = []
    for s in texts[1:]:
        if lines and ((' —' not in s and not s.startswith('Діаметри')) or lines[-1].endswith(' —')):
            lines[-1] += ' ' + s
        else:
            lines.append(s)
    result = []
    for line in lines:
        for item in re.split(r'; (?=[^;]+ — )', line) if line.count(' — ') > 1 else [line]:
            source, _, translation = item.partition(' — ')
            if source.startswith('Casts, Splints,') and ' — ' in translation:
                source, _, translation = item.rpartition(' — ')
            result.append((source, translation) if translation else ('', source))
    return result


def clean(s):
    return re.sub(r' \((формула оригіналу без змін|числові строки збережено в оригінальній таблиці|вікові значення оригіналу збережено)\)|: значення та порядок збережено в оригіналі\.| Формули, вікові межі та числові коефіцієнти наведено без змін на оригіналі\.', '', s)


# DejaVu Sans advance widths at 100 px. SVG textLength keeps the same
# bounds on Android and iOS when a platform font is substituted.
ADVANCE = {' ': 32, '(': 39, ')': 39, ',': 32, '-': 36, '.': 32, '/': 34, '0': 64, '1': 64, '2': 64, '3': 64, '4': 64, '5': 64, '6': 64, '7': 64, '8': 64, '9': 64, ':': 34, ';': 34, '=': 84, '?': 53, 'A': 68, 'C': 70, 'D': 77, 'E': 63, 'I': 30, 'L': 56, 'M': 86, 'P': 60, 'S': 63, 'T': 61, 'V': 68, 'a': 61, 'c': 55, 'e': 62, 'h': 63, 'i': 28, 'l': 28, 'p': 63, 'v': 59, 'x': 59, '«': 61, '»': 61, 'А': 68, 'Б': 69, 'В': 69, 'Г': 61, 'Д': 78, 'З': 64, 'К': 71, 'Л': 75, 'М': 86, 'Н': 75, 'О': 79, 'П': 75, 'Р': 60, 'С': 70, 'Т': 61, 'У': 61, 'Ф': 86, 'Х': 68, 'Ш': 107, 'а': 61, 'б': 62, 'в': 59, 'г': 53, 'д': 69, 'е': 62, 'ж': 90, 'з': 53, 'и': 65, 'й': 65, 'к': 60, 'л': 64, 'м': 75, 'н': 65, 'о': 61, 'п': 65, 'р': 63, 'с': 55, 'т': 58, 'у': 59, 'ф': 86, 'х': 59, 'ц': 68, 'ч': 59, 'ш': 92, 'щ': 94, 'ь': 59, 'ю': 84, 'я': 60, 'є': 55, 'і': 28, 'ї': 28, '–': 50, '—': 100, '’': 32, '−': 84}


def positions(rows, width, height):
    boxes = []
    for i, x, y, right, bottom, center, size, lines in rows:
        widths = [sum(ADVANCE.get(c, 100) for c in line)/100 for line in lines]
        size = min(size, (bottom-y)/(1.15*len(lines)), (width-4)/max(widths))
        half = max(widths)*size/2
        center = min(width-half-2, max(half+2, center))
        boxes.append([center, half, y, bottom, widths, size])
    for j, (center, half, y, bottom, widths, size) in enumerate(boxes):
        space = half
        for k, (other, radius, top, end, *_) in enumerate(boxes):
            if j == k or min(end, bottom) <= max(y, top):
                continue
            space = min(space, (abs(center-other)-2)*half/(half+radius))
        yield center, size, [max(1, w*size*space/half) for w in widths]


def prepare(source, output):
    placements = json.loads(Path(__file__).with_name('figure-positions.json').read_text())
    index = {}
    by_digest = {}
    placed = 0
    folder = output/'ua/localized-v80'
    folder.mkdir(parents=True, exist_ok=True)
    for path in sorted((source/'ua').glob('localized-*/*.svg')):
        name = path.relative_to(source).as_posix()
        raw = path.read_text(encoding='utf-8')
        root = ET.fromstring(raw)
        image = root.find('{*}image')
        width, height = int(image.get('width')), round(float(image.get('height')))
        uri = image.get('{http://www.w3.org/1999/xlink}href')
        digest = hashlib.sha256(base64.b64decode(uri.split(',', 1)[1])).hexdigest()
        entries = [(en, clean(ua).split(" This leaflet has")[0].replace(
            " (позначення джерела: posterior tibial nerve)", "")) for en, ua in glossary(root)]
        assert all(re.search('[А-Яа-яЄєІіЇїҐґ]', ua) for en, ua in entries), name
        if not entries:
            # Existing directly translated diagrams retain all original geometry.
            data = re.sub(r'<title>.*?</title>', '<title>Ілюстрація</title>', raw)
        else:
            parts = [f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
                     '<title>Ілюстрація</title>',
                     '<desc>'+html.escape('; '.join(ua for _, ua in entries))+'</desc>',
                     f'<rect width="100%" height="100%" fill="white"/><image width="{width}" height="{height}" xlink:href="{uri}"/>']
            rows = placements.get(name, [])
            lettering = []
            for row, layout in zip(rows, positions(rows, width, height), strict=True):
                i, x, y, right, bottom, _, _, lines = row
                center, size, lengths = layout
                assert 0 <= x < right <= width and 0 <= y < bottom <= height
                assert ' '.join(lines) == entries[i][1], (name, i)
                parts.append(f'<rect x="{x}" y="{y}" width="{right-x}" height="{bottom-y}" fill="white"/>')
                for j, line in enumerate(lines):
                    baseline = (bottom+y)/2 + size*(.34+1.15*(j-(len(lines)-1)/2))
                    lettering.append(f'<text textLength="{lengths[j]:.2f}" lengthAdjust="spacingAndGlyphs" x="{center:.2f}" y="{baseline:.2f}" font-family="DejaVu Sans, sans-serif" font-size="{size:.2f}" text-anchor="middle" fill="#142d40">{html.escape(line)}</text>')
                placed += 1
            data = ''.join(parts + lettering) + '</svg>'
        ET.fromstring(data)
        target = folder/(path.parent.name.split('-')[-1]+'-'+path.name)
        target.write_text(data, encoding='utf-8')
        covered = {row[0] for row in placements.get(name, [])}
        index[name] = dict(
            path=target.relative_to(output).as_posix(), width=width, height=height,
            labels=[ua for i, (_, ua) in enumerate(entries) if i not in covered and ua != 'формулу збережено без змін'],
            terms=' '.join(ua for _, ua in entries))
        by_digest.setdefault(digest, name)
    assert len(index) == 616 and placements.keys() <= index.keys()
    print('Localized illustrations', len(index), 'inline replacements', placed)
    return index, by_digest

def article(html_text, page, index, by_png, relative, resolve):
    """Use only verified image identities. Keep original targets for language switching."""
    metadata = {}
    def image_tag(match):
        tag = match[0]
        src = re.search(r'\ssrc=["\']([^"\']+)', tag)
        if not src:
            return tag
        old = src[1]
        key = resolve(page, old)
        previous = re.search(r'\sdata-ao-localized-svg=["\']([^"\']+)', tag)
        localized = resolve(page, previous[1]) if previous else None
        entry = index.get(localized) or index.get(key) or index.get(by_png.get(key))
        if not entry:
            return tag
        new = relative(page, entry['path'])
        attrs = f' src="{new}" data-ao-localized-svg="{new}"'
        if key not in index and 'data-ao-original-png=' not in tag:
            attrs += f' data-ao-original-png="{old}"'
        if previous:
            tag = tag[:previous.start()]+tag[previous.end()+1:]
            src = re.search(r'''\ssrc=["']([^"']+)''', tag)
        tag = tag[:src.start()]+attrs+tag[src.end()+1:]
        metadata[entry['path']] = entry
        return tag
    result = re.sub(r'<img\b[^>]*>', image_tag, html_text, flags=re.I)
    if metadata:
        payload = json.dumps(metadata, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
        result = result.replace('</head>', '<script type="application/json" id="sr-illustrations">'+payload+'</script></head>', 1)
    return result
