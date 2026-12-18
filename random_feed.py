"""Stable, shuffled index of all publicly listed playable Loveline recordings."""
import copy
import datetime as dt
import email.utils
import hashlib
import pathlib
import shutil
import xml.etree.ElementTree as ET

ITUNES = 'http://www.itunes.com/dtds/podcast-1.0.dtd'
ATOM = 'http://www.w3.org/2005/Atom'
EPOCH = dt.datetime(2006, 1, 1, tzinfo=dt.timezone.utc)
SPAN = int((dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc) - EPOCH).total_seconds())
# This version string is part of the permanent identity/order. Do not change it.
SALT = 'classic-loveline-random-v1:'


def shuffled_identity(original_guid):
    digest = hashlib.sha256((SALT + original_guid).encode('utf-8')).hexdigest()
    guid = 'urn:sha256:' + digest
    date = EPOCH + dt.timedelta(seconds=int(digest[:16], 16) % SPAN)
    return guid, date


def write_random_feed(out, years, base_url=None):
    out = pathlib.Path(out)
    root = ET.Element('rss', version='2.0')
    channel = ET.SubElement(root, 'channel')
    def add(name, value):
        ET.SubElement(channel, name).text = value
    add('title', 'Classic Loveline — Random (Unofficial shuffled archive)')
    add('link', 'https://superfangiovanni.com')
    add('description', 'Unofficial shuffled index of recordings from the public G.I.O. Get It On RSS feed. Episode dates are deliberately synthetic to keep a random order; the actual broadcast date is in each episode title and description. Sort by oldest first or newest first for a fixed randomized sequence. Audio comes directly from the original hosting providers. Support Giovanni at superfangiovanni.com.')
    add('language', 'en-us')
    add('{'+ITUNES+'}author', 'Superfan Giovanni (original source); unofficial listener index')
    add('{'+ITUNES+'}explicit', 'true')
    add('{'+ITUNES+'}type', 'episodic')
    add('{'+ITUNES+'}block', 'yes')
    if base_url:
        ET.SubElement(channel, '{'+ATOM+'}link', href=base_url.rstrip('/')+'/random.xml', rel='self', type='application/rss+xml')
    cover = pathlib.Path(__file__).resolve().parent / 'artwork' / 'random.jpg'
    if cover.is_file():
        artwork_out = out / 'artwork'
        artwork_out.mkdir(exist_ok=True)
        shutil.copyfile(cover, artwork_out / cover.name)
        if base_url:
            ET.SubElement(channel, '{'+ITUNES+'}image', href=base_url.rstrip('/')+'/artwork/random.jpg')
    episodes = []
    for year in years:
        for original in ET.parse(out / f'{year}.xml').getroot().findall('channel/item'):
            ep = copy.deepcopy(original)
            guid, date = shuffled_identity(original.findtext('guid'))
            ep.find('guid').text = guid
            ep.find('guid').attrib.clear()
            ep.find('guid').set('isPermaLink', 'false')
            ep.find('pubDate').text = email.utils.format_datetime(date, usegmt=True)
            episodes.append((date, guid, ep))
    # Ascending order for consistency with yearly feeds. Players that sort newest
    # first get the same fixed random sequence in reverse. Ties are deterministic.
    episodes.sort(key=lambda row: (row[0], row[1]))
    assert len({row[1] for row in episodes}) == len(episodes), 'Duplicate randomized GUID'
    for _, _, ep in episodes:
        channel.append(ep)
    ET.indent(root, space='  ')
    target = out / 'random.xml'
    tmp = target.with_suffix('.tmp')
    ET.ElementTree(root).write(tmp, encoding='utf-8', xml_declaration=True)
    tmp.replace(target)
    print(f'Random: {len(episodes)} playable entries in a stable shuffled order')
    return len(episodes)


def validate_random_feed(out):
    out = pathlib.Path(out)
    path = out / 'random.xml'
    if not path.exists():
        return
    expected = {}
    for year_path in sorted(out.glob('*.xml')):
        if not year_path.stem.isdigit():
            continue
        for episode in ET.parse(year_path).getroot().findall('channel/item'):
            guid, date = shuffled_identity(episode.findtext('guid'))
            expected[guid] = (date, episode)
    entries = ET.parse(path).getroot().findall('channel/item')
    actual = [entry.findtext('guid') for entry in entries]
    assert len(actual) == len(set(actual)) == len(expected) and set(actual) == set(expected), 'Random feed does not match yearly archive'
    keys = []
    for entry in entries:
        guid = entry.findtext('guid')
        date, episode = expected[guid]
        assert entry.find('enclosure').attrib == episode.find('enclosure').attrib
        for tag in ('title', 'link', 'description'):
            assert entry.findtext(tag) == episode.findtext(tag)
        assert email.utils.parsedate_to_datetime(entry.findtext('pubDate')) == date
        keys.append((date, guid))
    assert keys == sorted(keys), 'Unstable random ordering'
    print(f'PASS random.xml: {len(entries)} distinct entries, original titles and audio URLs, stable shuffled dates')
