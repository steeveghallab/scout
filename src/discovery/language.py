"""Language of a job posting from its own words: en, es, fr, de, ca (Catalan), pt or nl — None when
there is too little text to tell (a short title alone), never a guess.

Counts very common short words and letters. A word or letter used by several of these languages
counts for each of them ("de" for Spanish, French and Catalan; "ó" for Spanish and Catalan), so only
what one language has alone decides between them ("y", "con", "ñ" → Spanish; "amb", "i", "els", "ò"
→ Catalan; "et", "avec", "ê" → French; "het", "een", "ij" → Dutch). The language with the most hits
wins when it has at least `min_words` (`limits.language_min_words`) and more than any other.

The languages a job asks for (`asked_languages`) come from the languages its title names and those a line of
its description names as required, read against the ones the person works in (`spoken_languages`).
"""

import re
import unicodedata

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


def detect_language(text: str | None, min_words: int) -> str | None:
    """'en', 'es', 'fr', 'de', 'ca', 'pt' or 'nl', or None when the text is too short (fewer than `min_words` words of
    the language) or mixed to tell."""
    ranked = sorted(language_hits(text).items(), key=lambda kv: kv[1], reverse=True)
    (best, hits), (_, second) = ranked[0], ranked[1]
    if hits < min_words or hits == second:
        return None
    return best


# A line that is an item of a list: "* Jornada completa", "- Office", "•Excel"; not "**Requisitos**"
_LIST_ITEM_RE = re.compile(r"^[ \t]*(?:[*\-–][ \t]+|[•·▪●◦‣✓✔➢►][ \t]*)\S.*$", re.M)


def ad_language(title: str | None, description: str | None, read: list[str], min_words: int) -> str | None:
    """The ad's language (detect_language of its title and description), None when too little text to tell. When it is
    not in `read` (the languages the profile reads), the one of `read` that both the title with the text before the
    first list, and the title with the text outside the lists, are in: a Spanish ad with a long list of requirements
    in Catalan is Spanish; a Dutch ad after an English company text stays Dutch."""
    title, description = title or "", description or ""
    language = detect_language(f"{title}\n{description}", min_words)
    first_item = _LIST_ITEM_RE.search(description)
    if language is None or language in read or not first_item:
        return language
    before = detect_language(f"{title}\n{description[:first_item.start()]}", min_words)
    outside = detect_language(f"{title}\n{_LIST_ITEM_RE.sub('', description)}", min_words)
    return before if before == outside and before in read else language


def profile_languages(profile: dict) -> list[str]:
    """The profile's `languages` (en, fr, es…): the posting languages it reads. Raises ValueError when
    it lists none, so the run stops."""
    languages = (profile or {}).get("languages") or []
    if not languages:
        raise ValueError(f"Profile '{(profile or {}).get('_name')}' has no languages: add `languages` "
                         f"(en, fr, es…) in config/profiles.yaml")
    return languages


def spoken_languages(profile: dict) -> list[str]:
    """The profile's `spoken_languages` (en, fr, es…): the languages the person works in; absent, its `languages`
    (profile_languages)."""
    return (profile or {}).get("spoken_languages") or profile_languages(profile)


def _plain(text: str) -> str:
    """`text` in lower case with no accents ("Inglés" → "ingles")."""
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(c))


# (language, words): each word, with no accents, names the language in a title or a description.
_NAMES = [
    ("en", "english ingles anglais englisch"),
    ("es", "spanish espanol castellano espagnol spanisch espanhol"),
    ("fr", "french frances francais franzosisch"),
    ("de", "german aleman allemand deutsch alemao alemany"),
    ("ca", "catalan catala katalanisch"),
    ("pt", "portuguese portugues portugais portugiesisch"),
    ("nl", "dutch neerlandes holandes neerlandais niederlandisch nederlands"),
    ("it", "italian italiano italien italienisch"),
    ("zh", "chinese chino chinois mandarin"),
    ("ja", "japanese japones japonais"),
    ("ar", "arabic arabe"),
    ("ru", "russian ruso russe"),
    ("pl", "polaco polonais"),
    ("tr", "turkish turco turc"),
    ("gl", "galician gallego galego"),
    ("eu", "basque euskera vasco euskara"),
]
# (language, words): each word names the language in a description only ("lengua inglesa"); in a title it names a
# company's country ("Administrativo/a para empresa catalana").
_DESCRIPTION_NAMES = [
    ("en", "inglesa"), ("fr", "francesa"), ("de", "alemana"), ("ca", "catalana"), ("pt", "portuguesa"),
    ("nl", "holandesa neerlandesa"), ("it", "italiana"), ("ja", "japonesa"),
]
_TITLE_NAME = {w: lang for lang, words in _NAMES for w in words.split()}
_DESCRIPTION_NAME = {**_TITLE_NAME, **{w: lang for lang, words in _DESCRIPTION_NAMES for w in words.split()}}
# Words that make a language named near them required, or a plus.
_REQUIRED = set("imprescindible obligatorio obligatoria requerido requerida requiere requieren requisito requisitos "
                "necesario necesaria nivel avanzado avanzados avanzadas alto alta altos nativo nativa bilingue "
                "fluido fluida fluidez dominio profesional hablar hables habla hablado hablada idioma idiomas "
                "b1 b2 c1 c2 fluent fluently fluency native required requirement mandatory essential proficient "
                "proficiency level advanced bilingual speak speaks speaking speaker courant obligatoire exige "
                "indispensable maitrise niveau "
                "escrito escritos escrita escritas parlat parlada parlats parlades escrit escrits escrites "
                "nivell nivells".split())
_PLUS = set("valorable valorables valora valorara valoraran valoramos valorado deseable deseado plus ventaja apreciable "
            "opcional preferible preferred preferably bonus advantage advantageous nice optional atout souhaite "
            "apprecie desitjable desitjables avantatge preferiblement".split())
_NEAR = 5                                  # words between a language and the word that makes it required
_NOT = {"no", "not", "sin"}                # "Inglés no imprescindible": not required
_PART_RE = re.compile(r"[\n.;!?•,]+")
_WORD_RE = re.compile(r"[a-z0-9]+")


def _asked_in(text: str, names: dict[str, str], named_is_asked: bool) -> set[str]:
    """The languages a part of a title or of a description (up to a comma or the end of its line) asks for: none
    when the part has a word making them a plus ("Se valorará el nivel de inglés y francés"); else each one it names
    with a word making it required within `_NEAR` words, not after "no" ("Nivel de inglés B2"), or with
    `named_is_asked` (a title) each one it names."""
    words = _WORD_RE.findall(_plain(text))
    if _PLUS & set(words):
        return set()
    required = [j for j, w in enumerate(words) if w in _REQUIRED and (j == 0 or words[j - 1] not in _NOT)]
    return {names[w] for i, w in enumerate(words)
            if w in names and (named_is_asked or any(abs(j - i) <= _NEAR for j in required))}


def asked_languages(title: str | None, description: str | None) -> set[str]:
    """The languages a job asks for: each one its title names ("Recepcionista con inglés"), and each one a line of
    its description names as required ("Inglés imprescindible", "Fluent German required", "català (parlat Superior,
    escrit Superior)"); one named as a plus ("inglés valorable", "German is a plus") is not asked (_asked_in)."""
    asked = set()
    for part in _PART_RE.split(title or ""):
        asked |= _asked_in(part, _TITLE_NAME, True)
    for part in _PART_RE.split(description or ""):
        asked |= _asked_in(part, _DESCRIPTION_NAME, False)
    return asked
