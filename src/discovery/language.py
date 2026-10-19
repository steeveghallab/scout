"""Language of a job posting from its own words: en, es, fr, de, ca (Catalan), pt or nl — None when
there is too little text to tell (a short title alone), never a guess.

Counts very common short words and letters. A word or letter used by several of these languages
counts for each of them ("de" for Spanish, French and Catalan; "ó" for Spanish and Catalan), so only
what one language has alone decides between them ("y", "con", "ñ" → Spanish; "amb", "i", "els", "ò"
→ Catalan; "et", "avec", "ê" → French; "het", "een", "ij" → Dutch). The language with the most hits
wins when it has at least `_MIN_HITS` and more than any other.
"""

import re

# (languages, words): each word counts once for every language listed.
_WORDS = [
    (("en",), "the and to of with for you we our is are will your this that be on as have from who "
              "team experience work or by at into about their they can"),
    (("es",), "y con los las sus más nuestro nuestra nuestros experiencia trabajo puesto equipo "
              "buscamos funciones también ofrecemos tu tus muy pero estos tiene hay hasta cuando "
              "donde sin lo únete tareas"),
    (("fr",), "et pour avec une est nous vous sur au aux dans votre vos notre poste entreprise "
              "équipe être ses cette qui sont missions profil des le"),
    (("de",), "der und mit für wir sie ist eine zu von auf im den bei oder sind dich dein "
              "deine ihr ihre nicht auch werden unser unsere"),
    (("ca",), "amb els dels per i busquem nostre nostra aquest aquesta som ets teves teus seva seu "
              "feina també perquè això hi treballem seran vols oferim creiem molt sense als pel pels "
              "seus seves tots totes fer cal"),
    (("pt",), "uma não você são dos em muito nosso nossa vaga atuar trabalhar é sua também equipe "
              "pessoas na"),
    (("nl",), "het een van voor met op aan bij naar ook niet wij jij jouw onze ons dat wat zijn hun "
              "worden wordt hebben heeft maar zoals tot om deze kunnen ervaring werk bedrijf"),
    (("de", "nl"), "die"),
    (("de", "pt"), "das"),
    (("es", "pt"), "para por como sobre empresa este esta estas desde requisitos será busca somos no"),
    (("es", "ca"), "el del una"),
    (("fr", "ca"), "les"),
    (("fr", "pt"), "mais ou"),
    (("ca", "pt"), "com"),
    (("es", "fr", "pt"), "entre nos"),
    (("es", "fr", "ca"), "la que se un"),
    (("es", "fr", "ca", "nl"), "de en"),
]
_WORD_LANGS: dict[str, tuple[str, ...]] = {}
for _langs, _words in _WORDS:
    for _w in _words.split():
        _WORD_LANGS[_w] = _langs
# (languages, letters): a word containing one of them counts once for every language listed.
_LETTERS = [
    (("es",), re.compile("[ñ]")),
    (("es", "pt"), re.compile("[á]")),
    (("es", "ca", "pt"), re.compile("[óíú]")),
    (("ca",), re.compile("[òï]|l·l")),        # "·" alone is a bullet point, not Catalan
    (("fr", "ca"), re.compile("[è]")),
    (("fr", "ca", "pt"), re.compile("[àç]")),
    (("fr", "pt"), re.compile("[êâô]")),
    (("fr",), re.compile("[ûùîœ]")),
    (("de",), re.compile("[äöüß]")),
    (("pt",), re.compile("[ãõ]")),
    (("nl",), re.compile("ij")),              # "zijn", "bij", "mogelijk"
]
_LANGS = ("en", "es", "fr", "de", "ca", "pt", "nl")
_TOKEN_RE = re.compile(r"[a-zà-öø-ÿœß·]+")
_MIN_HITS = 3


def language_hits(text: str | None) -> dict[str, int]:
    """How many words of the text point to each language."""
    counts = dict.fromkeys(_LANGS, 0)
    counts["es"] += len(re.findall("[¿¡]", text or ""))   # "¿Hablas inglés?", "¡Únete!"
    for token in _TOKEN_RE.findall((text or "").lower()):
        for lang in _WORD_LANGS.get(token, ()):
            counts[lang] += 1
        for langs, letters in _LETTERS:
            if letters.search(token):
                for lang in langs:
                    counts[lang] += 1
    return counts


def detect_language(text: str | None) -> str | None:
    """'en', 'es', 'fr', 'de', 'ca', 'pt' or 'nl', or None when the text is too short or mixed to tell."""
    ranked = sorted(language_hits(text).items(), key=lambda kv: kv[1], reverse=True)
    (best, hits), (_, second) = ranked[0], ranked[1]
    if hits < _MIN_HITS or hits == second:
        return None
    return best


def profile_languages(profile: dict) -> list[str]:
    """The profile's `languages` (en, fr, es…): the posting languages it reads. Raises ValueError when
    it lists none, so the run stops."""
    languages = (profile or {}).get("languages") or []
    if not languages:
        raise ValueError(f"Profile '{(profile or {}).get('_name')}' has no languages: add `languages` "
                         f"(en, fr, es…) in config/profiles.yaml")
    return languages
