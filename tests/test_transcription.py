import asyncio
import importlib.util
import json
import math
import shutil
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import AsyncMock, patch

from pydub import AudioSegment
from pydub.generators import Sine
from pydub.utils import mediainfo_json

SCRIPT = Path(__file__).resolve().parents[1] / "code" / "transcription.py"
sys.path.insert(0, str(SCRIPT.parent))
SPEC = importlib.util.spec_from_file_location("transcription", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
renderer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(renderer)


def tone(duration=200):
    return Sine(440, sample_rate=24000).to_audio_segment(
        duration=duration
    ).apply_gain(-10)


def entry(topic="Greetings", identifier="phrase_000001"):
    return {
        "id": identifier, "topic": topic, "se": "Hej!", "en": "Hi!", "pl": "Cześć!",
        "ru": "Привет!", "es": "¡Hola!", "de": "Hallo!", "fr": "Salut !",
    }


class RendererTests(unittest.TestCase):
    def test_spanish_translation_is_retained_and_required_when_selected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "transcript.json"
            path.write_text(json.dumps([entry()]), encoding="utf-8")
            topics = renderer.load_topics(path)
            self.assertEqual(topics["Greetings"][0]["es"], "¡Hola!")
            without_spanish = {key: value for key, value in entry().items() if key != "es"}
            path.write_text(json.dumps([without_spanish]), encoding="utf-8")
            self.assertNotIn("es", renderer.load_topics(path)["Greetings"][0])
            with self.assertRaisesRegex(ValueError, "phrase_000001: missing es translation"):
                asyncio.run(renderer.build_audio_tracks(
                    transcript=path, output=Path(directory) / "audio",
                    source="pl", targets=("es",),
                ))
            for value in ("", " Hola", "niño/niña"):
                path.write_text(json.dumps([dict(entry(), es=value)]), encoding="utf-8")
                with self.assertRaises(ValueError):
                    renderer.load_topics(path)

    def test_german_and_french_are_optional_validated_and_configured(self):
        def without(*languages):
            return {key: value for key, value in entry().items() if key not in languages}

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "transcript.json"
            path.write_text(json.dumps([entry()]), encoding="utf-8")
            item = renderer.load_topics(path)["Greetings"][0]
            self.assertEqual((item["de"], item["fr"]), ("Hallo!", "Salut !"))
            path.write_text(json.dumps([without("de", "fr")]), encoding="utf-8")
            item = renderer.load_topics(path)["Greetings"][0]
            for language in ("de", "fr"):
                self.assertNotIn(language, item)
                with self.assertRaisesRegex(ValueError, f"missing {language} translation"):
                    renderer.entry_text(item, language)
                path.write_text(json.dumps([dict(entry(), **{language: " x"})]), encoding="utf-8")
                with self.assertRaises(ValueError):
                    renderer.load_topics(path)
        self.assertEqual(renderer.VOICES["de"], "de-DE-KatjaNeural")
        self.assertEqual(renderer.VOICES["fr"], "fr-FR-DeniseNeural")

    def test_real_transcript(self):
        topics = renderer.load_topics(
            renderer.ROOT / "courses" / "practice" / "transcript.json"
        )
        entries = {item["id"]: item for items in topics.values() for item in items}
        self.assertEqual(entries["phrase_000123"]["de"], "Oma väterlicherseits")
        self.assertEqual(entries["phrase_000123"]["fr"], "Grand-mère paternelle")
        self.assertEqual(entries["phrase_000125"]["de"], "Tante mütterlicherseits")
        self.assertEqual(entries["phrase_000126"]["fr"], "Oncle paternel")
        self.assertEqual(entries["phrase_000313"]["fr"], "Il fait chaud.")
        self.assertEqual(entries["phrase_000324"]["fr"], "En été, il fait chaud.")
        self.assertEqual(entries["phrase_000565"]["fr"], "Chaud")
        self.assertEqual(len(topics), 33)
        self.assertGreater(sum(map(len, topics.values())), 0)
        self.assertTrue(all(
            item.get("es") for items in topics.values() for item in items
        ))
        winter = topics["Winter Is Here!"]
        self.assertEqual(len(winter), 24)
        self.assertTrue(all(
            item.get(language)
            for item in winter
            for language in ("es", "de", "fr")
        ))
        winter_entries = {item["id"]: item for item in winter}
        self.assertEqual(winter_entries["phrase_000886"]["en"], "Christmas tree")
        self.assertEqual(winter_entries["phrase_000887"]["fr"], "Un lutin")
        self.assertEqual(
            winter_entries["phrase_000891"]["pl"], "Pod choinką leżą prezenty."
        )
        self.assertEqual(
            winter_entries["phrase_000893"]["en"], "Do you want to go sledging?"
        )
        self.assertEqual(
            winter_entries["phrase_000894"]["se"], "Ska vi åka skridskor?"
        )
        self.assertEqual(winter_entries["phrase_000895"]["pl"], "Lubię jeździć na nartach.")
        self.assertEqual(
            winter_entries["phrase_000896"]["fr"], "Nous faisons un bonhomme de neige."
        )
        topic_titles = json.loads(
            (renderer.ROOT / "courses" / "practice" / "topics.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(
            set(topic_titles["Winter Is Here!"]), set(renderer.LANGUAGES)
        )
        market = topics["At the Christmas Market"]
        self.assertEqual(len(market), 23)
        self.assertTrue(all(
            item.get(language) for item in market for language in renderer.LANGUAGES
        ))
        self.assertEqual(
            set(topic_titles["At the Christmas Market"]), set(renderer.LANGUAGES)
        )
        self.assertEqual(market[0]["pl"], "Jarmark bożonarodzeniowy")
        market_entries = {item["id"]: item for item in market}
        self.assertEqual(
            market_entries["phrase_000927"]["pl"], "Posłuchaj, ktoś śpiewa kolędy."
        )
        self.assertEqual(
            market_entries["phrase_000928"]["pl"], "Czy można to zapakować na prezent?"
        )
        self.assertNotIn("phrase_000925", market_entries)
        self.assertNotIn("phrase_000926", market_entries)
        self.assertNotIn("phrase_000913", market_entries)
        self.assertNotIn("phrase_000914", market_entries)
        self.assertNotIn("phrase_000919", market_entries)
        self.assertEqual(
            market_entries["phrase_000923"]["en"], "It smells of roasted chestnuts here."
        )
        self.assertEqual(
            market_entries["phrase_000916"]["en"], "I'd like a hot chocolate, please."
        )
        slopes = topics["On the Slopes"]
        self.assertEqual(len(slopes), 35)
        self.assertEqual(set(topic_titles["On the Slopes"]), set(renderer.LANGUAGES))
        self.assertTrue(all(
            item.get(language) for item in slopes for language in renderer.LANGUAGES
        ))
        self.assertEqual(slopes[0]["id"], "phrase_000978")
        for language in renderer.LANGUAGES:
            self.assertEqual(slopes[0][language], topic_titles["On the Slopes"][language])
        slopes_entries = {item["id"]: item for item in slopes}
        self.assertEqual(slopes_entries["phrase_000977"]["en"], "Do I need ski poles?")
        self.assertEqual(
            slopes_entries["phrase_000977"]["pl"], "Czy potrzebuję kijków narciarskich?"
        )
        self.assertEqual(slopes_entries["phrase_000929"]["en"], "My skis need waxing.")
        self.assertEqual(slopes_entries["phrase_000930"]["pl"], "Czy można też naostrzyć krawędzie?")
        self.assertEqual(
            slopes_entries["phrase_000942"]["en"], "Ski edges help you turn and stop."
        )
        self.assertEqual(
            slopes_entries["phrase_000942"]["pl"],
            "Krawędzie nart pomagają skręcać i się zatrzymywać.",
        )
        self.assertEqual(
            slopes_entries["phrase_000946"]["en"], "Make a snowplough to slow down."
        )
        self.assertEqual(
            slopes_entries["phrase_000946"]["pl"], "Zrób pług, żeby zwolnić."
        )
        self.assertEqual(slopes_entries["phrase_000957"]["pl"], "Czy mogę wypożyczyć deskę snowboardową?")
        self.assertEqual(
            slopes_entries["phrase_000961"]["en"],
            "I want to learn to ski with my skis parallel.",
        )
        self.assertEqual(slopes_entries["phrase_000964"]["se"], "Var är bygelliften?")
        self.assertEqual(slopes_entries["phrase_000965"]["en"], "Plant your pole in the snow.")
        self.assertEqual(slopes_entries["phrase_000965"]["pl"], "Wbij kijek w śnieg.")
        self.assertEqual(
            slopes_entries["phrase_000966"]["pl"],
            "Na płaskim mogę poruszać się krokiem łyżwowym!",
        )
        self.assertEqual(
            slopes_entries["phrase_000967"]["en"],
            "And with my snowboard, I get to practise walking!",
        )
        self.assertEqual(
            slopes_entries["phrase_000933"]["es"],
            "Estas botas me quedan demasiado ajustadas.",
        )
        self.assertEqual(
            slopes_entries["phrase_000972"]["en"],
            "My ski came off.",
        )
        self.assertEqual(
            slopes_entries["phrase_000975"]["en"], "Can I try a larger pair of ski boots?"
        )
        self.assertEqual(
            slopes_entries["phrase_000976"]["pl"], "Pomożesz mi z powrotem założyć nartę?"
        )
        self.assertEqual(slopes_entries["phrase_000964"]["en"], "Where is the T-bar lift?")
        self.assertEqual(
            slopes_entries["phrase_000968"]["en"], "Wearing a helmet is required here."
        )
        self.assertEqual(
            slopes_entries["phrase_000968"]["pl"], "Tutaj noszenie kasku jest obowiązkowe."
        )
        self.assertEqual(
            slopes_entries["phrase_000969"]["en"],
            "This slope is easy, but it can get icy towards the end of the day.",
        )
        self.assertEqual(
            slopes_entries["phrase_000970"]["pl"],
            "Czasami na trasie tworzą się muldy.",
        )
        self.assertEqual(
            slopes_entries["phrase_000971"]["en"],
            "There's fresh snow on the slope today.",
        )
        self.assertEqual(
            slopes_entries["phrase_000973"]["en"], "Skiing off-piste can be dangerous."
        )
        self.assertEqual(slopes_entries["phrase_000974"]["pl"], "Ratrak przygotowuje trasę.")
        recap = next(
            item for item in topics["Review and Recap"] if item["id"] == "phrase_000681"
        )
        self.assertEqual(recap["pl"], "Uczysz się nowego języka!")
        self.assertEqual(recap["en"], "You are learning a new language!")
        self.assertEqual(recap["se"], "Du lär dig ett nytt språk!")
        self.assertEqual(recap["ru"], "Ты учишь новый язык!")
        entries = {item["id"]: item for items in topics.values() for item in items}
        self.assertEqual(entries["phrase_000687"]["en"], "Learning languages is fun!")
        self.assertEqual(entries["phrase_000687"]["pl"], "Nauka języków jest fajna!")
        self.assertEqual(entries["phrase_000687"]["se"], "Det är roligt att lära sig språk!")
        self.assertEqual(entries["phrase_000687"]["ru"], "Учить языки весело!")
        self.assertEqual(entries["phrase_000503"]["pl"], "Wesołych Świąt!")
        for language in renderer.LANGUAGES:
            self.assertEqual(
                entries["phrase_000883"][language], entries["phrase_000503"][language]
            )
            self.assertEqual(
                entries["phrase_000884"][language], entries["phrase_000505"][language]
            )
        self.assertEqual(
            entries["phrase_000881"]["en"], "Not everyone celebrates the same holidays."
        )
        self.assertEqual(entries["phrase_000870"]["se"], "Hon målar med pensel.")
        self.assertEqual(entries["phrase_000192"]["ru"], "Рука")
        self.assertEqual(entries["phrase_000752"]["pl"], "On zapomniał pracy domowej.")
        self.assertEqual(entries["phrase_000029"]["es"], "¡Encantado de conocerte!")
        self.assertEqual(entries["phrase_000291"]["se"], "Res dig!")
        self.assertEqual(
            entries["phrase_000780"]["se"], "De delar med sig av leksakerna."
        )
        self.assertEqual(entries["phrase_000684"]["en"], "Say it again.")
        self.assertEqual(entries["phrase_000685"]["pl"], "Jak to się mówi?")
        self.assertEqual(
            entries["phrase_000686"]["es"], "¡Ya sé decir algunas cosas!"
        )
        for item in topics["Review and Recap"]:
            for language, language_name in (
                ("se", "polsk"), ("pl", "polsk"), ("en", "polish"),
                ("ru", "польск"), ("es", "polac"),
            ):
                with self.subTest(id=item["id"], language=language):
                    self.assertNotIn(language_name, item[language].lower())
        self.assertEqual(
            entries["phrase_000841"]["en"],
            "He runs fast while she runs slowly.",
        )

    def test_safe_numbered_filenames(self):
        self.assertEqual(
            renderer.topic_filename(
                "Greetings", 1, "pl", "en", datetime(2026, 10, 27, 11, 18, 30),
                double_output=True,
            ),
            "01_greetings_en_pl_double_2026-10-27_11-18-30.mp3",
        )
        self.assertEqual(
            renderer.topic_filename(
                "Greetings", 1, "pl", recorded_at=datetime(2026, 10, 27, 11, 18, 30)
            ),
            "01_greetings_se_pl_2026-10-27_11-18-30.mp3",
        )
        titles = ["I want / I need", "../Greetings?", "A/B", "A B", "???"]
        names = [
            renderer.topic_filename(title, index, "pl")
            for index, title in enumerate(titles, start=1)
        ]
        self.assertEqual(len(set(names)), len(names))
        for name in names:
            self.assertRegex(name, r"^[a-z0-9_-]+\.mp3$")

    def test_validation(self):
        invalid = [
            [], {}, [None], [{"topic": "Test"}], [dict(entry(), se="")],
            [dict(entry(), se=" Hej!")], [dict(entry(), se=42)],
            [dict(entry(), se="Hej / hej")], [dict(entry(), en="Hello...")],
            [dict(entry(), pl="Cześć (hej)")],
            [dict(entry(), id="")], [dict(entry(), id=None)],
            [entry(), entry("Numbers")],
            [{key: value for key, value in entry().items() if key != "id"}],
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "transcript.json"
            for value in invalid:
                with self.subTest(value=value):
                    path.write_text(json.dumps(value), encoding="utf-8")
                    with self.assertRaises(ValueError):
                        renderer.load_topics(path)

    def test_grouping_preserves_entry_order(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "transcript.json"
            path.write_text(json.dumps([
                entry("Greetings"), entry("Numbers", "phrase_000002"),
                dict(entry(identifier="phrase_000003"), se="Hejdå!")
            ]), encoding="utf-8")
            topics = renderer.load_topics(path)
            self.assertEqual(list(topics), ["Greetings", "Numbers"])
            self.assertEqual([x["se"] for x in topics["Greetings"]], ["Hej!", "Hejdå!"])
            self.assertEqual(
                [x["id"] for x in topics["Greetings"]],
                ["phrase_000001", "phrase_000003"],
            )

    def test_cache_settings(self):
        original = renderer.clip_path("Hej!", "se", Path("cache"))
        self.assertEqual(original, renderer.clip_path("Hej!", "se", Path("cache")))
        self.assertNotEqual(original, renderer.clip_path("Hej.", "se", Path("cache")))
        with patch.dict(renderer.RATES, {"se": "-10%"}):
            self.assertNotEqual(original, renderer.clip_path("Hej!", "se", Path("cache")))
        with patch.dict(renderer.VOICES, {"se": "different-voice"}):
            self.assertNotEqual(original, renderer.clip_path("Hej!", "se", Path("cache")))

    def test_clip_cache_and_voice_configuration(self):
        async def save(path):
            Path(path).write_bytes(b"speech")

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "clip.mp3"
            with patch.object(renderer.edge_tts, "Communicate") as tts, \
                 patch.object(renderer.asyncio, "sleep", new_callable=AsyncMock):
                tts.return_value.save = AsyncMock(side_effect=save)
                asyncio.run(renderer.generate_clip("Cześć!", "pl", path))
                asyncio.run(renderer.generate_clip("Cześć!", "pl", path))
                tts.assert_called_once_with(
                    text="Cześć!", voice="pl-PL-ZofiaNeural", rate="-15%", pitch="+0Hz"
                )
                self.assertEqual(path.read_bytes(), b"speech")

    def test_custom_voice_rate_and_pitch_are_used_for_synthesis(self):
        async def save(path):
            Path(path).write_bytes(b"speech")

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "clip.mp3"
            with patch.object(renderer.edge_tts, "Communicate") as tts:
                tts.return_value.save = AsyncMock(side_effect=save)
                asyncio.run(renderer.generate_clip(
                    "Hej!", "se", path,
                    voice="sv-SE-SomeoneNeural", rate="+5%", pitch="+2Hz",
                ))
            tts.assert_called_once_with(
                text="Hej!",
                voice="sv-SE-SomeoneNeural",
                rate="+5%",
                pitch="+2Hz",
            )
            self.assertNotEqual(
                renderer.clip_path(
                    "Hej!", "se", Path("cache"),
                    "sv-SE-SomeoneNeural", "+5%", "+2Hz",
                ),
                renderer.clip_path("Hej!", "se", Path("cache")),
            )

    def test_unpunctuated_vocabulary_has_sentence_boundary_for_tts(self):
        async def save(path):
            Path(path).write_bytes(b"speech")

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "clip.mp3"
            with patch.object(renderer.edge_tts, "Communicate") as tts:
                tts.return_value.save = AsyncMock(side_effect=save)
                asyncio.run(renderer.generate_clip("Kanin", "se", path))
                tts.assert_called_once_with(
                    text="Kanin.", voice="sv-SE-SofieNeural", rate="-5%", pitch="+0Hz"
                )
        for text in ("Hej!", "Varför?", "Hej."):
            self.assertEqual(renderer.speech_text(text), text)
        self.assertEqual(
            renderer.clip_path("Kanin", "se", Path("cache")),
            renderer.clip_path("Kanin.", "se", Path("cache")),
        )

    def test_failed_or_empty_tts_does_not_publish_partial_clip(self):
        async def fail(path):
            Path(path).write_bytes(b"partial")
            raise ConnectionError("Offline")

        for save, error in [
            (AsyncMock(side_effect=fail), ConnectionError),
            (AsyncMock(), RuntimeError),
        ]:
            with self.subTest(error=error), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "clip.mp3"
                with patch.object(renderer.edge_tts, "Communicate") as tts, \
                     patch.object(renderer.asyncio, "sleep", new_callable=AsyncMock):
                    tts.return_value.save = save
                    with self.assertRaises(error):
                        asyncio.run(renderer.generate_clip("Hej!", "se", path))
                self.assertEqual(list(Path(directory).iterdir()), [])

    def test_no_audio_retries_with_fresh_requests_and_clean_staging(self):
        paths = []

        async def save(path):
            paths.append(Path(path))
            if len(paths) < 3:
                Path(path).write_bytes(b"partial")
                raise renderer.NoAudioReceived("No audio")
            Path(path).write_bytes(b"complete")

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "clip.mp3"
            with patch.object(renderer.edge_tts, "Communicate") as tts, \
                 patch.object(renderer.asyncio, "sleep", new_callable=AsyncMock) as sleep, \
                 self.assertLogs(renderer.LOGGER, level="WARNING") as logs:
                tts.return_value.save = AsyncMock(side_effect=save)
                asyncio.run(renderer.generate_clip("Fem", "se", path))
            self.assertEqual(tts.call_count, 3)
            self.assertEqual([x.args[0] for x in sleep.await_args_list], [2, 4])
            self.assertEqual(len(logs.output), 2)
            self.assertEqual(path.read_bytes(), b"complete")
            self.assertEqual(len(set(paths)), 3)
            self.assertEqual(list(Path(directory).iterdir()), [path])

    def test_no_audio_exhaustion_reports_context_and_leaves_no_cache(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "clip.mp3"
            with patch.object(renderer.edge_tts, "Communicate") as tts, \
                 patch.object(renderer.asyncio, "sleep", new_callable=AsyncMock), \
                 self.assertLogs(renderer.LOGGER, level="WARNING"):
                tts.return_value.save = AsyncMock(
                    side_effect=renderer.NoAudioReceived("No audio")
                )
                with self.assertRaisesRegex(RuntimeError, "after 3 attempts.*text='Fem'") as caught:
                    asyncio.run(renderer.generate_clip("Fem", "se", path))
            self.assertIsInstance(caught.exception.__cause__, renderer.NoAudioReceived)
            self.assertEqual(tts.call_count, 3)
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_normalization_and_audio_format(self):
        prepared = renderer.prepare_clip(tone().set_channels(2), "test")
        self.assertEqual(prepared.frame_rate, 44100)
        self.assertEqual(prepared.channels, 1)
        self.assertEqual(prepared.sample_width, 2)
        self.assertAlmostEqual(prepared.dBFS, -20.0, delta=0.01)
        self.assertLessEqual(prepared.max_dBFS, -1.0)

    def test_tts_padding_is_trimmed_before_normalization(self):
        speech = tone(350)
        padded = renderer.silence(275) + speech + renderer.silence(1250)
        prepared = renderer.prepare_clip(padded, "padded greeting")
        self.assertAlmostEqual(prepared.dBFS, -20.0, delta=0.01)
        self.assertGreaterEqual(len(prepared), 440)
        self.assertLessEqual(len(prepared), 460)
        self.assertGreater(prepared[50:350].rms, 0)
        self.assertLessEqual(prepared.max_dBFS, -1.0)

    def test_high_peak_speech_is_compressed_before_normalization(self):
        speech = (
            tone(300).apply_gain(-18)
            + tone(5).fade_in(2).fade_out(2)
            + tone(300).apply_gain(-18)
        )
        with self.assertLogs(renderer.LOGGER, level="WARNING"):
            prepared = renderer.prepare_clip(speech, "high peak speech")
        self.assertEqual(len(prepared), len(speech))
        self.assertAlmostEqual(prepared.dBFS, -20.0, delta=0.01)
        self.assertLessEqual(prepared.max_dBFS, -1.0)

    def test_short_loud_word_is_peak_limited_slightly_below_target(self):
        def word(transient_ms):
            quiet = tone(400).apply_gain(-20)
            return quiet + tone(transient_ms).apply_gain(6) + quiet

        with patch.object(renderer, "compress_dynamic_range", side_effect=lambda audio, **_: audio):
            with self.assertLogs(renderer.LOGGER, level="WARNING") as logs:
                prepared = renderer.prepare_clip(word(10), "short word")
            self.assertIn("below target", "\n".join(logs.output))
            self.assertLess(prepared.dBFS, -20.0)
            self.assertGreater(prepared.dBFS, -23.0)
            self.assertLessEqual(prepared.max_dBFS, -1.0)
            with self.assertRaises(ValueError):
                renderer.prepare_clip(word(2), "spiky word")

    def test_empty_silent_or_unscalable_clip_is_rejected(self):
        impulse = AudioSegment(
            data=b"\xff\x7f" + b"\x00\x00" * 44100,
            sample_width=2, frame_rate=44100, channels=1,
        )
        for audio in [AudioSegment.empty(), renderer.silence(100), impulse]:
            with self.subTest(audio=audio):
                with self.assertRaises(ValueError):
                    renderer.prepare_clip(audio, "test")

    def test_entry_timestamps_and_no_third_language(self):
        clips = {lang: renderer.prepare_clip(tone(123), lang) for lang in renderer.LANGUAGES}
        for target in renderer.TARGETS:
            with self.subTest(target=target):
                track, timing = renderer.append_entry(
                    renderer.silence(1000), entry(), clips, target
                )
                self.assertEqual(timing["id"], "phrase_000001")
                self.assertEqual(timing["entry_start_ms"], 1000)
                self.assertEqual(timing["se"]["start_ms"], 1000)
                self.assertEqual(timing["se"]["end_ms"], 1123)
                self.assertEqual(timing[target]["start_ms"], 3123)
                self.assertEqual(timing[target]["end_ms"], 3246)
                self.assertEqual(timing["entry_end_ms"], 5746)
                self.assertEqual(len(track), 5746)
                self.assertNotIn("en" if target == "pl" else "pl", timing)
                self.assertEqual(track[:1000].rms, 0)
                self.assertEqual(track[1123:3123].rms, 0)
                self.assertEqual(track[3246:].rms, 0)

    def test_invalid_topic_duration_or_missing_tools(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "output"
            for duration in [0, -1, math.inf, math.nan]:
                with self.subTest(duration=duration):
                    with self.assertRaises(ValueError):
                        asyncio.run(renderer.build_audio_tracks(
                            output=output, max_duration_seconds=duration
                        ))
            with self.assertRaisesRegex(ValueError, "Unknown topic"):
                asyncio.run(renderer.build_audio_tracks(output=output, topic="Missing"))
            with patch.object(renderer.shutil, "which", return_value=None):
                with self.assertRaisesRegex(RuntimeError, "ffmpeg"):
                    asyncio.run(renderer.build_audio_tracks(output=output))
            self.assertFalse(output.exists())

    def test_five_minute_cap_keeps_same_complete_entries(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            transcript = root / "input.json"
            transcript.write_text(json.dumps([
                entry(identifier=f"phrase_{i:06d}") for i in range(1, 101)
            ]), encoding="utf-8")
            clips = {"se": tone(200), "pl": tone(600), "en": tone(300), "ru": tone(400)}

            def decode(path, **kwargs):
                return clips[Path(path).name.split("_")[0]]

            with patch.object(renderer.shutil, "which", return_value="/mock/ffmpeg"), \
                 patch.object(renderer, "generate_clip", new_callable=AsyncMock), \
                 patch.object(AudioSegment, "from_file", side_effect=decode), \
                 patch.object(renderer, "export_section") as export:
                asyncio.run(renderer.build_audio_tracks(
                    transcript, root / "output", root / "cache",
                    max_duration_seconds=300,
                ))
            _, tracks, manifests = export.call_args.args
            self.assertEqual(len(manifests["pl"]["entries"]), 56)
            self.assertEqual(len(manifests["en"]["entries"]), 56)
            self.assertEqual(len(tracks["pl"]), 297800)
            for target in renderer.TARGETS:
                self.assertLessEqual(len(tracks[target]), 300000)
                self.assertEqual(
                    manifests[target]["entries"][-1]["entry_end_ms"], len(tracks[target])
                )
            self.assertEqual(
                [x["id"] for x in manifests["pl"]["entries"]],
                [x["id"] for x in manifests["en"]["entries"]],
            )

    def test_preview_too_short_does_not_export(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "input.json"
            path.write_text(json.dumps([entry()]), encoding="utf-8")
            with patch.object(renderer.shutil, "which", return_value="/mock/ffmpeg"), \
                 patch.object(renderer, "generate_clip", new_callable=AsyncMock), \
                 patch.object(AudioSegment, "from_file", return_value=tone()), \
                 patch.object(renderer, "export_section") as export:
                with self.assertRaisesRegex(ValueError, "too short"):
                    asyncio.run(renderer.build_audio_tracks(
                        path, root / "output", root / "cache", max_duration_seconds=1
                    ))
                export.assert_not_called()

    def test_all_language_pairs_use_only_selected_clips(self):
        for source in renderer.LANGUAGES:
            for target in renderer.LANGUAGES:
                if source == target:
                    continue
                with self.subTest(source=source, target=target), \
                     tempfile.TemporaryDirectory() as directory:
                    root = Path(directory)
                    transcript = root / "input.json"
                    transcript.write_text(json.dumps([entry()]), encoding="utf-8")
                    with patch.object(renderer.shutil, "which", return_value="/mock/ffmpeg"), \
                         patch.object(renderer, "generate_clip", new_callable=AsyncMock) as synth, \
                         patch.object(AudioSegment, "from_file", return_value=tone()), \
                         patch.object(renderer, "export_section") as export:
                        asyncio.run(renderer.build_audio_tracks(
                            transcript, root / "output", root / "cache",
                            source=source, targets=(target,),
                        ))
                    self.assertEqual(
                        [call.args[1] for call in synth.await_args_list], [source, target]
                    )
                    _, tracks, manifests = export.call_args.args
                    self.assertEqual(list(tracks), [target])
                    manifest = manifests[target]
                    self.assertEqual(manifest["source_language"], source)
                    self.assertEqual(manifest["target_language"], target)
                    self.assertRegex(
                        manifest["audio_file"],
                        rf"^01_greetings_{source}_{target}_\d{{4}}-\d{{2}}-\d{{2}}_\d{{2}}-\d{{2}}-\d{{2}}\.mp3$",
                    )
                    timing = manifest["entries"][0]
                    self.assertEqual(timing["id"], entry()["id"])
                    self.assertEqual(timing[source]["text"], entry()[source])
                    self.assertEqual(timing[target]["text"], entry()[target])
                    self.assertEqual(
                        timing[target]["start_ms"] - timing[source]["end_ms"], 2000
                    )
                    for lang in set(renderer.LANGUAGES) - {source, target}:
                        self.assertNotIn(lang, timing)

    def test_invalid_language_selections_are_rejected(self):
        for targets in [(), ("en", "en"), ("se",)]:
            with self.subTest(targets=targets):
                with self.assertRaises(ValueError):
                    asyncio.run(renderer.build_audio_tracks(targets=targets))

    def test_cli_language_selection(self):
        with patch.object(sys, "argv", [
            "transcription.py", "--source", "en", "--target", "pl",
            "--topic", "Greetings", "--max-duration", "300",
        ]), patch.object(renderer, "build_audio_tracks", new_callable=AsyncMock) as build:
            renderer.main()
        build.assert_awaited_once()
        call = build.await_args
        assert call is not None
        self.assertEqual(call.kwargs, {
            "source": "en", "targets": ("pl",), "double_output": False,
            "engine": "azure",
        })

    def test_cli_can_select_edge_engine(self):
        with patch.object(sys, "argv", [
            "transcription.py", "--target", "pl", "--tts-engine", "edge",
        ]), patch.object(renderer, "build_audio_tracks", new_callable=AsyncMock) as build:
            renderer.main()
        call = build.await_args
        assert call is not None
        self.assertEqual(call.kwargs["engine"], "edge")

    def test_azure_clip_uses_licensed_service_and_separate_cache_key(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory)
            edge_path = renderer.clip_path("Cześć!", "pl", cache)
            azure_path = renderer.clip_path("Cześć!", "pl", cache, engine="azure")
            self.assertNotEqual(edge_path, azure_path)
            self.assertTrue(azure_path.name.startswith("pl_azure_"))
            azure = renderer.azure_speech()
            with patch.object(renderer, "azure_credentials", return_value=("k", "r")), \
                 patch.object(azure, "synthesize", return_value=b"mp3") as synth, \
                 patch.object(renderer.edge_tts, "Communicate") as edge:
                asyncio.run(renderer.generate_clip("Cześć!", "pl", azure_path, engine="azure"))
                asyncio.run(renderer.generate_clip("Cześć!", "pl", azure_path, engine="azure"))
            edge.assert_not_called()
            synth.assert_called_once()
            ssml = synth.call_args.args[0]
            self.assertIn('name="pl-PL-ZofiaNeural"', ssml)
            self.assertIn('rate="-15%"', ssml)
            self.assertIn("Cześć!", ssml)
            self.assertEqual(azure_path.read_bytes(), b"mp3")

    def test_azure_clip_retries_only_retryable_errors(self):
        azure = renderer.azure_speech()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "clip.mp3"
            responses = [azure.AzureSpeechError("HTTP 429", retryable=True), b"mp3"]
            with patch.object(renderer, "azure_credentials", return_value=("k", "r")), \
                 patch.object(azure, "synthesize", side_effect=responses), \
                 patch.object(renderer.asyncio, "sleep", new_callable=AsyncMock):
                asyncio.run(renderer.generate_clip("Hej!", "se", path, engine="azure"))
            self.assertEqual(path.read_bytes(), b"mp3")
            path.unlink()
            with patch.object(renderer, "azure_credentials", return_value=("k", "r")), \
                 patch.object(azure, "synthesize",
                              side_effect=azure.AzureSpeechError("HTTP 401")) as synth:
                with self.assertRaisesRegex(RuntimeError, "Azure Speech failed"):
                    asyncio.run(renderer.generate_clip("Hej!", "se", path, engine="azure"))
            synth.assert_called_once()
            self.assertFalse(path.exists())

    def test_cli_double_output(self):
        with patch.object(sys, "argv", [
            "transcription.py", "--source", "en", "--target", "pl", "--double-output",
        ]), patch.object(renderer, "build_audio_tracks", new_callable=AsyncMock) as build:
            renderer.main()
        call = build.await_args
        assert call is not None
        self.assertTrue(call.kwargs["double_output"])

    def test_double_output_timing_all_language_pairs(self):
        clips = {lang: renderer.prepare_clip(tone(200), lang) for lang in renderer.LANGUAGES}
        for source in renderer.LANGUAGES:
            for target in renderer.LANGUAGES:
                if source == target:
                    continue
                for double in (False, True):
                    with self.subTest(source=source, target=target, double=double):
                        track, timing = renderer.append_entry(
                            renderer.silence(1000), entry(), clips, target, source, double
                        )
                        playbacks = timing["target_playbacks"]
                        self.assertEqual(len(playbacks), 2 if double else 1)
                        self.assertEqual(timing[target], playbacks[0])
                        self.assertEqual(timing[source]["start_ms"], 1000)
                        self.assertEqual(timing[source]["end_ms"], 1200)
                        cursor = 3200
                        for playback in playbacks:
                            self.assertEqual(playback, {
                                "text": entry()[target],
                                "start_ms": cursor, "end_ms": cursor + 200,
                            })
                            self.assertGreater(track[cursor:cursor + 200].rms, 0)
                            self.assertEqual(track[cursor + 200:cursor + 2700].rms, 0)
                            cursor += 2700
                        self.assertEqual(timing["entry_end_ms"], cursor)
                        self.assertEqual(len(track), cursor)

    def test_double_output_cap_includes_second_playback(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            transcript = root / "input.json"
            transcript.write_text(json.dumps([
                entry(), entry(identifier="phrase_000002"),
            ]), encoding="utf-8")
            with patch.object(renderer.shutil, "which", return_value="/mock/ffmpeg"), \
                 patch.object(renderer, "generate_clip", new_callable=AsyncMock), \
                 patch.object(AudioSegment, "from_file", return_value=tone(200)), \
                 patch.object(renderer, "export_section") as export:
                asyncio.run(renderer.build_audio_tracks(
                    transcript, root / "output", root / "cache",
                    max_duration_seconds=15, source="en", targets=("pl", "se"),
                    double_output=True,
                ))
            _, tracks, manifests = export.call_args.args
            for target in ("pl", "se"):
                self.assertIn(f"_en_{target}_double_", manifests[target]["audio_file"])
                self.assertEqual(len(tracks[target]), 8600)
                self.assertEqual(len(manifests[target]["entries"]), 1)
                self.assertEqual(len(manifests[target]["entries"][0]["target_playbacks"]), 2)

    def test_last_phrase_failure_publishes_no_topic_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            transcript = root / "input.json"
            transcript.write_text(json.dumps([
                entry(), dict(entry(identifier="phrase_000002"), en="Goodbye!"),
            ]), encoding="utf-8")
            output = root / "output"
            output.mkdir()
            existing = output / "previous.mp3"
            existing.write_bytes(b"previous successful topic")

            async def synthesize(text, lang, path, engine="edge"):
                if text == "Goodbye!" and lang == "en":
                    raise RuntimeError("Last phrase failed")

            with patch.object(renderer.shutil, "which", return_value="/mock/ffmpeg"), \
                 patch.object(renderer, "generate_clip", side_effect=synthesize), \
                 patch.object(AudioSegment, "from_file", return_value=tone()), \
                 patch.object(renderer, "export_section") as export:
                with self.assertRaisesRegex(RuntimeError, "Last phrase failed"):
                    asyncio.run(renderer.build_audio_tracks(
                        transcript, output, root / "cache",
                    ))
                export.assert_not_called()
            self.assertEqual(list(output.iterdir()), [existing])
            self.assertEqual(existing.read_bytes(), b"previous successful topic")

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required")
    def test_real_mp3_export_manifests_and_preservation_on_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            transcript = root / "input.json"
            transcript.write_text(json.dumps([
                entry("Unused", "phrase_000003"), entry("Greetings"),
                dict(entry(identifier="phrase_000002"), se="Hejdå!")
            ]), encoding="utf-8")

            async def synthesize(text, lang, path, engine="edge"):
                with path.open("w+b") as audio_file:
                    tone(500).export(audio_file, format="mp3")

            output = root / "output"
            with patch.object(renderer, "generate_clip", side_effect=synthesize):
                asyncio.run(renderer.build_audio_tracks(
                    transcript, output, root / "cache", topic="Greetings"
                ))
            self.assertEqual(len(list(output.iterdir())), 2 * len(renderer.TARGETS))
            manifests = {}
            for target in renderer.TARGETS:
                audio_path = next(output.glob(f"02_greetings_se_{target}_*.mp3"))
                manifest = json.loads(audio_path.with_suffix(".json").read_text())
                manifests[target] = manifest
                self.assertEqual(
                    [x["id"] for x in manifest["entries"]],
                    ["phrase_000001", "phrase_000002"],
                )
                self.assertEqual(manifest["audio_file"], audio_path.name)
                self.assertEqual(manifest["target_language"], target)
                audio = AudioSegment.from_file(str(audio_path), format="mp3")
                info = mediainfo_json(str(audio_path))["streams"][0]
                self.assertEqual(int(info["sample_rate"]), 44100)
                self.assertLess(int(info["bit_rate"]), 192000)
                self.assertLessEqual(abs(len(audio) - manifest["total_duration_ms"]), 1)
                cursor = 1000
                for timing in manifest["entries"]:
                    self.assertEqual(timing["entry_start_ms"], cursor)
                    self.assertEqual(timing["se"]["start_ms"], cursor)
                    self.assertEqual(timing[target]["start_ms"] - timing["se"]["end_ms"], 2000)
                    self.assertEqual(timing["entry_end_ms"] - timing[target]["end_ms"], 2500)
                    for lang in ["se", target]:
                        segment = timing[lang]
                        self.assertEqual(set(segment), {"text", "start_ms", "end_ms"})
                        decoded_clip = audio[segment["start_ms"]:segment["end_ms"]]
                        self.assertAlmostEqual(decoded_clip.dBFS, -20.0, delta=0.5)
                    cursor = timing["entry_end_ms"]
                self.assertEqual(cursor, len(audio))
            self.assertEqual(
                [x["id"] for x in manifests["pl"]["entries"]],
                [x["id"] for x in manifests["en"]["entries"]],
            )
            originals = {path.name: path.read_bytes() for path in output.iterdir()}
            with patch.object(AudioSegment, "export", side_effect=RuntimeError("Export failed")):
                with self.assertRaisesRegex(RuntimeError, "Export failed"):
                    renderer.export_section(
                        output,
                        {target: tone(500) for target in renderer.TARGETS},
                        manifests,
                    )
            self.assertEqual(
                {path.name: path.read_bytes() for path in output.iterdir()}, originals
            )
            recreated = root / "removed-output"
            renderer.export_section(recreated, {
                target: AudioSegment.from_file(output / manifests[target]["audio_file"])
                for target in renderer.TARGETS
            }, manifests)
            self.assertEqual(len(list(recreated.iterdir())), 2 * len(renderer.TARGETS))
            encode = AudioSegment.export
            calls = 0

            def fail_second(audio, *args, **kwargs):
                nonlocal calls
                calls += 1
                if calls == 2:
                    raise RuntimeError("Second track failed")
                return encode(audio, *args, **kwargs)

            tracks = {
                target: AudioSegment.from_file(output / manifests[target]["audio_file"])
                for target in renderer.TARGETS
            }
            with patch.object(AudioSegment, "export", new=fail_second):
                with self.assertRaisesRegex(RuntimeError, "Second track failed"):
                    renderer.export_section(
                        output,
                        tracks,
                        manifests,
                    )
            self.assertEqual(calls, 2)
            self.assertEqual(
                {path.name: path.read_bytes() for path in output.iterdir()}, originals
            )


if __name__ == "__main__":
    unittest.main()
