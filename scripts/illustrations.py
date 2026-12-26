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
        entries = [(en, clean(ua)) for en, ua in glossary(root)]
        assert all(re.search('[А-Яа-яЄєІіЇїҐґ]', ua) for en, ua in entries), name
        if not entries:
            # Existing directly translated diagrams retain all original geometry.
            data = re.sub(r'<title>.*?</title>', '<title>Ілюстрація</title>', raw)
        else:
            parts = [f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
                     '<title>Ілюстрація</title>',
                     '<desc>'+html.escape('; '.join(ua for _, ua in entries))+'</desc>',
                     f'<rect width="100%" height="100%" fill="white"/><image width="{width}" height="{height}" xlink:href="{uri}"/>']
            for i, x, y, right, bottom, center, size, lines in placements.get(name, []):
                assert 0 <= x < right <= width and 0 <= y < bottom <= height
                assert ' '.join(lines) == entries[i][1], (name, i)
                parts.append(f'<rect x="{x}" y="{y}" width="{right-x}" height="{bottom-y}" fill="white"/>')
                for j, line in enumerate(lines):
                    baseline = (bottom+y)/2 + size*(.34+1.15*(j-(len(lines)-1)/2))
                    parts.append(f'<text x="{center}" y="{baseline:.2f}" font-family="DejaVu Sans, sans-serif" font-size="{size}" text-anchor="middle" fill="#142d40">{html.escape(line)}</text>')
                placed += 1
            data = ''.join(parts) + '</svg>'
        ET.fromstring(data)
        target = folder/(path.parent.name.split('-')[-1]+'-'+path.name)
        target.write_text(data, encoding='utf-8')
        covered = {row[0] for row in placements.get(name, [])}
        index[name] = dict(
            path=target.relative_to(output).as_posix(), width=width, height=height,
            labels=[pair for i, pair in enumerate(entries) if i not in covered],
            terms=' '.join(' '.join(pair) for pair in entries))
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
        entry = index.get(key) or index.get(by_png.get(key))
        if not entry:
            return tag
        new = relative(page, entry['path'])
        if key in index:
            tag = tag.replace('"'+old+'"', '"'+new+'"').replace("'"+old+"'", "'"+new+"'")
        elif 'data-ao-localized-svg' not in tag:
            attrs = f'data-ao-original-png="{old}" data-ao-localized-svg="{new}" src="{new}"'
            tag = tag[:src.start()]+' '+attrs+tag[src.end()+1:]
        else:
            return tag
        metadata[entry['path']] = entry
        return tag
    result = re.sub(r'<img\b[^>]*>', image_tag, html_text, flags=re.I)
    if metadata:
        payload = json.dumps(metadata, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
        result = result.replace('</head>', '<script type="application/json" id="sr-illustrations">'+payload+'</script></head>', 1)
    return result
