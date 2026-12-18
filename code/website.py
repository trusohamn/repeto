"""Static website for Repeto.stream: homepage, course pages and printable transcripts."""

from __future__ import annotations

import hashlib
import html
import json
import random
import re
import shutil
from pathlib import Path
from urllib.parse import urlparse

from jinja2 import Environment, FileSystemLoader, StrictUndefined
from markupsafe import Markup

ROOT = Path(__file__).resolve().parent.parent
BRAND = 'Repeto.stream'
GITHUB_URL = 'https://github.com/trusohamn/repeto'
EMAIL = 'repeto.stream@gmail.com'

ORDER = ['sv', 'pl', 'en', 'ru', 'es', 'de', 'fr']
NATIVE = {
    'sv': 'Svenska', 'pl': 'Polski', 'en': 'English', 'ru': 'Русский',
    'es': 'Español', 'de': 'Deutsch', 'fr': 'Français',
}
NAMES = {
    'en': {'sv': 'Swedish', 'pl': 'Polish', 'en': 'English', 'ru': 'Russian', 'es': 'Spanish', 'de': 'German', 'fr': 'French'},
    'sv': {'sv': 'Svenska', 'pl': 'Polska', 'en': 'Engelska', 'ru': 'Ryska', 'es': 'Spanska', 'de': 'Tyska', 'fr': 'Franska'},
    'pl': {'sv': 'Szwedzki', 'pl': 'Polski', 'en': 'Angielski', 'ru': 'Rosyjski', 'es': 'Hiszpański', 'de': 'Niemiecki', 'fr': 'Francuski'},
    'ru': {'sv': 'Шведский', 'pl': 'Польский', 'en': 'Английский', 'ru': 'Русский', 'es': 'Испанский', 'de': 'Немецкий', 'fr': 'Французский'},
    'es': {'sv': 'Sueco', 'pl': 'Polaco', 'en': 'Inglés', 'ru': 'Ruso', 'es': 'Español', 'de': 'Alemán', 'fr': 'Francés'},
    'de': {'sv': 'Schwedisch', 'pl': 'Polnisch', 'en': 'Englisch', 'ru': 'Russisch', 'es': 'Spanisch', 'de': 'Deutsch', 'fr': 'Französisch'},
    'fr': {'sv': 'Suédois', 'pl': 'Polonais', 'en': 'Anglais', 'ru': 'Russe', 'es': 'Espagnol', 'de': 'Allemand', 'fr': 'Français'},
}
PRACTICE_KEY = {'sv': 'se'}

# Course picker sentence: "<speak> [language] <learn> [language]", in the speaker's language.
PICKER = {
    'en': {'speak': 'I speak', 'learn': 'and want to learn', 'start': 'Start listening', 'self': 'English',
           'targets': {k: v for k, v in NAMES['en'].items()}},
    'sv': {'speak': 'Jag talar', 'learn': 'och vill lära mig', 'start': 'Börja lyssna', 'self': 'svenska',
           'targets': {k: v.lower() for k, v in NAMES['sv'].items()}},
    'pl': {'speak': 'Mówię', 'learn': 'i chcę się uczyć', 'start': 'Zacznij słuchać', 'self': 'po polsku',
           'targets': {'sv': 'szwedzkiego', 'pl': 'polskiego', 'en': 'angielskiego', 'ru': 'rosyjskiego',
                       'es': 'hiszpańskiego', 'de': 'niemieckiego', 'fr': 'francuskiego'}},
    'ru': {'speak': 'Я говорю', 'learn': 'и хочу учить', 'start': 'Начать слушать', 'self': 'по-русски',
           'targets': {k: v.lower() for k, v in NAMES['ru'].items()}},
    'es': {'speak': 'Hablo', 'learn': 'y quiero aprender', 'start': 'Empezar a escuchar', 'self': 'español',
           'targets': {k: v.lower() for k, v in NAMES['es'].items()}},
    'de': {'speak': 'Ich spreche', 'learn': 'und möchte lernen:', 'start': 'Jetzt anhören', 'self': 'Deutsch',
           'targets': NAMES['de']},
    'fr': {'speak': 'Je parle', 'learn': 'et je veux apprendre', 'start': 'Commencer à écouter', 'self': 'français',
           'targets': {k: v.lower() for k, v in NAMES['fr'].items()}},
}
PICKER_LABELS = {
    'en': ('Language you speak', 'Language you want to learn'),
    'sv': ('Språk du talar', 'Språk du vill lära dig'),
    'pl': ('Język, którym mówisz', 'Język, którego chcesz się uczyć'),
    'ru': ('Язык, на котором вы говорите', 'Язык, который вы хотите изучать'),
    'es': ('Idioma que hablas', 'Idioma que quieres aprender'),
    'de': ('Sprache, die du sprichst', 'Sprache, die du lernen möchtest'),
    'fr': ('Langue que tu parles', 'Langue que tu veux apprendre'),
}

