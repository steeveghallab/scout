import pytest

from storage import db
from offer.work_mode import shown_work_mode, work_mode


@pytest.mark.parametrize("title, text, site_says_remote, expected", [
    # full remote from the ad's words
    ("Product Owner", "This is a fully remote position.", False, "remote"),
    ("Remote Product Owner", "", False, "remote"),
    ("Administrativo/a contable 100% teletrabajo", "", False, "remote"),
    ("x", "modalidad 100% teletrabajo.", False, "remote"),
    ("x", "Poste en télétravail complet.", False, "remote"),
    # partial home office: hybrid, even when the site flags the job remote
    ("x", "Télétravail 2 jours / semaine", True, "hybrid"),
    ("x", "Modelo híbrido: 2 días de teletrabajo a la semana", True, "hybrid"),
    ("x", "home office up to 2 days per week", False, "hybrid"),
    # negated phrases say the opposite
    ("x", "No hay jornada intensiva ni teletrabajo.", False, None),
    ("x", "No contemplamos  híbrido ni remoto.", False, None),
    # "remote" in another sense
    ("x", "Remote sensing engineer, on site in Bern.", False, None),
    # "hybrid" as a profile or a technology, not a work mode
    ("x", "un profil hybride de Business Analyst & Scrum Master", False, None),
    ("x", "Hybrid cloud engineer on AWS", False, None),
    ("x", "Organisation du travail hybride", False, "hybrid"),
    ("x", "Télétravail : 2j/semaine", False, "hybrid"),
    ("x", "Hybrides Arbeitsmodell (Telearbeit/Präsenz)", False, "hybrid"),
    ("x", "Ofrecemos trabajo en remoto.", False, None),
    # an ad that names hybrid work is hybrid even when it also names a remote week or a remote option
    ("x", "Hybrid working model (2-3 days working from home per week).\n4 weeks of Flex Work per year, "
          "allowing you to work fully remotely for one full week at a time.", False, "hybrid"),
    ("x", "Modelo de trabajo híbrido adaptado a las necesidades del equipo, con posibilidad de modalidad "
          "100% remoto según la ubicación.", False, "hybrid"),
    # a full-remote phrase ends at a word end: "fully remotely" is not "fully remote"
    ("x", "You can work fully remotely for one full week.", False, None),
    ("x", "Modalidad: 100% remoto", False, "remote"),
    ("x", "Modelo de trabajo 100% remoto", False, "remote"),
    # nothing in the ad: the site's flag decides
    ("x", "", True, "remote"),
    ("x", "", False, None),
])
def test_work_mode(title, text, site_says_remote, expected):
    assert work_mode(title, text, site_says_remote) == expected


@pytest.mark.parametrize("text, expected", [
    ("We offer the freedom to work from home two days a week, and the opportunity to work from anywhere for up "
     "to three weeks a year.", "hybrid"),
    ("2 días de teletrabajo a la semana, con opción de 100% remoto.", "hybrid"),
    ("Télétravail deux jours par semaine. Full remote possible.", "hybrid"),
    ("Zwei Tage pro Woche im Homeoffice, 100% remote möglich.", "hybrid"),
    ("An zwei Tagen pro Woche Homeoffice. Fully remote möglich.", "hybrid"),
    ("Fully remote, with 1 day per month in the office.", "remote"),
    ("This is a fully remote position.", "remote"),
])
def test_days_from_home_a_week_beat_a_full_remote_phrase(text, expected):
    """S17: a number of days from home a week is hybrid, even when the ad also names full remote."""
    assert work_mode("x", text) == expected


def test_fullremote_in_one_word_is_full_remote():
    """S32: "fullremote" written as one word is full remote, as "full remote" is."""
    assert work_mode("x", "You can be based anywhere in France (fullremote possible).") == "remote"


