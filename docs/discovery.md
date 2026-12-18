# Podcast and course discovery

This is the manual verification and submission record for Repeto discovery surfaces.
It does not authorize paid audio generation or publication.

## Homepage locales

- English remains at `/`; localized homepage copies are generated at `/sv/`,
  `/de/`, `/fr/`, `/es/`, and `/ru/`.
- The locale menu is available on desktop and mobile. Course and asset links
  from localized paths resolve back to the same canonical course pages.
- Every homepage locale has its own canonical URL and reciprocal `hreflang`
  links, including `x-default` to the English homepage. The sitemap includes
  each locale.
- Localized title and description copy uses language-learning audio-course and
  podcast terminology where natural. The initial copy still needs independent
  native-speaker review in each language before production publication.

## Repository-owned metadata

- Every course and transcript page has a canonical URL, an `hreflang` declaration,
  and Schema.org JSON-LD matching the visible page content.
- Course pages use `PodcastSeries`; episode and transcript pages use
  `PodcastEpisode`; printable season pages use `CollectionPage`.
- `sitemap.xml` lists the homepage, course pages, episode pages and printable
  season pages. `robots.txt` points crawlers to the sitemap and excludes audio
  files.

Rebuild pages with:

```sh
.venv/bin/python code/podcast.py --root podcast --base-url https://repeto.stream
```

## Directory submission status

| Directory | Status | Verification |
|---|---|---|
| Apple Podcasts | Not submitted | No submission has been made from this repository; verify show and episode eligibility first. |
| Podcast Index | Not submitted | No submission or public submission ID is recorded. |
| Spotify | Independently verified show links | Course pages distinguish show links from matched episode links. |
| YouTube | Independently verified where configured | Links are recorded in course catalogs and rendered as discovery links. |

A directory listing is discovery only. It is not evidence that audio has been
mirrored, promoted, or offloaded by an intervening CDN. Use the production feed,
production enclosure URL, catalog, staging manifest and public listing separately.

Before directory submission, confirm that every episode has a production feed
enclosure and no `pending_audio` flag, and review the feed and representative
staging or production links. Submission of an RSS feed is a separate action from
course or audio publication.

## Search verification

Search Console or equivalent tooling should record:

1. the exact English and localized homepage URLs, sitemap and representative
   course/transcript URLs;
2. sitemap submission and processing status;
3. indexing and rendering results for those exact URLs;
4. canonical and `hreflang` behavior shown by the verification tool; and
5. public-search checks for exact source/target language pairs.

No Search Console property or indexing result is currently recorded by this
repository. Native-language discovery copy must be reviewed by a fluent reviewer
before it is published.