UI = {
    'en': {
        'all_episodes': 'All episodes and transcripts', 'no_transcript': 'There is no transcript for this episode yet.',
        'skip': 'Skip to content', 'all_courses': 'All courses',
        'episodes': ('episode', 'episodes'), 'topics': ('practice topic', 'practice topics'),
        'chapters': ('story chapter', 'story chapters'), 'phrases': ('phrase', 'phrases'), 'listening': 'of listening',
        'hm': '{h} h {m} min', 'min': 'min',
        'spotify': 'Listen on Spotify', 'youtube': 'Listen on YouTube', 'transcripts': 'Printable transcripts',
        'soon_spotify': 'This course is coming to Spotify soon.',
        'how': 'How to listen',
        'steps': [
            ('Press play', 'Put the screen away and enjoy listening.'),
            ('Say it out loud', 'You hear a phrase in your language. Say it in the new language during the pause.'),
            ('Listen and repeat', 'The answer is played twice. Say it along with the voice.'),
        ],
        'play': 'Play', 'now_playing': 'Now playing', 'player': 'Course player',
        'kind_story': 'Story', 'episode': 'Episode', 'transcript': 'Transcript',
        'print_season': 'Print all transcripts', 'print': 'Print', 'back': 'Back to the course',
        'hear': 'You hear', 'say': 'You say',
        'practice_intro': 'You hear the left column. Say the right column out loud in the pause – then the answer is played twice.',
        'part1': 'Part 1 · Listen to the chapter', 'part2': 'Part 2 · Practise the words',
        'part3': 'Part 3 · Listen to the chapter again',
        'again': 'The same text is read again.',
        'translation': 'Translation', 'mistake': 'Spotted a mistake?',
        'mistake_text': 'Soon you will be able to suggest a correction right here.', 'soon': 'Coming soon',
        'until': 'Until then, write to us:', 'open_source': 'Repeto.stream is free and open source.',
        'voices': 'AI-generated voices (Microsoft Azure).',
    },
    'sv': {
        'all_episodes': 'Alla avsnitt och transkript', 'no_transcript': 'Det finns inget transkript för det här avsnittet än.',
        'skip': 'Hoppa till innehållet', 'all_courses': 'Alla kurser',
        'episodes': ('avsnitt', 'avsnitt'), 'topics': ('övningsämne', 'övningsämnen'),
        'chapters': ('berättelsekapitel', 'berättelsekapitel'), 'phrases': ('fras', 'fraser'), 'listening': 'lyssning',
        'hm': '{h} tim {m} min', 'min': 'min',
        'spotify': 'Lyssna på Spotify', 'youtube': 'Lyssna på YouTube', 'transcripts': 'Utskrivbara transkript',
        'soon_spotify': 'Kursen kommer snart till Spotify.',
        'how': 'Så lyssnar du',
        'steps': [
            ('Tryck på play', 'Lägg undan skärmen och lyssna i lugn och ro.'),
            ('Säg det högt', 'Du hör en fras på ditt språk. Säg den på det nya språket i pausen.'),
            ('Lyssna och härma', 'Svaret spelas två gånger. Säg det igen tillsammans med rösten.'),
        ],
        'play': 'Spela', 'now_playing': 'Spelas nu', 'player': 'Kursspelare',
        'kind_story': 'Berättelse', 'episode': 'Avsnitt', 'transcript': 'Transkript',
        'print_season': 'Skriv ut alla transkript', 'print': 'Skriv ut', 'back': 'Tillbaka till kursen',
        'hear': 'Du hör', 'say': 'Du säger',
        'practice_intro': 'Du hör vänster kolumn. Säg höger kolumn högt i pausen – sedan spelas svaret två gånger.',
        'part1': 'Del 1 · Lyssna på kapitlet', 'part2': 'Del 2 · Öva orden',
        'part3': 'Del 3 · Lyssna på kapitlet igen',
        'again': 'Samma text läses igen.',
        'translation': 'Översättning', 'mistake': 'Hittat ett fel?',
        'mistake_text': 'Snart kan du föreslå en rättelse direkt här.', 'soon': 'Kommer snart',
        'until': 'Till dess, skriv till oss:', 'open_source': 'Repeto.stream är gratis och har öppen källkod.',
        'voices': 'AI-genererade röster (Microsoft Azure).',
    },
    'pl': {
        'all_episodes': 'Wszystkie odcinki i transkrypcje', 'no_transcript': 'Ten odcinek nie ma jeszcze transkrypcji.',
        'skip': 'Przejdź do treści', 'all_courses': 'Wszystkie kursy',
        'episodes': ('odcinek', 'odcinki', 'odcinków'), 'topics': ('temat ćwiczeń', 'tematy ćwiczeń', 'tematów ćwiczeń'),
        'chapters': ('rozdział opowieści', 'rozdziały opowieści', 'rozdziałów opowieści'), 'phrases': ('fraza', 'frazy', 'fraz'), 'listening': 'słuchania',
        'hm': '{h} godz. {m} min', 'min': 'min',
        'spotify': 'Słuchaj na Spotify', 'youtube': 'Słuchaj na YouTube', 'transcripts': 'Transkrypcje do druku',
        'soon_spotify': 'Ten kurs wkrótce pojawi się na Spotify.',
        'how': 'Jak słuchać',
        'steps': [
            ('Naciśnij play', 'Odłóż ekran i słuchaj swobodnie.'),
            ('Powiedz to na głos', 'Słyszysz zdanie w swoim języku. W pauzie powiedz je w nowym języku.'),
            ('Słuchaj i powtarzaj', 'Odpowiedź pada dwa razy. Powtórz ją razem z lektorem.'),
        ],
        'play': 'Odtwórz', 'now_playing': 'Teraz odtwarzane', 'player': 'Odtwarzacz kursu',
        'kind_story': 'Opowieść', 'episode': 'Odcinek', 'transcript': 'Transkrypcja',
        'print_season': 'Wydrukuj wszystkie transkrypcje', 'print': 'Drukuj', 'back': 'Wróć do kursu',
        'hear': 'Słyszysz', 'say': 'Mówisz',
        'practice_intro': 'Słyszysz lewą kolumnę. W pauzie powiedz na głos prawą – potem odpowiedź zabrzmi dwa razy.',
        'part1': 'Część 1 · Posłuchaj rozdziału', 'part2': 'Część 2 · Ćwicz słowa',
        'part3': 'Część 3 · Posłuchaj rozdziału jeszcze raz',
        'again': 'Ten sam tekst czytany jest ponownie.',
        'translation': 'Tłumaczenie', 'mistake': 'Widzisz błąd?',
        'mistake_text': 'Wkrótce zaproponujesz poprawkę bezpośrednio tutaj.', 'soon': 'Wkrótce',
        'until': 'Do tego czasu napisz do nas:', 'open_source': 'Repeto.stream jest darmowe i ma otwarty kod źródłowy.',
        'voices': 'Głosy wygenerowane przez AI (Microsoft Azure).',
    },
    'ru': {
        'all_episodes': 'Все эпизоды и тексты', 'no_transcript': 'Для этого эпизода текста пока нет.',
        'skip': 'Перейти к содержанию', 'all_courses': 'Все курсы',
        'episodes': ('эпизод', 'эпизода', 'эпизодов'), 'topics': ('тема для практики', 'темы для практики', 'тем для практики'),
        'chapters': ('глава истории', 'главы истории', 'глав истории'), 'phrases': ('фраза', 'фразы', 'фраз'), 'listening': 'прослушивания',
        'hm': '{h} ч {m} мин', 'min': 'мин',
        'spotify': 'Слушать в Spotify', 'youtube': 'Слушать на YouTube', 'transcripts': 'Тексты для печати',
        'soon_spotify': 'Скоро этот курс появится в Spotify.',
        'how': 'Как слушать',
        'steps': [
            ('Нажмите play', 'Начните с первого эпизода и отложите экран.'),
            ('Скажите вслух', 'Вы слышите фразу на своём языке. В паузе скажите её на новом языке.'),
            ('Слушайте и повторяйте', 'Ответ звучит дважды. Повторите его вместе с диктором.'),
        ],
        'play': 'Слушать', 'now_playing': 'Сейчас звучит', 'player': 'Плеер курса',
        'kind_story': 'История', 'episode': 'Эпизод', 'transcript': 'Текст',
        'print_season': 'Распечатать все тексты', 'print': 'Распечатать', 'back': 'Назад к курсу',
        'hear': 'Вы слышите', 'say': 'Вы говорите',
        'practice_intro': 'Вы слышите левую колонку. В паузе скажите вслух правую – затем ответ прозвучит дважды.',
        'part1': 'Часть 1 · Слушайте главу', 'part2': 'Часть 2 · Тренируйте слова',
        'part3': 'Часть 3 · Послушайте главу ещё раз',
        'again': 'Тот же текст звучит ещё раз.',
        'translation': 'Перевод', 'mistake': 'Нашли ошибку?',
        'mistake_text': 'Скоро здесь можно будет предложить исправление.', 'soon': 'Скоро',
        'until': 'А пока напишите нам:', 'open_source': 'Repeto.stream — бесплатный проект с открытым исходным кодом.',
        'voices': 'Голоса созданы ИИ (Microsoft Azure).',
    },
    'es': {
        'all_episodes': 'Todos los episodios y transcripciones', 'no_transcript': 'Este episodio todavía no tiene transcripción.',
        'skip': 'Saltar al contenido', 'all_courses': 'Todos los cursos',
        'episodes': ('episodio', 'episodios'), 'topics': ('tema de práctica', 'temas de práctica'),
        'chapters': ('capítulo del cuento', 'capítulos del cuento'), 'phrases': ('frase', 'frases'), 'listening': 'de escucha',
        'hm': '{h} h {m} min', 'min': 'min',
        'spotify': 'Escuchar en Spotify', 'youtube': 'Escuchar en YouTube', 'transcripts': 'Transcripciones para imprimir',
        'soon_spotify': 'Este curso llegará pronto a Spotify.',
        'how': 'Cómo escuchar',
        'steps': [
            ('Dale al play', 'Empieza por el episodio 1 y aparta la pantalla.'),
            ('Dilo en voz alta', 'Oyes una frase en tu idioma. Dila en el nuevo idioma durante la pausa.'),
            ('Escucha y repite', 'La respuesta suena dos veces. Repítela junto con la voz.'),
        ],
        'play': 'Reproducir', 'now_playing': 'Reproduciendo', 'player': 'Reproductor del curso',
        'kind_story': 'Historia', 'episode': 'Episodio', 'transcript': 'Transcripción',
        'print_season': 'Imprimir todas las transcripciones', 'print': 'Imprimir', 'back': 'Volver al curso',
        'hear': 'Oyes', 'say': 'Dices',
        'practice_intro': 'Oyes la columna de la izquierda. Di en voz alta la de la derecha durante la pausa; después la respuesta suena dos veces.',
        'part1': 'Parte 1 · Escucha el capítulo', 'part2': 'Parte 2 · Practica las palabras',
        'part3': 'Parte 3 · Escucha el capítulo otra vez',
        'again': 'Se lee el mismo texto otra vez.',
        'translation': 'Traducción', 'mistake': '¿Has visto un error?',
        'mistake_text': 'Pronto podrás sugerir una corrección aquí mismo.', 'soon': 'Próximamente',
        'until': 'Mientras tanto, escríbenos:', 'open_source': 'Repeto.stream es gratuito y de código abierto.',
        'voices': 'Voces generadas por IA (Microsoft Azure).',
    },
    'de': {
        'all_episodes': 'Alle Folgen und Transkripte', 'no_transcript': 'Für diese Folge gibt es noch kein Transkript.',
        'skip': 'Zum Inhalt springen', 'all_courses': 'Alle Kurse',
        'episodes': ('Folge', 'Folgen'), 'topics': ('Übungsthema', 'Übungsthemen'),
        'chapters': ('Kapitel', 'Kapitel'), 'phrases': ('Ausdruck', 'Ausdrücke'), 'listening': 'Hörzeit',
        'hm': '{h} Std. {m} Min.', 'min': 'Min.',
        'spotify': 'Auf Spotify hören', 'youtube': 'Auf YouTube hören', 'transcripts': 'Transkripte zum Ausdrucken',
        'soon_spotify': 'Dieser Kurs kommt bald auf Spotify.', 'how': 'So hörst du zu',
        'steps': [('Abspielen', 'Lege den Bildschirm zur Seite und höre zu.'),
                  ('Laut sprechen', 'Du hörst einen Satz auf Deutsch. Sage ihn in der Pause in der neuen Sprache.'),
                  ('Zuhören und wiederholen', 'Die Antwort wird zweimal abgespielt. Sprich mit.')],
        'play': 'Abspielen', 'now_playing': 'Läuft gerade', 'player': 'Kursplayer',
        'kind_story': 'Geschichte', 'episode': 'Folge', 'transcript': 'Transkript',
        'print_season': 'Alle Transkripte drucken', 'print': 'Drucken', 'back': 'Zurück zum Kurs',
        'hear': 'Du hörst', 'say': 'Du sagst',
        'practice_intro': 'Du hörst die linke Spalte. Sage die rechte in der Pause laut; danach hörst du die Antwort zweimal.',
        'part1': 'Teil 1 · Höre das Kapitel', 'part2': 'Teil 2 · Übe die Wörter',
        'part3': 'Teil 3 · Höre das Kapitel noch einmal', 'again': 'Derselbe Text wird noch einmal gelesen.',
        'translation': 'Übersetzung', 'mistake': 'Einen Fehler entdeckt?',
        'mistake_text': 'Bald kannst du hier eine Korrektur vorschlagen.', 'soon': 'Demnächst',
        'until': 'Schreib uns bis dahin:', 'open_source': 'Repeto.stream ist kostenlos und quelloffen.',
        'voices': 'KI-generierte Stimmen (Microsoft Azure).',
    },
    'fr': {
        'all_episodes': 'Tous les épisodes et transcriptions', 'no_transcript': 'Cet épisode n’a pas encore de transcription.',
        'skip': 'Aller au contenu', 'all_courses': 'Tous les cours',
        'episodes': ('épisode', 'épisodes'), 'topics': ('thème de pratique', 'thèmes de pratique'),
        'chapters': ('chapitre', 'chapitres'), 'phrases': ('expression', 'expressions'), 'listening': 'd’écoute',
        'hm': '{h} h {m} min', 'min': 'min',
        'spotify': 'Écouter sur Spotify', 'youtube': 'Écouter sur YouTube', 'transcripts': 'Transcriptions à imprimer',
        'soon_spotify': 'Ce cours arrive bientôt sur Spotify.', 'how': 'Comment écouter',
        'steps': [('Lance la lecture', 'Pose ton écran et écoute.'),
                  ('Parle à voix haute', 'Tu entends une phrase en français. Dis-la dans la nouvelle langue pendant la pause.'),
                  ('Écoute et répète', 'La réponse passe deux fois. Répète avec la voix.')],
        'play': 'Lecture', 'now_playing': 'En cours de lecture', 'player': 'Lecteur du cours',
        'kind_story': 'Histoire', 'episode': 'Épisode', 'transcript': 'Transcription',
        'print_season': 'Imprimer toutes les transcriptions', 'print': 'Imprimer', 'back': 'Retour au cours',
        'hear': 'Tu entends', 'say': 'Tu dis',
        'practice_intro': 'Tu entends la colonne de gauche. Dis celle de droite à voix haute pendant la pause, puis écoute la réponse deux fois.',
        'part1': 'Partie 1 · Écoute le chapitre', 'part2': 'Partie 2 · Entraîne-toi avec les mots',
        'part3': 'Partie 3 · Écoute à nouveau le chapitre', 'again': 'Le même texte est lu une nouvelle fois.',
        'translation': 'Traduction', 'mistake': 'Une erreur ?',
        'mistake_text': 'Tu pourras bientôt proposer une correction ici.', 'soon': 'Bientôt',
        'until': 'En attendant, écris-nous :', 'open_source': 'Repeto.stream est gratuit et libre.',
        'voices': 'Voix générées par IA (Microsoft Azure).',
    },
}