@pytest.mark.parametrize("text, expected", [
    ("Remote Position: No", None),
    ("Remote Position: No\nLocation: Lisbon", None),
    ("Req ID: Remote Position: No Region: Europe Country: Spain", None),
    ("Remote role: None.", None),
    ("Fully remote: False", None),
    ("100% remote: N/A", None),
    ("100% remoto: Ninguno", None),
    ("Télétravail 100% : Non", None),
    ("Full remote: Nein", None),
    ("2 days from home: No", None),
    ("Remote Position: Yes", "remote"),
    ("Remote position: No relocation needed.", "remote"),
    ("Remote position: Non-negotiable", "remote"),
])
def test_a_phrase_followed_by_no_is_negated(text, expected):
    """V40: a phrase followed by a colon and a no-answer that ends its field ("Remote Position: No") is not said."""
    assert work_mode("x", text) == expected


def test_on_site_followed_by_no_is_negated():
    """V40: "On-site: No" in the location is not on-site."""
    assert db.listing_values({"title": "x", "location": "On-site: No", "description": ""})[1] == '["unknown"]'


def test_remoto_in_the_title_is_remote():
    """S35: "Remoto" or "Remota" in the title is remote, as "Remote" is."""
    assert work_mode("Administrador Sistemas | Linux | GCP | Remoto", "") == "remote"
    assert work_mode("Consultor Funcional | Dynamics 365 Business Central I Remota I España", "") == "remote"
    assert work_mode("Auxiliar Administrativo en Remoto H/M", "") == "remote"
    assert work_mode("Administrador Sistemas | Linux", "") is None


@pytest.mark.parametrize("job, expected", [
    ({"title": "PM", "tags": ["hybrid"], "description": "2 days on-site in Madrid."}, '["hybrid"]'),
    ({"title": "PM", "tags": '["hybrid"]', "remote": 1, "description": ""}, '["hybrid"]'),
    ({"title": "PM", "tags": [], "description": "home office up to 2 days per week"}, '["hybrid"]'),
    ({"title": "PM", "remote": True, "description": ""}, '["remote"]'),
    ({"title": "Hybrid cloud engineer", "description": "Hybrid cloud on AWS."}, '["unknown"]'),
    ({"title": "PM", "location": "Madrid", "description": "Trabajo presencial."}, '["onsite"]'),
    ({"title": "PM", "description": "No presencial."}, '["unknown"]'),
    ({"title": "PM", "description": None}, '["unknown"]'),
])
def test_the_jobs_page_shows_one_work_mode_from_the_fetch_rules(job, expected):
    """V37: the jobs page's work mode is the fetch's (hybrid tag, then work_mode), one per job."""
    assert db.listing_values(job)[1] == expected


@pytest.mark.parametrize("text, site_says_remote, expected", [
    # vague remote words alone say nothing
    ("Remote-friendly team.", False, None),
    ("Home office possible.", False, None),
    ("Télétravail possible.", False, None),
    ("Ofrecemos trabajo en remoto.", False, None),
    ("We offer work from home.", False, None),
    ("Remote work options available.", False, None),
    # a split of office and home days is hybrid
    ("2 days in office, 3 from home.", False, "hybrid"),
    ("2 days a week home office, 3 in our office.", False, "hybrid"),
    ("Ofrece 2 días de teletrabajo.", False, "hybrid"),
    ("Télétravail 2 jours / semaine", False, "hybrid"),
    ("60% remote", False, "hybrid"),
    ("We offer remote work flexibility, with the ability to work onsite twice per week.", False, "hybrid"),
    ("2 días presencial en Madrid.", False, "hybrid"),
    # a long leave next to a home word is no split
    ("25 days of holiday, home office budget.", False, None),
    # the site's remote flag reads as remote when the words say nothing clear
    ("Home office possible.", True, "remote"),
])
def test_vague_remote_words_alone_are_not_clear(text, site_says_remote, expected):
    """V37.2: vague remote words alone are no work mode; the jobs page shows them as unknown ("Not clear")."""
    assert work_mode("x", text, site_says_remote) == expected
    shown = db.listing_values({"title": "x", "remote": site_says_remote, "description": text})[1]
    assert shown == f'["{expected or "unknown"}"]'


