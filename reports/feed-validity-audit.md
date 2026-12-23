# Feed Validity Audit — feed_atom_example.xml

Feed validity audit — schema `l3-portfolio/feed-validity-audit/v1`, tool `tools/check_feed_validity.py`. No clock: identical input bytes produce identical output.

## Counts

| files | entries | findings | advisories |
|---|---|---|---|
| 2 | 20 | 13 | 2 |

## Entries

| file | # | label | dates | enclosures |
|---|---|---|---|---|
| `feed_atom_example.xml` | 1 | urn:uuid:atom-good | 2/2 ok | 1 https |
| `feed_atom_example.xml` | 2 | No identifier | 1/1 ok | — |
| `feed_atom_example.xml` | 3 | Blank identifier | — | — |
| `feed_atom_example.xml` | 4 | urn:uuid:DUP-1 | — | — |
| `feed_atom_example.xml` | 5 | urn:uuid:DUP-1 | — | — |
| `feed_atom_example.xml` | 6 | urn:uuid:atom-baddate | 0/1 ok | — |
| `feed_atom_example.xml` | 7 | urn:uuid:atom-wrongfmt | 0/1 ok | — |
| `feed_atom_example.xml` | 8 | urn:uuid:atom-naive | 0/1 ok | — |
| `feed_atom_example.xml` | 9 | urn:uuid:atom-http-enc | — | 0 https |
| `feed_atom_example.xml` | 10 | urn:uuid:atom-incomplete-enc | — | 1 https |
| `feed_atom_example.xml` | 11 | entry[11] | 1/1 ok | — |
| `feed_rss_example.xml` | 1 | urn:uuid:rss-ok | 1/1 ok | 1 https |
| `feed_rss_example.xml` | 2 | urn:uuid:RSS-DUP | 1/1 ok | — |
| `feed_rss_example.xml` | 3 | urn:uuid:RSS-DUP | 1/1 ok | — |
| `feed_rss_example.xml` | 4 | urn:uuid:rss-isodate | 0/1 ok | — |
| `feed_rss_example.xml` | 5 | urn:uuid:rss-garbage | 0/1 ok | — |
| `feed_rss_example.xml` | 6 | Guidless item | 1/1 ok | — |
| `feed_rss_example.xml` | 7 | urn:uuid:rss-http-enc | 1/1 ok | 0 https |
| `feed_rss_example.xml` | 8 | urn:uuid:rss-incomplete-enc | 1/1 ok | 1 https |
| `feed_rss_example.xml` | 9 | urn:uuid:DUP-1 | 1/1 ok | — |

## Findings (13)

| law | file | entry | detail |
|---|---|---|---|
| F1_entry_without_identifier | `feed_atom_example.xml` | No identifier | entry without id at feed_atom_example.xml:2 |
| F1_entry_without_identifier | `feed_atom_example.xml` | Blank identifier | entry without id at feed_atom_example.xml:3 |
| F3_bad_date | `feed_atom_example.xml` | urn:uuid:atom-baddate | published '2026-13-45T99:00:00Z' at feed_atom_example.xml:6 (not ISO8601) |
| F3_bad_date | `feed_atom_example.xml` | urn:uuid:atom-wrongfmt | published 'Wed, 02 Oct 2026 12:00:00 +0000' at feed_atom_example.xml:7 (not ISO8601) |
| F3_bad_date | `feed_atom_example.xml` | urn:uuid:atom-naive | updated '2026-10-05T12:00:00' at feed_atom_example.xml:8 (naive date-time (no UTC offset)) |
| F4_non_https_enclosure | `feed_atom_example.xml` | urn:uuid:atom-http-enc | enclosure url 'http://example.com/b.mp3' is not https at feed_atom_example.xml:9 |
| F1_entry_without_identifier | `feed_atom_example.xml` | entry[11] | entry without id at feed_atom_example.xml:11 |
| F2_duplicate_identifier | `feed_atom_example.xml` | urn:uuid:DUP-1 | identifier 'urn:uuid:DUP-1' repeated in 2 entries: urn:uuid:DUP-1 (entry[4]), urn:uuid:DUP-1 (entry[5]) |
| F3_bad_date | `feed_rss_example.xml` | urn:uuid:rss-isodate | pubDate '2026-11-05T08:30:00Z' at feed_rss_example.xml:4 (not RFC822) |
| F3_bad_date | `feed_rss_example.xml` | urn:uuid:rss-garbage | pubDate 'sometime next tuesday' at feed_rss_example.xml:5 (not RFC822) |
| F1_entry_without_identifier | `feed_rss_example.xml` | Guidless item | item without guid at feed_rss_example.xml:6 |
| F4_non_https_enclosure | `feed_rss_example.xml` | urn:uuid:rss-http-enc | enclosure url 'http://example.com/y.mp3' is not https at feed_rss_example.xml:7 |
| F2_duplicate_identifier | `feed_rss_example.xml` | urn:uuid:RSS-DUP | identifier 'urn:uuid:RSS-DUP' repeated in 2 entries: urn:uuid:RSS-DUP (item[2]), urn:uuid:RSS-DUP (item[3]) |

## Advisories (2)

| law | file | entry | detail |
|---|---|---|---|
| A1_enclosure_incomplete | `feed_atom_example.xml` | urn:uuid:atom-incomplete-enc | enclosure 'https://example.com/c.mp3' missing type and length at feed_atom_example.xml:10 |
| A1_enclosure_incomplete | `feed_rss_example.xml` | urn:uuid:rss-incomplete-enc | enclosure 'https://example.com/z.mp3' missing length at feed_rss_example.xml:8 |