PRACTICE_ID = re.compile(r'^repeto:[^:]+:topic-(\d+)$')
STORY_ID = re.compile(r'^([a-z0-9_]+):([a-z]{2}):([a-z]{2}):chapter-(\d+)$')
LIST_ITEM = re.compile(r'(?:•|\d+\.)\s+')
SPOTIFY_SHOW = re.compile(r'^https://open\.spotify\.com/show/([A-Za-z0-9]{22})$')
SPOTIFY_EPISODE_ID = re.compile(r'^[A-Za-z0-9]{22}$')


def spotify_episode_url(episode_id: str) -> str:
    if not isinstance(episode_id, str) or SPOTIFY_EPISODE_ID.fullmatch(episode_id) is None:
        raise ValueError(f'Invalid Spotify episode ID: {episode_id!r}')
    return f'https://open.spotify.com/episode/{episode_id}'


def bound_spotify_episode(course: dict, episode: dict) -> str | None:
    """Episode ID only when its mapping belongs to the course's current Spotify show."""
    if 'spotify_episode_id' not in episode:
        return None
    spotify_episode_url(episode['spotify_episode_id'])
    show_url = course.get('links', {}).get('Spotify')
    show_match = SPOTIFY_SHOW.fullmatch(show_url) if isinstance(show_url, str) else None
    if show_match and course.get('spotify_show_id') == show_match.group(1):
        return episode['spotify_episode_id']
    return None