@pytest.mark.parametrize("job, expected", [
    ({"title": "x", "remote": True, "tags": ["loose_remote"], "description": "Join our team."}, '["unknown"]'),
    ({"title": "x", "remote": True, "tags": ["loose_remote"], "description": "Fully remote role."}, '["remote"]'),
    ({"title": "x", "remote": True, "tags": ["loose_remote"], "description": "Empleo presencial."}, '["onsite"]'),
    ({"title": "x", "remote": True, "tags": [], "description": "Join our team."}, '["remote"]'),
])
def test_a_loose_remote_flag_alone_is_not_clear(job, expected):
    """V37.3: a job whose site's remote flag is loose (tag "loose_remote") is not remote from that flag alone."""
    assert db.listing_values(job)[1] == expected


@pytest.mark.parametrize("description, expected", [
    ("Regularly meet on-site with customers to develop relationships.", '["unknown"]'),
    ("Serve as the crisis team's on-site contact.", '["unknown"]'),
    ("Engage government customers, onsite and remotely, with tailored demos.", '["unknown"]'),
    ("Manage events onsite, including logistics.", '["unknown"]'),
    ("This is an on-site role in Madrid.", '["onsite"]'),
    ("You will work on-site in our Madrid office.", '["onsite"]'),
    ("Fully onsite position.", '["onsite"]'),
    ("This role is in-office only.", '["onsite"]'),
    ("Trabajo presencial.", '["onsite"]'),
])
def test_on_site_counts_only_about_the_jobs_own_work(description, expected):
    """V37.5: "on-site", "onsite" and "in-office" are an on-site job only about the job's own work, not about a
    customer visit or an event."""
    assert db.listing_values({"title": "x", "description": description})[1] == expected


@pytest.mark.parametrize("text, expected", [
    # "hybrid" about something else than how the job is done: the site's remote flag decides
    ("Experience designing hybrid bot architectures.", "remote"),
    ("This is a hybrid role that combines mostly data engineering skills.", "remote"),
    ("This is a hybrid role: part architect and builder, part advisor.", "remote"),
    ("Mobile games of every type (hypercasual, hybrid, 100% IAP).", "remote"),
    ("Understanding of Agile, Waterfall and hybrid delivery approaches.", "remote"),
    ("Experiencia en arquitecturas híbridas o multi-cloud.", "remote"),
    # a hybrid place next to a remote place, hybrid and remote both offered
    ("Location: London (Hybrid) or Spain (Remote)", "remote"),
    ("London (Hybrid)\nUK, Remote", "remote"),
    ("- Work flexibility: hybrid and remote work policies", "remote"),
    # hybrid as a way of working
    ("Hybrid model: 3 days per week onsite", "hybrid"),
    ("This is a hybrid role, requiring a mix of remote work and in-office presence.", "hybrid"),
    ("This will be a hybrid role based in London.", "hybrid"),
    ("We offer a hybrid and flexible work environment.", "hybrid"),
    ("Barnsley - Hybrid up to 45,000", "hybrid"),
    ("Location: Barcelona (Hybrid)", "hybrid"),
    ("Permanent contract with the choice of hybrid or full remote within Germany.", "hybrid"),
    ("Hybrid / remote working options.", "hybrid"),
    ("Hybrid, 2 days per week in the office.", "hybrid"),
    ("#LI-Hybrid", "hybrid"),
    ("#Valencia #TrabajoHíbrido #TechJobs", "hybrid"),
    ("Modalidad: Híbrida", "hybrid"),
    ("Modalidad de trabajo flexible híbrido o remoto.", "hybrid"),
    ("Trabajo híbrido en Barcelona.", "hybrid"),
    ("Nous travaillons en mode hybride.", "hybrid"),
    ("Du arbeitest hybrid mit einem festen Team.", "hybrid"),
])
def test_hybrid_counts_only_as_a_way_of_working(text, expected):
    """S34: "hybrid" makes a job hybrid only about how the job is done, not about a technology, a profile or a
    product; a hybrid place next to a remote place, or hybrid and remote both offered, is no hybrid job."""
    assert work_mode("x", text, site_says_remote=True) == expected


