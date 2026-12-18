# Repeto.stream – listen-and-speak language courses

This repository contains the software and official material behind Repeto.
The software is MIT-licensed, while Repeto's course text, artwork, recordings,
website copy, and branding have separate, reserved rights. See
[content and branding terms](CONTENT-LICENSE.md) and [LICENSE](LICENSE).
To make your own course, use material and artwork you have permission to use;
the official Repeto material is not offered for adaptation or republication
under the MIT license.

The scripts turn multilingual phrases and stories into MP3s with timestamp
JSON files, and can package them as podcast feeds. Practice follows
**prompt → thinking pause → answer → repetition**. Story episodes play a
complete chapter, practise its vocabulary, then play the same chapter again.

Just want to listen? Visit [Repeto.stream](https://repeto.stream/).

## 1. Set up

Requires **Python 3.10+**, **FFmpeg**, and an Azure Speech resource.
Run commands from the cloned repository's root.

```sh
# macOS; on other systems, install FFmpeg with your package manager
brew install ffmpeg
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
cp .env.example .env
```

Enter `AZURE_SPEECH_KEY` and `AZURE_SPEECH_REGION` in your local `.env`.
Never commit or share credentials. Uncached synthesis sends course text to
Azure and may incur charges; completed speech clips are cached for reuse.
Azure is the default engine for publishable audio. The optional unofficial
Edge endpoint is not a substitute for licensed publishing.

The commands below use macOS/Linux paths. On Windows, use
`.venv\Scripts\python.exe` instead of `.venv/bin/python`.

## 2. Choose the material

The repository includes official Repeto material for its own courses:

- [Practice transcript](courses/practice/transcript.json): words and phrases.
- [Topic titles](courses/practice/topics.json): localized practice headings.
- [Stories](courses/stories/): chapter texts, vocabulary, and narration settings.

These files are reserved content, not MIT-licensed examples for reuse. Supply
your own appropriately licensed material for a separate course. The commands
below show the existing Repeto workflow and may require adaptation for a
different dataset.

Supported language codes are `en`, `pl`, `ru`, `es` (Spain Spanish),
`de` (Germany German), `fr` (France French), and
Swedish: **`se` for practice, `sv` for stories and podcast catalogs**.
All seven languages can be used as prompts (source) or answers (target), subject
to complete translations being available for the selected direction.
Source means the listener's prompt language; target means the language learned.
Always select the target explicitly, especially Spanish.

Keep existing entry IDs unchanged; assign unused IDs to new entries.
Review translations for natural wording, matching meaning, and clean spoken
text before spending money on synthesis. Adding a language flag does not
create missing translations or voice support.

## 3. Generate practice audio

Start with a short English → Polish preview:

```sh
.venv/bin/python code/transcription.py --list-topics
.venv/bin/python code/transcription.py --source en --target pl --topic "Greetings" --max-duration 300 --double-output --output output/preview
```

Listen to the result before rendering all topics. For a full Polish → English course:

```sh
.venv/bin/python code/transcription.py --source pl --target en --double-output --output output/my-course
```

MP3s and matching timing JSON files go to the output folder.
`--double-output` repeats each target answer twice; omit it for one answer.
Use `--transcript PATH` for a different practice dataset.
Do not render simultaneously into the same output folder. If synthesis fails,
rerun the command: successful speech clips remain cached.

## 4. Add a story (optional)

```sh
.venv/bin/python code/story_course.py --source-language pl --target en
```

This uses the existing translated story and configured Azure narration voices.
Generated audio and timing files live under the story's `generated/audio/`
directory by default. Use `--help` to choose a transcript, output directory,
voice, rate, or pauses. Listen to a chapter before rendering or publishing
the whole story.

See the [story requirements](courses/REQUIREMENTS.md) and
[create-story-course skill](.github/skills/create-story-course/SKILL.md)
for custom stories and narration.

## 5. Package and publish (optional)

Create `podcast/my-course/` and put your artwork there as `cover.jpeg`.
Replace the example URL, author, and email below with your own.
The feed owner's email is public.

```sh
.venv/bin/python code/package_practice.py --source pl --target en --course my-course --renders output/my-course --podcast-base-url https://YOUR-USER.github.io/YOUR-REPO --author "Your name" --email you@example.com
```

The packager validates renders, moves MP3s into the podcast directory, and
creates the catalog, RSS, and web pages. Timing JSON stays in the render folder.
To add the story as season 2:

```sh
.venv/bin/python code/story_course.py --source-language pl --target en --package-podcast --podcast-course my-course
.venv/bin/python code/podcast.py --base-url https://YOUR-USER.github.io/YOUR-REPO
```

Rebuild with your own base URL before publishing; the scripts' default URL is
Repeto's. Check `course.json` for your title, descriptions, contact details,
and optional `links.Spotify` / `links.YouTube`. Keep episode IDs and publication
dates stable when updating audio. Cover filenames are fingerprinted automatically.

`code/podcast.py` writes each `feed.xml`; `code/website.py` builds the site:
the English homepage at `/` and localized homepage copies at `/sv/`,
`/de/`, `/fr/`, `/es/` and `/ru/`, each with canonical and reciprocal
`hreflang` metadata; a course picker; a localized page per course (Spotify/YouTube
links and a Spotify player beside the episode list when episode mappings are
available), an episode page with a printable
transcript for every episode under `<slug>/transcripts/` from `courses/practice/transcript.json`
and each story's `generated/transcript.json`, plus `sitemap.xml` and
`robots.txt` (which keeps crawlers out of `/*/audio/`). Feed items link to
their episode page and the show description links to the course page. `podcast/social.jpeg`
is the share image. Page markup lives in Jinja2 templates under
`code/templates/`; shared styles and scripts are `code/site/site.css`,
`code/site/site.js` and `code/site/course-player.js`, copied to `podcast/assets/`
with a content hash. The course player advances through mapped episodes in
playlist order and stops after the final episode. Automatic playback remains
subject to the browser's and Spotify's playback restrictions.
Run its interaction tests with `node --test tests/test_course_player.js` (Node.js
22 or later) and rendering tests with
`.venv/bin/python -m unittest discover -s tests -p test_website_player.py`.
The generated HTML, assets, sitemap and robots file are git-ignored; the Pages
workflow rebuilds them on deploy.

Packaging does **not** commit, push, or publish. To use GitHub Pages, configure
**Settings → Pages → Source: GitHub Actions**, then review the deployment
workflow before pushing. Submit your published RSS URL to podcast platforms.
See the [packaging skill](.github/skills/package-podcast/SKILL.md) and
[discovery guide](docs/discovery.md) for metadata, directory submission,
homepage locale review and search verification. New localized homepage copy
must receive native-speaker review before it is published.
For existing Repeto courses, approved PRs generate audio into public staging
for listening; after review and merge, the workflow promotes those exact bytes
to Cloudflare R2 before deploying feeds. Story changes render affected chapters;
practice changes currently render affected directions. New course directions
need separate initial packaging. See [docs/deploy.md](docs/deploy.md).

### Optional Spotify episode players

Extract episode links locally on demand from public Spotify show pages, including
**Load more episodes**, without a Developer app, Premium, login, or API secrets:

```sh
.venv/bin/python -m pip install -r requirements-spotify.txt
.venv/bin/python -m playwright install chromium
.venv/bin/python code/spotify_extract.py
```

By default this only writes an ignored JSON report. Use `--course english-french`
to select a show, and `--apply` to update catalogs after complete exact matching.
See the [local Spotify extraction guide](docs/spotify-extraction.md) for setup,
outputs, safety checks, tests, and troubleshooting. There is no scheduled API
sync; extraction never generates audio or publishes anything.

## Checks and further reference

Work is tracked in GitHub Issues; see the [task tracking guide](docs/task-tracking.md).

```sh
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m unittest discover -s tests -q
.venv/bin/python -m pyright
```

Use each script's `--help` for advanced options.
[REQUIREMENTS.md](REQUIREMENTS.md) documents audio limits and timestamp schemas.
When changing shared text, regenerate all affected recordings and timing files
together—editing labels alone does not change the spoken audio.