e = html.escape


def text_to_html(text: str) -> str:
    """Render plain description text: blank lines split paragraphs, • or N. lines form lists."""
    blocks = []
    for paragraph in text.strip().split('\n\n'):
        lines = paragraph.splitlines()
        heading = [line for line in lines if not LIST_ITEM.match(line)]
        items = [LIST_ITEM.sub('', line, count=1) for line in lines if LIST_ITEM.match(line)]
        if heading and not items:
            blocks.append('<p>' + '<br>'.join(e(line) for line in lines) + '</p>')
            continue
        if heading:
            blocks.append('<p>' + '<br>'.join(e(line) for line in heading) + '</p>')
        tag = 'ol' if LIST_ITEM.match(lines[-1]) and lines[-1][0].isdigit() else 'ul'
        blocks.append(f'<{tag}>' + ''.join(f'<li>{e(item)}</li>' for item in items) + f'</{tag}>')
    return ''.join(blocks)


def plural(ui: str, n: int, key: str) -> str:
    forms = UI[ui][key]
    if len(forms) == 2:
        return forms[0] if n == 1 else forms[1]
    if n % 10 == 1 and n % 100 != 11:
        return forms[0]
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return forms[1]
    return forms[2]


def hours(ui: str, ms: int) -> str:
    minutes = round(ms / 60000)
    return UI[ui]['hm'].format(h=minutes // 60, m=minutes % 60)


def minutes(ui: str, ms: int) -> str:
    return f'{max(1, round(ms / 60000))} {UI[ui]["min"]}'


def short_title(title: str) -> str:
    for separator in (' – ', ': ', ' - '):
        if title.startswith(BRAND + separator):
            return title[len(BRAND + separator):]
    return title


def first_paragraph(text: str) -> str:
    return text.strip().split('\n\n', 1)[0].strip()


# ---------------------------------------------------------------------------
# Transcript data


def load_practice(path: Path | None = None) -> dict:
    """Return topics in course order: [{'topic': name, 'phrases': [{lang: text}]}]."""
    rows = json.loads((path or ROOT / 'courses/practice/transcript.json').read_text(encoding='utf-8'))
    topics: dict[str, list[dict]] = {}
    for row in rows:
        topics.setdefault(row['topic'], []).append(row)
    names_path = (path.parent if path else ROOT / 'courses/practice') / 'topics.json'
    names = json.loads(names_path.read_text(encoding='utf-8')) if names_path.exists() else {}
    return {'topics': [{'topic': topic, 'names': names.get(topic, {}), 'phrases': phrases} for topic, phrases in topics.items()]}


def load_story(story: str) -> dict | None:
    path = ROOT / 'courses/stories' / story / 'generated/transcript.json'
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else None


def practice_text(row: dict, lang: str) -> str:
    return row.get(PRACTICE_KEY.get(lang, lang)) or row.get(lang, '')


def topic_name(topic: dict, lang: str) -> str:
    names = topic['names']
    return names.get(PRACTICE_KEY.get(lang, lang)) or names.get(lang) or topic['topic']


def story_vocabulary_order(chapter: dict) -> list[dict]:
    """Vocabulary in the order it is spoken (mirrors the shuffle in story_course.py)."""
    vocabulary = list(chapter['vocabulary'])
    random.Random(f'{chapter["chapter_number"]}:{chapter["titles"]["pl"]}').shuffle(vocabulary)
    return vocabulary


# ---------------------------------------------------------------------------
# Rendering

TEMPLATES = Path(__file__).resolve().parent / 'templates'
ASSETS = Path(__file__).resolve().parent / 'site'
ENV = Environment(loader=FileSystemLoader(TEMPLATES), autoescape=True, trim_blocks=True, lstrip_blocks=True,
                  keep_trailing_newline=True, undefined=StrictUndefined)
ENV.globals.update(BRAND=BRAND, GITHUB_URL=GITHUB_URL, EMAIL=EMAIL)


def write_assets(root: Path) -> dict[str, str]:
    """Copy site assets to podcast/assets/ with content hashes; return {kind: relative url}."""
    folder = root / 'assets'
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir()
    urls = {}
    for kind, filename in (('css', 'site.css'), ('js', 'site.js'), ('player', 'course-player.js')):
        data = (ASSETS / filename).read_bytes()
        extension = filename.rsplit('.', 1)[1]
        name = f'site-{hashlib.sha256(data).hexdigest()[:10]}.{extension}'
        (folder / name).write_bytes(data)
        urls[kind] = f'assets/{name}'
    return urls


def structured_data(data: dict) -> Markup:
    """Serialize Schema.org JSON-LD safely for a Jinja script element."""
    return Markup(json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/'))


def render(template: str, *, assets: dict, title: str, lang: str, prefix: str, description: str, canonical: str,
           image: str | None, ui: str = 'en', json_ld: dict | None = None,
           hreflangs: list[dict[str, str]] | None = None, **context) -> str:
    return ENV.get_template(template).render(
        assets=assets, title=title, lang=lang, prefix=prefix, description=description, canonical=canonical,
        image=image, hreflangs=hreflangs or [], json_ld=structured_data(json_ld) if json_ld else None,
        t=UI[ui], **context)


# ---------------------------------------------------------------------------
# Homepage

WORD_PAIRS = [('Hej!', '¡Hola!'), ('Cześć!', 'Hello!'), ('Привет!', 'Hej!'), ('Hello!', 'Bonjour!'), ('¡Hola!', 'Hallo!')]

MOMENTS = ['Walking to school', 'Car rides', 'Cooking together', 'Quiet play', 'On the bus',
           'Doing chores', 'Winding down', 'Out for a run', 'Travelling']

STEPS = [
    ('step-1-pick.jpg', 'Pick a course', 'Choose the language you speak and the one you want to learn.'),
    ('step-2-play.jpg', 'Press play', "Put the screen away and enjoy listening."),
    ('step-3-say.jpg', 'Say it', 'You hear a phrase in your language. Say it in the new language during the pause.'),
    ('step-4-repeat.jpg', 'Check and repeat', 'The answer is played twice. Check what you said and say it again.'),
]

AUDIENCE = [
    ('family-1-screen-free.jpg', 'Screen-free', 'Nothing to look at, so you can listen while walking, driving or cooking.'),
    ('family-2-free.jpg', 'Free to use', 'No account or payment is needed. Spotify embeds are hosted by Spotify and may show ads or collect data.'),
    ('family-3-print.jpg', 'Printable transcripts', 'Every episode has a transcript you can read or print.'),
    ('family-4-beginner.jpg', 'Beginner-friendly', 'Starts from zero and repeats each phrase several times. No reading needed.'),
]

PLANNED = [
    ('soon-correction.jpg', 'Suggest a correction', 'Found a mistake in a phrase? You will be able to report it from the transcript page.'),
    ('soon-request.jpg', 'Request a language', 'You will be able to vote for the next language pair.'),
]


def course_counts(course: dict) -> dict:
    episodes = course['episodes']
    seasons = {str(k): [ep for ep in episodes if str(ep.get('season')) == str(k)] for k in course.get('seasons', {})}
    return {
        'episodes': len(episodes),
        'practice': len(seasons.get('1', [])),
        'story': len(seasons.get('2', [])),
        'ms': sum(int(ep.get('duration_ms') or 0) for ep in episodes),
    }


def episode_meta(course: dict, ui: str) -> str:
    counts = course_counts(course)
    result = f'{counts["episodes"]} {plural(ui, counts["episodes"], "episodes")}'
    if not any(ep.get('pending_audio') is True for ep in course['episodes']):
        result += f' · {hours(ui, counts["ms"])}'
    return result


def build_home(courses: list[dict], base_url: str, assets: dict) -> str:
    by_source: dict[str, list[dict]] = {}
    for course in courses:
        by_source.setdefault(course['source_language'], []).append(course)
    for group in by_source.values():
        group.sort(key=lambda c: ORDER.index(c['target_language']))
    sources = sorted(by_source, key=ORDER.index)
    groups = [{
        'source': source, 'native': NATIVE[source], 'name': NAMES['en'][source],
        'cards': [{
            'slug': c['slug'], 'target': c['target_language'],
            'pair': f'{NAMES["en"][source]} → {NAMES["en"][c["target_language"]]}',
            'title': short_title(c['title']), 'meta': episode_meta(c, 'en'),
        } for c in by_source[source]],
    } for source in sources]
    picker_data = {}
    for source in sources:
        words = PICKER[source]
        picker_data[source] = {
            'speak': words['speak'], 'learn': words['learn'], 'start': words['start'],
            'speak_label': PICKER_LABELS[source][0], 'learn_label': PICKER_LABELS[source][1],
            'courses': [{
                'target': c['target_language'], 'name': words['targets'][c['target_language']],
                'href': f'{c["slug"]}/', 'cover': f'{c["slug"]}/{c["cover"]}', 'title': short_title(c['title']),
                'pair': f'{NAMES[source][source]} → {NAMES[source][c["target_language"]]}',
                'meta': episode_meta(c, source),
            } for c in by_source[source]],
        }
    default = 'en' if 'en' in by_source else sources[0]
    picker = {
        'source': default, 'first': picker_data[default], 'course': picker_data[default]['courses'][0],
        'speak_options': [(s, PICKER[s]['self']) for s in sources],
        'json': Markup(json.dumps(picker_data, ensure_ascii=False).replace('</', '<\\/')),
    }
    total = len(courses)
    canonical = f'{base_url}/'
    json_ld = {
        '@context': 'https://schema.org', '@type': 'WebSite', 'name': BRAND, 'url': canonical,
        'description': f'Free audio language courses for children and adults. {total} language pairs.',
        'inLanguage': 'en',
    }
    return render(
        'home.html', assets=assets, title=f'{BRAND} – screen-free language learning on the go', lang='en', prefix='',
        description=f'Free audio language courses for children and adults. {total} language pairs.',
        canonical=canonical, image=f'{base_url}/social.jpeg', json_ld=json_ld,
        hreflangs=[{'code': 'en', 'href': canonical}, {'code': 'x-default', 'href': canonical}],
        total=total, groups=groups, picker=picker, word_pairs=WORD_PAIRS, moments=MOMENTS,
        steps=STEPS, audience=AUDIENCE, planned=PLANNED,
        story_cover=next((c['story_cover'] for c in courses if c.get('story_cover')), None),
    )


# ---------------------------------------------------------------------------
# Course pages


def transcript_name(episode: dict) -> str:
    return f'season-{episode["season"]}-episode-{int(episode["episode"]):02d}.html'


def episode_url(base_url: str, slug: str, episode: dict) -> str:
    """Public URL of an episode page (also used as the feed item <link>)."""
    return f'{base_url.rstrip("/")}/{slug}/transcripts/{transcript_name(episode)}'


def course_ui(course: dict) -> str:
    source = course.get('source_language') or course.get('language')
    return source if source in UI else 'en'


def season_name(season: str) -> str:
    return f'season-{season}.html'


def season_episodes(course: dict, season) -> list[dict]:
    return sorted((ep for ep in course['episodes'] if str(ep.get('season')) == str(season)), key=lambda ep: int(ep['episode']))


CHAPTER_OF = re.compile(r'\b\d+\s+\S{1,3}\s+\d+\b')


def story_title(title: str, story: str) -> str:
    """'Story: Chapter — Kapitel' -> 'Chapter — Kapitel' (the season heading already names the story)."""
    prefix = f'{story}: '
    return title[len(prefix):] if title.startswith(prefix) else title


def story_summary(text: str, story: str) -> str:
    """Drop leading sentences like 'Chapter 1 of 8 in "Story" (...).' that only repeat the season heading."""
    sentences = re.split(r'(?<=[.!?])\s+', text)
    while len(sentences) > 1 and (story in sentences[0] or CHAPTER_OF.search(sentences[0])):
        sentences.pop(0)
    return ' '.join(sentences)


def course_page(course: dict, base_url: str, assets: dict) -> str:
    ui = course['ui']
    t = UI[ui]
    source, target = course['source_language'], course['target_language']
    counts = course_counts(course)
    seasons = []
    for season, label in course.get('seasons', {}).items():
        episodes = season_episodes(course, season)
        seasons.append({
            'key': season, 'label': label,
            'kind': t['kind_story'] if any(':chapter-' in ep['id'] for ep in episodes) else None,
            'print': season_name(season) if any(ep.get('transcript') for ep in episodes) else None,
            'episodes': [{
                'number': int(ep['episode']), 'title': story_title(ep['title'], label), 'page': transcript_name(ep),
                'summary': (f'{ep["phrases"]} {plural(ui, ep["phrases"], "phrases")}' if 'phrases' in ep
                            else story_summary(first_paragraph(ep.get('description', '')), label)),
                'length': None if ep.get('pending_audio') is True else minutes(ui, int(ep.get('duration_ms') or 0)), 'transcript': ep.get('transcript'),
                'spotify': bound_spotify_episode(course, ep),
            } for ep in episodes],
        })
    stats = [
        (str(counts['episodes']), plural(ui, counts['episodes'], 'episodes')),
        (str(counts['practice']), plural(ui, counts['practice'], 'topics')),
        (str(counts['story']), plural(ui, counts['story'], 'chapters')),
    ]
    if not any(ep.get('pending_audio') is True for ep in course['episodes']):
        stats.append((hours(ui, counts['ms']), t['listening']))
    lead = first_paragraph(course.get('description', ''))
    player = next(({'spotify': ep['spotify'], 'title': ep['title'], 'number': ep['number'],
                    'season': season['key']}
                   for season in seasons for ep in season['episodes'] if ep['spotify']), None)
    canonical = f'{base_url}/{course["slug"]}/'
    image = f'{base_url}/{course["slug"]}/{course["cover"]}'
    json_ld = {
        '@context': 'https://schema.org', '@type': 'PodcastSeries', 'name': course['title'],
        'description': lead[:300], 'url': canonical, 'image': image, 'inLanguage': [NAMES['en'][source], NAMES['en'][target]],
        'about': [
            {'@type': 'Language', 'name': NAMES['en'][source]},
            {'@type': 'Language', 'name': NAMES['en'][target]},
        ],
        'numberOfEpisodes': counts['episodes'],
        'hasPart': [
            {'@type': 'PodcastEpisode', 'name': ep['title'],
             'url': episode_url(base_url, course['slug'], ep)}
            for ep in course['episodes']
        ],
    }
    if course.get('links', {}).get('Spotify'):
        json_ld['sameAs'] = [course['links']['Spotify']]
    return render(
        'course.html', assets=assets, title=course['title'], lang=ui, prefix='../', ui=ui, description=lead[:300],
        canonical=canonical, image=image, json_ld=json_ld,
        hreflangs=[{'code': ui, 'href': canonical}, {'code': 'x-default', 'href': f'{base_url}/'}],
        course=course, pair=f'{NAMES[ui][source]} → {NAMES[ui][target]}', heading=short_title(course['title']),
        lead=lead, stats=stats, links=course.get('links', {}), seasons=seasons, player=player,
    )


# ---------------------------------------------------------------------------
# Transcripts


def paragraphs(text: str) -> list[str]:
    return [p.strip() for p in text.split('\n\n') if p.strip()]


def sheet(course: dict, ep: dict, rows: list[tuple[str, str]], story: dict | None = None) -> dict:
    return {
        'cover': ep.get('cover') or course['cover'], 'label': course['seasons'].get(str(ep['season']), ''),
        'number': int(ep['episode']), 'title': ep['title'], 'rows': rows, 'story': story,
    }


def attach_transcripts(course: dict, practice: dict | None, stories: dict) -> dict[str, dict]:
    """Set episode['transcript'] for episodes we can render; return {episode id: sheet data}."""
    source, target = course['source_language'], course['target_language']
    sheets: dict[str, dict] = {}
    for ep in course['episodes']:
        practice_match = PRACTICE_ID.match(ep.get('id', ''))
        story_match = STORY_ID.match(ep.get('id', ''))
        if practice_match and practice:
            index = int(practice_match.group(1)) - 1
            if 0 <= index < len(practice['topics']):
                topic = practice['topics'][index]
                rows = [(practice_text(row, source), practice_text(row, target)) for row in topic['phrases']]
                if all(left and right for left, right in rows):
                    sheets[ep['id']] = sheet(course, ep, rows)
                    ep['phrases'] = len(rows)
        elif story_match:
            story_id, _, _, number = story_match.groups()
            story = stories.get(story_id)
            chapter = next((c for c in (story or {}).get('chapters', []) if int(c['chapter_number']) == int(number)), None)
            if chapter:
                rows = [(item['text'][source], item['text'][target]) for item in story_vocabulary_order(chapter)]
                text = {side: paragraphs(chapter['chapter_text'][lang]) for side, lang in (('source', source), ('target', target))}
                sheets[ep['id']] = sheet(course, ep, rows, text)
        if ep['id'] in sheets:
            ep['transcript'] = transcript_name(ep)
    return sheets


def doc_page(course: dict, title: str, sheets: list[dict], base_url: str, path: str, assets: dict,
             heading: str = 'h1', episode: dict | None = None) -> str:
    ui = course['ui']
    source, target = course['source_language'], course['target_language']
    listen = None
    if episode is not None:
        spotify_id = bound_spotify_episode(course, episode)
        spotify_url = spotify_episode_url(spotify_id) if spotify_id else None
        listen = {
            'cover': episode.get('cover') or course['cover'], 'label': course['seasons'].get(str(episode['season']), ''),
            'number': int(episode['episode']), 'title': episode['title'],
            'summary': '' if sheets else first_paragraph(episode.get('description', '')),
            'length': None if episode.get('pending_audio') is True else minutes(ui, int(episode.get('duration_ms') or 0)), 'links': course.get('links', {}),
            'spotify_episode_url': spotify_url,
        }
    canonical = f'{base_url}/{course["slug"]}/transcripts/{path}'
    course_url = f'{base_url}/{course["slug"]}/'
    image = f'{base_url}/{course["slug"]}/{course["cover"]}'
    if episode is not None:
        json_ld = {
            '@context': 'https://schema.org', '@type': 'PodcastEpisode', 'name': title,
            'description': listen['summary'] or f'{title} – {course["title"]}', 'url': canonical,
            'image': image, 'inLanguage': [NAMES['en'][source], NAMES['en'][target]],
            'isPartOf': {'@type': 'PodcastSeries', 'name': course['title'], 'url': course_url},
        }
        if listen['spotify_episode_url']:
            json_ld['sameAs'] = [listen['spotify_episode_url']]
        elif course.get('links', {}).get('Spotify'):
            json_ld['sameAs'] = [course['links']['Spotify']]
    else:
        json_ld = {
            '@context': 'https://schema.org', '@type': 'CollectionPage', 'name': title,
            'description': f'{UI[ui]["transcript"]}: {title}', 'url': canonical,
            'isPartOf': {'@type': 'PodcastSeries', 'name': course['title'], 'url': course_url},
        }
    return render(
        'transcript.html', assets=assets, title=f'{title} – {course["title"]}', lang=ui, prefix='../../', ui=ui,
        description=f'{UI[ui]["transcript"]}: {title}', canonical=canonical,
        image=image, json_ld=json_ld,
        hreflangs=[{'code': ui, 'href': canonical}, {'code': 'x-default', 'href': f'{base_url}/'}],
        sheets=sheets, heading=heading, course_title=course['title'], listen=listen,
        langs={'source': source, 'target': target}, names={'source': NAMES[ui][source], 'target': NAMES[ui][target]},
    )


def write_transcripts(directory: Path, course: dict, sheets: dict, base_url: str, assets: dict) -> list[str]:
    """Write one page per episode (with its transcript when available) and a printable page per season."""
    folder = directory / 'transcripts'
    if folder.exists():
        shutil.rmtree(folder)
    if not course['episodes']:
        return []
    folder.mkdir()
    written = []
    for season, label in course.get('seasons', {}).items():
        episodes = season_episodes(course, season)
        for ep in episodes:
            name = transcript_name(ep)
            sheet_list = [sheets[ep['id']]] if ep['id'] in sheets else []
            (folder / name).write_text(
                doc_page(course, ep['title'], sheet_list, base_url, name, assets, episode=ep), encoding='utf-8')
            written.append(name)
        with_sheets = [ep for ep in episodes if ep['id'] in sheets]
        if with_sheets:
            name = season_name(season)
            (folder / name).write_text(
                doc_page(course, label, [sheets[ep['id']] for ep in with_sheets], base_url, name, assets, 'h2'),
                encoding='utf-8')
            written.append(name)
    return written


# ---------------------------------------------------------------------------
# Site


def build_site(root: Path, courses: list[dict], base_url: str, practice: dict | None = None,
               stories: dict | None = None) -> None:
    """courses: catalog dicts with extra keys slug, cover and optionally story_cover (paths relative to course dir)."""
    base_url = base_url.rstrip('/')
    if practice is None:
        practice = load_practice()
    if stories is None:
        story_ids = {m.group(1) for c in courses for ep in c['episodes'] if (m := STORY_ID.match(ep.get('id', '')))}
        stories = {sid: data for sid in story_ids if (data := load_story(sid))}
    assets = write_assets(root)
    urls = [f'{base_url}/']
    for course in courses:
        course['ui'] = course_ui(course)
        directory = root / course['slug']
        sheets = attach_transcripts(course, practice, stories)
        for name in write_transcripts(directory, course, sheets, base_url, assets):
            urls.append(f'{base_url}/{course["slug"]}/transcripts/{name}')
        (directory / 'index.html').write_text(course_page(course, base_url, assets), encoding='utf-8')
        urls.append(f'{base_url}/{course["slug"]}/')
    (root / 'index.html').write_text(build_home(courses, base_url, assets), encoding='utf-8')
    sitemap = ''.join(f'<url><loc>{e(url)}</loc></url>' for url in sorted(urls))
    (root / 'sitemap.xml').write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{sitemap}</urlset>\n',
        encoding='utf-8')
    host = urlparse(base_url).path.rstrip('/')
    (root / 'robots.txt').write_text(
        f'User-agent: *\nDisallow: {host}/*/audio/\nAllow: /\n\nSitemap: {base_url}/sitemap.xml\n', encoding='utf-8')