@pytest.mark.parametrize("title, text, expected", [
    ("Growth-Focused AI Solutions Product Owner (Remote)",
     "This is a hybrid role, requiring a mix of remote work and in-office presence.", "hybrid"),
    ("Remote Product Owner", "Hybrid working model (2-3 days working from home per week).", "hybrid"),
    ("Product Owner - Remote or Hybrid", "", "hybrid"),
    ("Remote Product Owner", "2 days in the office, 3 from home.", "hybrid"),
    ("100% Remote Product Owner", "2 days in the office, 3 from home.", "hybrid"),
    ("Remote Product Owner", "Fully remote, with 1 day per month in the office.", "remote"),
    ("Remote Product Owner", "Join our product team.", "remote"),
    ("Senior Cisco Network Engineer | 100% Remote", "Join our network team.", "remote"),
    ("Project Lead | 50% Remote", "Join our team.", "hybrid"),
])
def test_hybrid_in_the_description_wins_over_remote_in_the_title(title, text, expected):
    """V41: hybrid work or a split of office and home days in the ad wins over "remote" in the title; a full-remote
    phrase in the ad wins over a split."""
    assert work_mode(title, text) == expected
    shown = db.listing_values({"title": title, "remote": expected == "remote", "description": text})[1]
    assert shown == f'["{expected}"]'


CLIENT_SITE_AD = "This position is located at our client site five days a week in Pittsburgh."


@pytest.mark.parametrize("title, text", [
    ("Technical Project Manager", CLIENT_SITE_AD),
    ("Remote Project Manager", CLIENT_SITE_AD),
    # English
    ("x", "You will be in our Barcelona office Monday to Friday."),
    ("x", "Location: Charlotte, on site at the Customer location, 5 days a week."),
    ("x", "This is a fully on-site role."),
    ("x", "Full-time office-based position."),
    ("x", "The job is 100% onsite."),
    # Spanish
    ("x", "Trabajo de lunes a viernes en nuestras oficinas."),
    ("x", "Cinco días a la semana en las instalaciones del cliente."),
    ("x", "Modalidad 100 % presencial."),
    # French
    ("x", "Présence au bureau cinq jours par semaine."),
    ("x", "Du lundi au vendredi chez le client."),
    ("x", "Poste 100 % en présentiel."),
    # German
    ("x", "Du arbeitest an fünf Tagen pro Woche im Büro."),
    ("x", "Montag bis Freitag beim Kunden."),
    ("x", "Die Stelle ist 100 % vor Ort."),
    # full remote said of the company, not of the job
    ("x", "On site at the Customer location, 5 days a week. You work effectively in a fully remote organization."),
    ("x", "In the office five days a week. We operate in a fully remote and largely asynchronous environment."),
])
def test_a_job_at_a_set_place_all_week_is_on_site(title, text):
    """P641: a job done at a set place every working day is on-site, whatever the site's remote flag, a title saying
    remote, or a company said to be fully remote."""
    assert work_mode(title, text) == "onsite"
    assert work_mode(title, text, site_says_remote=True) == "onsite"
    assert db.listing_values({"title": title, "remote": True, "description": text})[1] == '["onsite"]'


