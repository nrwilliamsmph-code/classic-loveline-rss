# Classic Loveline chronological RSS index

An unofficial listener tool for G.I.O. Get It On. It is not Giovanni's podcast, does not store audio, and does not fetch MP3s. Visit https://superfangiovanni.com for the original source, full show notes and support.

## Mac test
Requires Python 3.9+ (no third-party dependencies). In Terminal from this folder:
```sh
python3 generate.py --year 1996
```
This writes `feeds/1996.xml`, a tiny index page, and `feeds-audit.csv`. For all available years run `python3 generate.py` (without the year option). The audit lists the entire source. It is not part of the public Pages upload.

Optional verification (fetches the source again, so results can differ if it changed):
```sh
python3 check.py
```

## What the generator does
- Recognizes GLL, dated LoveLine and LLBC episode listings; ignores unrelated podcast episodes.
- Reads the broadcast date in the description header (not unrelated dates later in the notes), then falls back to the title date.
- Keeps the original recording date for explicitly dated replays if the description identifies a different date; flags differences, multiple dates and weekday/date conflicts in the audit for review.
- Preserves exact audio enclosure attributes and source GUIDs, retaining separate recordings and director's cuts even if they share a date. No audio is downloaded.
- Provides lightweight show notes linking back to the original page instead of copying full descriptions.
- Writes dates at noon UTC. Sort each feed oldest-first in the player; entries sharing a date may appear in either order.
- Does not infer missing episodes or make incomplete audio complete.

On 2026-12-18 the source had 2,235 items: 2,227 dated playable *entries* (audio enclosure present, not a playback guarantee), six unrelated items and two 1996 entries missing enclosures. 1996 had 89 playable entries, spanning Feb 8 to Dec 22. The source has 21 weekday/date discrepancies across all years; the written dates are retained. The script cannot know the correct date independently. Source availability can change.

## GitHub Pages (after local test)
Free GitHub Pages generally requires a **public** repository; the website and feed are publicly accessible, not private. Obtain any needed permission from Giovanni before republishing an index, and do not submit it to a podcast directory. If you need a private feed, choose a different hosting arrangement. The repository includes no audio, full show descriptions, credentials or source XML. The test feed and audit on your Mac need not be uploaded.

1. Create a public repository named `classic-loveline-rss` on GitHub with a default branch called `main`.
2. Under Settings > Pages, choose **GitHub Actions** as the source.
3. Commit `generate.py`, `check.py`, `publish-years.txt`, `.gitignore`, `README.md` and `.github/workflows/publish.yml` (including the hidden folder) to the repository. Do not commit the test snapshot or the generated feeds/audit. The workflow triggers on relevant pushes or can be run from Actions > Refresh and publish chronological feeds > Run workflow.
4. Confirm that the action succeeds. The URL will look like `https://YOUR-USERNAME.github.io/classic-loveline-rss/1996.xml`. Open it and verify it returns RSS.
5. In Overcast, go to Add Podcast > Add URL; enter the published 1996 RSS URL. Select oldest-first sorting and check the episode count and playback.
6. If the test succeeds, change `publish-years.txt` from `1996` to `all` and commit. The workflow creates one feed per year. The index at the Pages root links them.
7. The workflow runs daily at 14:23 UTC, or manually. GitHub scheduled jobs can be delayed or disabled after inactivity, so occasionally check Actions and re-enable if needed.

No API key, OAuth, GitHub token, paid hosting or permanently running Mac is required by this workflow. Pages and Overcast delivery have not been exercised from your account. The XML is generated afresh from the current feed; a listing removed by the upstream source will disappear on refresh. Original audio links can fail. Files are not a permanent archive of audio.
