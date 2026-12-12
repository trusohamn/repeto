---
name: package-podcast
description: Prepare new courses or new episodes in existing shows as draft catalogs and RSS before the approved audio pipeline, or package existing recordings.
---

# Package a Repeto podcast

Work from the repository root. For a new course, prepare the catalog and draft
RSS locally from reviewed transcripts and artwork, before opening a PR. Follow
the [deployment guide](../../../docs/deploy.md) for the draft command and the
approved PR audio workflow. The pipeline creates missing or changed recordings,
fills real audio metadata, stages them for listening, and promotes reviewed
bytes after merge. A draft feed without audio is not publishable.
Never merge a draft course to `main`: keep its PR open while any episode is
pending or lacks verified audio metadata. Merge only after all staging links
have been reviewed and the final feed has a valid production enclosure for
every episode. A request to merge pipeline code does not authorize paid audio
generation; keep unrendered course data out of an infrastructure-only merge.

The commands below describe deliberate packaging of existing local recordings;
do not use them to bypass the approved PR workflow. This skill does not submit
shows to Spotify.

## Prepare a draft course

After reviewing both seasons and selecting the existing course cover:

```sh
.venv/bin/python code/package_draft.py --source pl --target de \
  --course example-course --output-root output/draft-example-course \
  --cover podcast/english-russian/cover.jpeg --install
```

Replace the example direction, slug and cover with the course being built. Do
not copy the example course into `podcast/`. The draft output
contains a reviewable feed and pages. The install step copies the pending
catalog, feed and artwork into `podcast/<course>/` without overwriting existing
files. After verifying a generated fingerprinted cover, remove a redundant
untracked or newly introduced logical cover copy only when it is safe to do
so; preserve pre-existing user artwork. Open a non-draft PR and check its
target report before any explicitly authorized generation.

## Add a pending practice episode to existing shows

For a new shared practice topic, identify the requested existing course
directions and inspect their catalogs and feeds. `package_draft.py --install`
is for a new, entirely pending course: do not use it to replace a show that
already has completed episodes.

1. Review the shared text and titles in all affected languages, then load
   them with `transcription.load_topics` and
   `package_practice.load_topic_titles`. Derive the new topic number from
   its position, check every direction has its translations, and confirm the
   existing practice IDs and ordering remain intact.
2. Append one entry per affected catalog with ID
   `repeto:<course-slug>:topic-NN`, season 1, the topic number as episode,
   bilingual source-first title, publication timestamp, and the localized
   description from `descriptions.practice_description`. Use `se` for
   Swedish in practice text and `sv` in catalog language fields. Mark it
   `pending_audio: true`; omit `file`, `duration_ms`, `bytes` and `sha256`.
   Preserve all existing episode metadata, artwork, and show settings.
3. Generate each draft RSS with `podcast.build_feed(course, base_url,
   draft=True)`. Because the builder fingerprints images, stage copies of
   the catalog and its show and episode artwork in a temporary directory
   named for the course before building; do not mutate existing artwork.
   Compare the resulting feed and catalog with the originals: each should
   have exactly the intended new item, with no pending enclosure or duration,
   and existing entries unchanged. Install only the validated catalog and feed.
4. Run the relevant transcript, target-inference and podcast tests. Push or
   open a PR only when requested, and inspect its audio target report before
   any generation. The pipeline packages completed recordings and updates
   their metadata after explicit `publish-audio` approval. Draft packaging,
   pushing, and opening a PR do not grant that approval or permit merging.

## Learnings

- When a PR's audio is regenerated for a revised transcript, an obsolete
  tracked staging manifest for that same PR can cause Git to report its
  replacement as a rename. Older trusted workflows reject that rename even
  though they allow separate manifest additions and deletions. Before retrying
  such a failure, verify the obsolete manifest's PR and approved revision,
  remove only that superseded manifest from the PR, and obtain explicit
  `publish-audio` approval for the new head. Preserve unrelated manifests.

## Confirm scope for completed local recordings

- Identify source/target languages, render directory, and podcast course slug.
  Example: `se` to `en`, `output/swedish_english_double`,
  `podcast/swedish-english`.
- Preserve the user's commit/push restrictions. Packaging is local by default;
  publishing requires separate authorization.
- Check Git status and preserve user edits, covers, and existing course data.
- Configure the project's Python environment and use `.venv/bin/python`.
- The listener-facing brand is `Repeto.stream` (other apps already use
  "Repeto"): show titles, author, descriptions and the homepage come from
  `descriptions.BRAND`. Never change episode GUIDs, which keep `repeto:`.

## Validate inputs before packaging