@pytest.mark.parametrize("text, expected", [
    ("Hybrid model. In the office five days a week when a project starts.", "hybrid"),
    ("Fully on-site, with 1 day from home.", "hybrid"),
    ("This is a fully remote position. Our support team is in the office Monday to Friday.", "remote"),
    ("Come to the office five days a week, or work fully remote.", "remote"),
    ("In the office five days a week or from home, as you prefer.", "remote"),
    ("Remote or fully on-site, as you prefer.", "remote"),
    ("In the office five days a week for the first three months.", "remote"),
    ("Fully on-site during onboarding.", "remote"),
    ("Los primeros tres meses, 100% presencial.", "remote"),
    ("Not fully on-site.", "remote"),
    ("Horario de lunes a viernes. Manejo del paquete Office.", "remote"),
    ("We are a fully remote company.", "remote"),
])
def test_a_set_place_all_week_does_not_count(text, expected):
    """P641: it does not count when the ad says hybrid or full remote, as a choice, for a limited time, negated, or
    when the week is only a schedule: here the site's remote flag, or the ad's other words, decide."""
    assert work_mode("x", text, site_says_remote=True) == expected


@pytest.mark.parametrize("title, text, expected", [
    # on-site, over the site's remote flag
    ("Administrativo/a", "Ubicación del trabajo: Empleo presencial", "onsite"),
    ("x", "Modalidad: PRESENCIAL", "onsite"),
    ("x", "**Modalidad de trabajo:** presencial", "onsite"),
    ("x", "Puesto presencial en Lleida.", "onsite"),
    ("x", "Trabajo presencial en Palma, sin posibilidad de teletrabajo.", "onsite"),
    ("x", "Jornada completa, sin modalidad de teletrabajo.", "onsite"),
    # the title or the ad says the job is remote
    ("Gestor/a de Solicitudes – Remoto", "Empleo presencial", "remote"),
    ("Auxiliar – Teletrabajo", "Empleo presencial", "remote"),
    ("x", "Modalidad completamente remota.\nEmpleo presencial", "remote"),
    ("x", "Se trabaja íntegramente en régimen de teletrabajo.\nEmpleo presencial", "remote"),
    ("x", "Ubicación del trabajo: Empleo remoto", "remote"),
    # hybrid wins over both
    ("x", "Modelo híbrido.\nEmpleo remoto", "hybrid"),
    ("x", "2 días de teletrabajo a la semana.\nEmpleo remoto", "hybrid"),
    ("x", "Modelo híbrido.\nEmpleo presencial", "hybrid"),
    # telework the title offers only in part, or refuses, is no remote job
    ("Auxiliar (teletrabajo parcial)", "Empleo presencial", "onsite"),
    ("Auxiliar, posibilidad de teletrabajo", "Empleo presencial", "onsite"),
    ("Auxiliar, sin teletrabajo", "Empleo presencial", "onsite"),
])
def test_the_spanish_words_for_on_site_and_remote_work_are_read(title, text, expected):
    """P660: they win over the site's remote flag, and the jobs page shows the same work mode."""
    assert work_mode(title, text, site_says_remote=True) == expected
    assert db.listing_values({"title": title, "remote": True, "description": text})[1] == f'["{expected}"]'


@pytest.mark.parametrize("text", [
    "Combinamos trabajo presencial y remoto.",
    "Trabajo presencial o teletrabajo, a elegir.",
    "Trabajo presencial durante los primeros meses.",
    "No se requiere asistencia presencial habitual.",
])
def test_on_site_words_that_do_not_set_the_job_on_site(text):
    """P660: offered with remote work, for a limited time or not required: the site's flag decides."""
    assert work_mode("x", text, site_says_remote=True) == "remote"
    assert work_mode("x", text) is None


def test_an_attendance_not_required_is_not_shown_on_site():
    text = "No se requiere asistencia presencial habitual."
    assert db.listing_values({"title": "x", "remote": False, "description": text})[1] == '["unknown"]'


