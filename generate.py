#!/usr/bin/env python3
"""Build unofficial, date-ordered pointers to publicly listed G.I.O. recordings."""
import argparse
import collections
import csv
import datetime as dt
import email.utils
import html
import pathlib
import re
import shutil
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from random_feed import write_random_feed

SOURCE = 'https://feeds.podcastmirror.com/GIO'
ITUNES = 'http://www.itunes.com/dtds/podcast-1.0.dtd'
ATOM = 'http://www.w3.org/2005/Atom'
ET.register_namespace('itunes', ITUNES)
ET.register_namespace('atom', ATOM)
DATE = re.compile(r'(?<!\d)(\d{1,2})\s*[/.-]\s*(\d{1,2})\s*[/.-]\s*((?:19|20)\d{2})(?!\d)')
WEEKDAY = re.compile(r'\b(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\s+Night\s+Show\b', re.I)
CLASSIC = re.compile(r'^(GLL Episode\b|LoveLine\b|LLBC Episode\b)', re.I)


def plain(value):
    return ' '.join(html.unescape(re.sub(r'<[^>]+>', '', value or '')).split())


def dates(value):
    result = []
    for m in DATE.finditer(value):
        try:
            date = dt.date(int(m[3]), int(m[1]), int(m[2]))
        except ValueError:
            continue
        if 1983 <= date.year <= 2005:
            result.append(date)
    return result


def classify(item):
    title = item.findtext('title', '')
    description = plain(item.findtext('description', ''))
    header = re.split(r'\bSource\b', description, maxsplit=1, flags=re.I)[0][:300]
    if not CLASSIC.match(title):
        return None, header, ['Not a Classic Loveline entry']
    hdr_dates, title_dates = dates(header), dates(title)
    date = next(iter(hdr_dates or title_dates), None)
    if date is None:
        return None, header, ['No unambiguous broadcast date in header or title']
    notes = []
    if title_dates and hdr_dates and title_dates[0] != date:
        notes.append('Title date differs: ' + title_dates[0].isoformat() + '; using original recording date from description')
    if len(set(hdr_dates)) > 1:
        notes.append('Multiple dates in header; using first broadcast date')
    day = WEEKDAY.search(header)
    if day and date.strftime('%A').lower() != day[1].lower():
        notes.append('Header weekday conflicts with stated date; date retained for review')
    return date, header, notes


def add(parent, tag, value, attrib=None):
    child = ET.SubElement(parent, tag, attrib or {})
    child.text = value
    return child


def tag(name):
    return '{' + ITUNES + '}' + name


def parse_source(source_bytes):
    channel = ET.fromstring(source_bytes).find('channel')
    if channel is None:
        raise ValueError('Source is not RSS with a channel')
    items = channel.findall('item')
    # Avoid replacing an archive with a partial/error response.
    if len(items) < 1000:
        raise ValueError(f'Unexpectedly small source feed: {len(items)} entries')
    return items