Complete the linguistic checks in
[review-language-course](../review-language-course/SKILL.md) before rendering
new or corrected text. Audio decode and RSS checks do not replace that review.

1. Read `code/transcription.py`, `code/podcast.py`, and an existing
   `podcast/*/course.json` for the current schemas and conventions.
2. Load the current transcript with the renderer's `load_topics`. Do not
   hardcode topic or phrase counts.
3. Match exactly one selected render manifest per topic. If there are multiple
   renders, explicitly select a complete version; do not merge them or
   silently overwrite one with another.
4. Require the selected direction and every current phrase ID/text in order.
   For double output require exactly two target playbacks per entry.
5. Decode every referenced MP3 with pydub/FFmpeg. Verify 44100 Hz, duration
   within 1 ms of its manifest, nonempty speech segments, segment bounds, and
   the configured opening/think/repetition pauses. Reject preview-length,
   missing, corrupt, stale, or incomplete topics; report the exact failure.
   For new story renders, check narration provenance (Azure voice, style,
   locale, and SSML) separately from vocabulary practice (`tts_engine`). Preserve the
   exact configured chapter text and use the new render's timing; never reuse
   old Edge chapter timestamps for Azure narration. Prefer renders whose
   manifests record `tts_engine: azure`; Edge audio has no publishing licence.
6. For a new podcast show, require a cover and inspect its actual
   format/dimensions. Spotify artwork should be square JPEG, 1400-3000 pixels
   per side. When adding to an existing show, keep its existing cover and
   owner metadata; do not overwrite or replace them.

## Prepare catalog and audio

Use one directory per course:

```text
podcast/<slug>/
  cover-<hash>.jpeg        # published name; drop a new cover.jpeg to replace it
  course.json
  audio/
    practice/<original-render-filename>.mp3
    stories/<story-id>/<original-render-filename>.mp3
  images/stories/<story-id>/cover-<hash>.jpeg
  feed.xml
  index.html               # generated course page (git-ignored)
  transcripts/             # generated episode pages + printable transcripts (git-ignored)
```

- For vocabulary practice, prefer `code/package_practice.py`; it performs
  these validations, uses `courses/practice/topics.json` for bilingual
  titles, and moves the MP3s.
- Move validated MP3s without transcoding or renaming them, so each exists once.
- Store vocabulary-topic recordings under `audio/practice/`; store story
  chapters under `audio/stories/<story-id>/`. `course.json` episode `file`
  values are paths relative to `audio/`, not necessarily basenames.
- Copy the story cover to `images/stories/<story-id>/cover.jpeg` and set each
  chapter's `image` to that path, relative to the podcast folder. The RSS
  builder emits an episode-level `itunes:image`. Preserve the show cover.
- `code/podcast.py` publishes every cover under a content-fingerprinted name
  (`cover-<sha256[:8]>.jpeg`) and deletes older versions, so apps such as
  Spotify fetch changed artwork. `course.json` keeps the logical `cover.jpeg`
  path; use `find_image` rather than checking for `cover.jpeg` directly.
- Create the catalog using the existing schema. Use the source audience's
  language for the show description; explain pauses, double playback, and
  AI-generated voices accurately. For all supported source languages the copy comes
  from `code/descriptions.py` (audience: beginners of all ages, not only
  children); edit it there and refresh packaged courses with
  `.venv/bin/python code/descriptions.py podcast/<course>`. Polish practice
  packaging uses `--source pl`, and story packaging uses `--source-language pl`;
  catalogs use `pl` for language and source_language. Add a target
  language to its `LANGUAGES` map before packaging a new Swedish-source course.
  Swedish answers use `--target se` in practice but `--target sv` in stories;
  the catalog consistently stores target `sv`. Spain Spanish uses `es` in
  both renderers and the catalog. Keep Polish genitive and adverb names in
  `descriptions.py` in sync when adding a target for Polish listeners.
- English-source courses use practice `--source en` and story
  `--source-language en`, with English descriptions, `summary.en` story teasers
  and page labels. English-to-Swedish uses practice target `se`, story/catalog
  target `sv`, and show title `Repeto.stream – I learn Swedish`.
- Russian-source courses use `--source ru` and `--source-language ru`,
  Russian descriptions, `summary.ru` teasers and page labels. Russian-to-Spanish
  uses `es` in both renderers, Spain Spanish voices, and title
  `Repeto.stream – Я учу испанский`. Check Russian count forms, including
  `21 фраза`, `22 фразы`, `25 фраз` and `11 фраз`; Polish count rules
  differ for numbers ending in one.
- Spanish-source courses use `--source es` and `--source-language es`,
  Spanish descriptions, `summary.es` teasers, page labels and season names
  `Práctica` / `La radio mágica`; English-target title `Repeto.stream – Aprendo inglés`.