@pytest.mark.parametrize("offer", ["Modalidad de trabajo remoto.", "Residencia en Valencia trabajo en remoto"])
def test_an_ad_that_says_both_remote_and_on_site_is_not_clear(offer):
    """P660: the site's remote flag decides the fetch; the jobs page shows no work mode, whatever the flag."""
    text = f"Ofrecemos:\n* {offer}\n\nUbicación del trabajo: Empleo presencial"
    assert work_mode("x", text, site_says_remote=True) == "remote"
    assert work_mode("x", text) is None
    for flag in (True, False):
        assert db.listing_values({"title": "x", "remote": flag, "description": text})[1] == '["unknown"]'


def test_remote_work_an_ad_refuses_leaves_the_job_on_site():
    assert work_mode("x", "Sin trabajo en remoto.\nEmpleo presencial", site_says_remote=True) == "onsite"


def test_bold_marks_in_an_ad_do_not_hide_its_work_mode():
    """S77: an ad's Markdown bold ("**") is not part of its words."""
    assert work_mode("Técnico", "* Modelo de trabajo **híbrido.**\n\nEn Grupo Veolia") == "hybrid"
    assert work_mode("Técnico", "Ubicación del trabajo: **Empleo** presencial") == "onsite"
    assert work_mode("Técnico", "**Remote Position:** No\nRegion: Europe") is None
    assert shown_work_mode("Técnico", "Barcelona", "This is an **on-site** role", False, []) == "onsite"


@pytest.mark.parametrize("text, expected", [
    ("Posibilidad de teletrabajo en un 50%", "hybrid"),
    ("50% de teletrabajo", "hybrid"),
    ("40-60 % teletrabajo", "hybrid"),
    ("Teletrabajo al 50%", "hybrid"),
    ("Teletrabajo (50%)", "hybrid"),
    ("Teletrabajo de hasta el 40 %", "hybrid"),
    ("Modalidad 100% teletrabajo", "remote"),
    ("Teletrabajo al 100%", "remote"),
    ("Teletrabajo en un 100%", None),
    ("0% teletrabajo", None),
    ("Teletrabajo y 50% de descuento en el gimnasio", None),
    ("Sin teletrabajo. 50% de descuento", None),
    ("No hay 50% de teletrabajo", None),
])
def test_a_share_of_teletrabajo_under_100_is_hybrid(text, expected):
    """S79: a share under 100% next to "teletrabajo", before or after it, is hybrid."""
    assert work_mode("x", text) == expected


@pytest.mark.parametrize("job, expected", [
    ({"source": "manfred", "remote": 1}, "remote"),
    ({"source": "manfred, indeed_es", "remote": 1}, "remote"),
    ({"source": "weworkremotely", "remote": 1}, "remote"),
    # not set remote by the site, or loosely: the ad's words
    ({"source": "manfred", "remote": 0}, "hybrid"),
    ({"source": "manfred", "remote": 1, "tags": ["loose_remote"]}, "hybrid"),
    # the site's own hybrid
    ({"source": "tecnoempleo", "remote": 0, "tags": ["hybrid"]}, "hybrid"),
    # the ad's words come first, and ashby's Remote is also on hybrid jobs (P531)
    ({"source": "indeed_es", "remote": 1}, "hybrid"),
    ({"source": "ashby", "remote": 1}, "hybrid"),
    # hellowork saves "Télétravail partiel" as remote
    ({"source": "hellowork", "remote": 1}, "hybrid"),
    # a set place all week wins over the site's setting
    ({"source": "manfred", "remote": 1, "description": "You work at our client site five days a week."}, "onsite"),
])
def test_the_jobs_page_shows_the_work_mode_the_site_sets(job, expected):
    """S80: a site's remote setting that comes before the ad's words is the work mode shown."""
    ad = "¡Trabaja desde cualquier parte de España! ¿Quieres un modelo híbrido?"
    assert db.listing_values({"title": "Big Data Architect", "description": ad, **job})[1] == f'["{expected}"]'