def build(source_bytes, out, base_url=None, years=None):
    items = parse_source(source_bytes)
    out = pathlib.Path(out)
    out.mkdir(parents=True, exist_ok=True)
    groups = collections.defaultdict(list)
    audit = []
    seen = set()
    for item in items:
        title = item.findtext('title', '')
        guid = item.findtext('guid', '').strip()
        enclosure = item.find('enclosure')
        audio = enclosure.get('url', '') if enclosure is not None else ''
        date, header, notes = classify(item)
        state = 'included'
        if date is None:
            state = 'excluded'
        elif not audio or urllib.parse.urlsplit(audio).scheme not in ('http', 'https'):
            state = 'excluded'
            notes.append('No valid audio enclosure')
        elif not guid or guid in seen:
            state = 'excluded'
            notes.append('Missing or duplicate GUID')
        else:
            seen.add(guid)
            groups[date.year].append((date, item, guid, header))
        audit.append(dict(title=title, date=date.isoformat() if date else '', status=state, guid=guid,
                          notes='; '.join(notes), audio_url=audio))
    if sum(map(len, groups.values())) < 1000:
        raise ValueError('Too few playable recordings; check source format before publishing')
    selected = sorted(groups if years is None else years)
    if any(year not in groups for year in selected):
        raise ValueError('Requested year not present in source')
    # Report repeated dates and distinguish alternate recordings without dropping them.
    repeats = {(y, date) for y, group in groups.items()
               for date, n in collections.Counter(row[0] for row in group).items() if n > 1}
    for row in audit:
        if row['date'] and row['status'] == 'included':
            date = dt.date.fromisoformat(row['date'])
            if (date.year, date) in repeats:
                row['notes'] = '; '.join(filter(None, [row['notes'], 'Multiple entries on this broadcast date; all retained']))
    for year in selected:
        root = ET.Element('rss', version='2.0')
        channel = ET.SubElement(root, 'channel')
        add(channel, 'title', f'Classic Loveline — {year} (Unofficial chronological index)')
        add(channel, 'link', 'https://superfangiovanni.com')
        add(channel, 'description', f'Unofficial chronological index of {year} recordings listed in G.I.O. Get It On. Audio is delivered by the original hosts. Visit superfangiovanni.com for full show notes and to support Giovanni.')
        add(channel, 'language', 'en-us')
        add(channel, tag('author'), 'Superfan Giovanni (original source); unofficial listener index')
        add(channel, tag('explicit'), 'true')
        add(channel, tag('type'), 'episodic')
        add(channel, tag('block'), 'yes')  # Not intended for podcast directories.
        if base_url:
            ET.SubElement(channel, '{'+ATOM+'}link', href=base_url.rstrip('/')+f'/{year}.xml', rel='self', type='application/rss+xml')
        # Year-specific podcast artwork (published with the feeds).
        cover = pathlib.Path(__file__).resolve().parent / 'artwork' / f'{year}.jpg'
        if cover.is_file():
            artwork_out = out / 'artwork'
            artwork_out.mkdir(exist_ok=True)
            shutil.copyfile(cover, artwork_out / cover.name)
            if base_url:
                ET.SubElement(channel, tag('image'), href=base_url.rstrip('/') + f'/artwork/{year}.jpg')
        group = sorted(groups[year], key=lambda row: (row[0], row[2]))
        for date, item, guid, header in group:
            ep = ET.SubElement(channel, 'item')
            original_title = item.findtext('title', '')
            # The factual guest label makes GLL episode numbers usable in a player.
            guest = re.search(r'\(feat\.\s*(.*?)\)', header, flags=re.I)
            title = f'{date.isoformat()} | {original_title}'
            if guest:
                title += ' — ' + guest[1].strip()
            if sum(1 for d, i, _, _ in group if d == date and i.findtext('title') == original_title) > 1:
                # Stable source post ID distinguishes alternate source listings.
                title += ' [source ' + (urllib.parse.parse_qs(urllib.parse.urlsplit(guid).query).get('p', [guid])[0]) + ']'
            add(ep, 'title', title)
            link = item.findtext('link', 'https://superfangiovanni.com')
            add(ep, 'link', link)
            original_guid = item.find('guid')
            add(ep, 'guid', guid, dict(original_guid.attrib))
            # Noon UTC keeps the displayed date on the original US broadcast day.
            timestamp = dt.datetime.combine(date, dt.time(12), tzinfo=dt.timezone.utc)
            add(ep, 'pubDate', email.utils.format_datetime(timestamp, usegmt=True))
            add(ep, 'description', f'Broadcast date: {date.isoformat()}. Original listing and show notes: <a href="{html.escape(link, quote=True)}">G.I.O. Get It On</a>.')
            ET.SubElement(ep, 'enclosure', dict(item.find('enclosure').attrib))
            for name in ['duration', 'explicit', 'episodeType']:
                value = item.findtext(tag(name))
                if value is not None:
                    add(ep, tag(name), value)
        ET.indent(root, space='  ')
        target = out / f'{year}.xml'
        tmp = target.with_suffix('.tmp')
        ET.ElementTree(root).write(tmp, encoding='utf-8', xml_declaration=True)
        tmp.replace(target)
        print(f'{year}: {len(group)} playable entries ({group[0][0]} through {group[-1][0]})')
    # Audit the entire source locally, but only publish RSS and a simple index.
    with (out.parent / (out.name + '-audit.csv')).open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=list(audit[0]))
        writer.writeheader()
        writer.writerows(audit)
    links = '\n'.join(f'<li><a href="{y}.xml">{y} RSS feed</a> ({len(groups[y])} recordings)</li>' for y in selected)
    # Publish the shuffled archive only during a full build.
    if years is None:
        random_count = write_random_feed(out, selected, base_url)
        links += f'<li><a href="random.xml">Random (shuffled archive) RSS feed</a> ({random_count} recordings)</li>'
    else:
        (out / 'random.xml').unlink(missing_ok=True)
    (out / 'index.html').write_text('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="robots" content="noindex,nofollow"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Unofficial Classic Loveline index</title><h1>Classic Loveline — chronological feeds</h1><p>Unofficial date index; audio is hosted by the original providers. <a href="https://superfangiovanni.com">Original source and support</a>.</p><ul>' + links + '</ul></html>', encoding='utf-8')
    (out / 'robots.txt').write_text('User-agent: *\nDisallow: /\n', encoding='utf-8')
    print(f'Source: {len(items)} entries; {sum(map(len, groups.values()))} playable dated entries; {sum(r["status"] != "included" for r in audit)} excluded. Review {out.name}-audit.csv.')
    return groups, audit


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source-file', type=pathlib.Path, help='Use saved RSS instead of downloading')
    p.add_argument('--year', type=int, action='append', help='Repeat to build selected years; omit for all')
    p.add_argument('--output', default='feeds')
    p.add_argument('--base-url', help='Published base URL, for RSS self links')
    args = p.parse_args()
    if args.source_file:
        data = args.source_file.read_bytes()
    else:
        req = urllib.request.Request(SOURCE, headers={'User-Agent': 'ClassicLovelinePersonalFeed/1.0'})
        with urllib.request.urlopen(req, timeout=90) as res:
            data = res.read()
    build(data, args.output, args.base_url, args.year)


if __name__ == '__main__':
    main()