- German (`de`, `de-DE-KatjaNeural`) and French (`fr`, `fr-FR-DeniseNeural`)
  work as sources and targets. Use `summary.de` or `summary.fr` for source
  teasers, and validate both sides' practice and story translations before
  packaging. Narration remains in the target language.
- Use bilingual episode titles, source first, without a numeric prefix:
  `Hälsningar — Greetings`. `code/podcast.py` adds the number.
- Use season 1 and episodes 1 through the current topic count for a new course.
- Assign stable GUIDs such as `repeto:swedish-english:topic-01`.
  Never replace existing episode IDs, publication dates, or season/episode
  identities on reruns, even when titles or recordings change.
- Read filenames and `duration_ms` from selected manifests, not guesses.
- For a new course, reuse the existing author/public owner email only if they
  still apply. The email is publicly exposed in RSS; obtain permission for
  any new address.
- Stage a complete course in a temporary directory, including a copy of the
  cover, catalog, and audio. Call `build_feed` on a staged directory whose
  basename equals the intended slug; validate it before installing files.
- Refuse conflicting existing destination MP3s unless replacement is
  authorized. Identical copies are safe to reuse. Never remove unrelated files.
  File replacements are not an atomic multi-file transaction.

## Generate and verify

Run from the repository root:

```sh
.venv/bin/python -m unittest discover -s tests -p test_podcast.py -v
.venv/bin/python code/podcast.py
```

The generator rebuilds all course feeds and the root course listing. Inspect
the diff to ensure existing courses have no unintended changes.

Parse the new RSS and verify:

- Exactly one item per expected topic, unique GUIDs and season/episode pairs.
- Correct bilingual numbered titles, source language, owner, and cover URL.
- Every story chapter has its story-specific `itunes:image`, and the URL maps
  to the copied artwork. The channel-level image must remain the show cover.
- Every enclosure maps to its packaged MP3, with actual byte length and
  `audio/mpeg` type; confirm copied bytes match the validated render.
- Duration and publication metadata match the catalog.
- All URLs use the correct HTTPS base URL and course slug.
- The root podcast index has a card linking to the new course page
  (`<slug>/index.html`). Pages never link to `feed.xml` or embed raw MP3s;
  add `links.Spotify` / `links.YouTube` to show listen buttons, otherwise the
  page says Spotify is coming soon. Once Spotify lists the episodes, follow
  [sync-spotify-episodes](../sync-spotify-episodes/SKILL.md) to add the
  per-episode players.
- Every episode has a page `<slug>/transcripts/season-S-episode-NN.html`
  (length, listen buttons and its transcript when available), and
  `sitemap.xml` lists the course and transcripts.
- Each feed item has `<link>` to its episode page, and its description and
  `content:encoded` end with a localized "Transcript: <url>" line; the
  channel description ends with "All episodes and transcripts: <course url>".
  These are added by `build_feed` only — never write them into `course.json`
  descriptions, or the website will show links to itself.
- Site markup is in `code/templates/` (Jinja2) and styles/script in
  `code/site/`; edit those, not the generated HTML. Generated pages, `assets/`,
  `sitemap.xml` and `robots.txt` are git-ignored and rebuilt by the workflow.

Update the README feed list and report the local package path, topic/entry
counts, total duration, and expected feed URL. Do not call an unpublished URL
live or Spotify-ready online.

For a story that belongs in an existing language-direction show, use
`code/story_course.py --package-podcast --podcast-course <slug>`. This
appends its chapters as a new season, preserves the existing show metadata,
episode GUIDs, and publication dates, and stores the MP3s under
`audio/stories/<story-id>/`. Packaging moves each rendered MP3 there rather
than copying it, so only one copy exists; the timing JSON stays in the story's
`generated/audio/` folder and the build manifest records `packaged_audio`.
Reruns accept already-moved audio and refuse to overwrite different audio.
By default, local packaging removes an unreferenced superseded local MP3;
`--retain-superseded-audio` keeps it. The PR workflow uses that option while
staging and does not delete old production objects.
Use a separate feed only when explicitly requested.

## Publish only when authorized

Follow `AGENT.md` for branch and PR handling. Review the staging links before
any authorized course merge; the Pages workflow promotes verified audio before
deployment. Feed enclosures point to production URLs, while listening links
point to staging; production objects may not exist before promotion.
A push to `main` triggers deployment only for configured paths.
After deployment succeeds, fetch the public RSS, cover, and audio and check
enclosure byte lengths and HTTP availability before reporting it live. A
separate course feed is added as a separate externally hosted show in Spotify
for Creators; do not create or delete shows without authorization.
