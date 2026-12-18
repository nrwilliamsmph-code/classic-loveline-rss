#!/usr/bin/env python3
"""Check that generated feeds retain exact original enclosure attributes and GUIDs."""
import argparse
import email.utils
import pathlib
import urllib.request
import xml.etree.ElementTree as ET
from generate import SOURCE, parse_source, classify
from random_feed import validate_random_feed

p = argparse.ArgumentParser()
p.add_argument('--source-file', type=pathlib.Path)
p.add_argument('--output', type=pathlib.Path, default=pathlib.Path('feeds'))
args = p.parse_args()
if args.source_file:
    data = args.source_file.read_bytes()
else:
    req = urllib.request.Request(SOURCE, headers={'User-Agent': 'ClassicLovelinePersonalFeed/1.0'})
    with urllib.request.urlopen(req, timeout=90) as response:
        data = response.read()
source = {i.findtext('guid'): i for i in parse_source(data)}
paths = sorted(p for p in args.output.glob('*.xml') if p.stem.isdigit())
assert paths, 'No RSS files found'
seen = set()
for path in paths:
    entries = ET.parse(path).getroot().findall('channel/item')
    assert entries, f'No items in {path}'
    dates = []
    for entry in entries:
        guid = entry.findtext('guid')
        assert guid not in seen and guid in source, f'Duplicate/unknown GUID: {guid}'
        seen.add(guid)
        original = source[guid]
        assert entry.find('guid').attrib == original.find('guid').attrib
        assert entry.find('enclosure').attrib == original.find('enclosure').attrib
        date = email.utils.parsedate_to_datetime(entry.findtext('pubDate')).date()
        assert date == classify(original)[0]
        assert str(date.year) == path.stem
        dates.append(date)
    assert dates == sorted(dates), f'Wrong ordering in {path}'
    expected = {g for g, i in source.items() if classify(i)[0] is not None
                and str(classify(i)[0].year) == path.stem and i.find('enclosure') is not None
                and i.find('enclosure').get('url', '').startswith(('http://', 'https://'))}
    assert {i.findtext('guid') for i in entries} == expected, f'Missing or extra enclosure in {path}'
    print(f'PASS {path.name}: {len(entries)} original GUIDs and enclosures, correct dates and ordering')
print(f'PASS: {len(seen)} total records across {len(paths)} files')

validate_random_feed(args.output)
