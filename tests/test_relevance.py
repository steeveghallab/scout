import sqlite3

import db
from relevance import DESCRIPTION_WEIGHT, TITLE_WEIGHT, build_rules, is_excluded, score_job

KEYWORDS = ["Product Ops", "Product Operations", "Scrum Master", "Senior Scrum Master",
            "Continuous Improvement", "Jira", "SAFe", "RTE", "Release Train Engineer"]
RELEVANCE = {
    "synonyms": {
        "Product Ops": "Product Operations",
        "Senior Scrum Master": "Scrum Master",
        "RTE": "Release Train Engineer",
        "Scaled Agile": "SAFe",
    },
    "extra_terms": {"Mejora continua": "Continuous Improvement", "Atlassian": "Atlassian"},
    "case_sensitive": ["SAFe", "RTE"],
    "exclude": ["Retail", "Intern"],
}
RULES = build_rules(KEYWORDS, RELEVANCE)


def test_title_scores_more_than_description():
    assert score_job("Scrum Master", "", RULES) == (TITLE_WEIGHT, ["Scrum Master"])
    assert score_job("Team Lead", "you will be our scrum master", RULES) == (
        DESCRIPTION_WEIGHT, ["Scrum Master"])


def test_keyword_in_title_and_description_counts_once():
    assert score_job("Scrum Master", "Scrum Master wanted", RULES) == (TITLE_WEIGHT, ["Scrum Master"])


def test_distinct_keywords_add_up():
    score, matched = score_job("Scrum Master", "We use Jira daily", RULES)
    assert score == TITLE_WEIGHT + DESCRIPTION_WEIGHT
    assert matched == ["Scrum Master", "Jira"]


def test_synonym_counts_as_its_keyword_once():
    assert score_job("Product Ops Lead", "Product Operations team", RULES) == (
        TITLE_WEIGHT, ["Product Operations"])
    assert score_job("Senior Scrum Master", "", RULES) == (TITLE_WEIGHT, ["Scrum Master"])
    assert score_job("Release Train Engineer (RTE)", "", RULES) == (
        TITLE_WEIGHT, ["Release Train Engineer"])
    assert score_job("Coach", "Scaled Agile Framework", RULES) == (DESCRIPTION_WEIGHT, ["SAFe"])


def test_extra_terms():
    assert score_job("Técnico", "Mejora continua de procesos", RULES) == (
        DESCRIPTION_WEIGHT, ["Continuous Improvement"])
    assert score_job("Atlassian Lead", "", RULES) == (TITLE_WEIGHT, ["Atlassian"])


def test_extra_terms_as_plain_list():
    rules = build_rules(["Jira"], {"extra_terms": ["Atlassian"]})
    assert score_job("Atlassian Lead", "", rules) == (TITLE_WEIGHT, ["Atlassian"])


def test_accents_are_ignored():
    rules = build_rules(["Amélioration continue", "Diseño"])
    assert score_job("Responsable amelioration continue", "", rules)[0] == TITLE_WEIGHT
    assert score_job("Disenador", "diseño web", rules) == (DESCRIPTION_WEIGHT, ["Diseño"])
    assert score_job("Tecnico", "MEJORA CONTINUA", RULES)[1] == ["Continuous Improvement"]


def test_case_is_ignored_except_case_sensitive_terms():
    assert score_job("SCRUM MASTER", "", RULES)[0] == TITLE_WEIGHT
    assert score_job("Engineer", "a safe place to work", RULES) == (0, [])
    assert score_job("Engineer", "certified in SAFe", RULES) == (DESCRIPTION_WEIGHT, ["SAFe"])
    assert score_job("Rte manager", "", RULES) == (0, [])


def test_word_boundaries():
    assert score_job("Shortest path engineer", "", RULES) == (0, [])
    assert score_job("Jiraiya fan", "", RULES) == (0, [])
    assert score_job("Jira-admin", "", RULES) == (TITLE_WEIGHT, ["Jira"])


def test_exclude_word_in_title_scores_zero():
    assert score_job("Retail Scrum Master", "Jira", RULES) == (0, [])
    assert is_excluded("Retail Scrum Master", RULES)
    # word boundary: "International" is not "Intern"
    assert not is_excluded("International Scrum Master", RULES)
    # exclude words apply to the title only
    assert score_job("Scrum Master", "retail clients", RULES)[0] == TITLE_WEIGHT


def test_no_relevance_block():
    rules = build_rules(["Jira"])
    assert score_job("Jira Admin", None, rules) == (TITLE_WEIGHT, ["Jira"])
    assert score_job(None, None, rules) == (0, [])


def test_init_schema_adds_relevance_columns_to_old_database(tmp_path):
    conn = sqlite3.connect(tmp_path / "old.db")
    conn.execute("CREATE TABLE jobs (id INTEGER PRIMARY KEY, dedup_hash TEXT)")
    db.init_schema(conn)
    db.init_schema(conn)  # second call must not fail
    columns = [row[1] for row in conn.execute("PRAGMA table_info(jobs)")]
    assert "relevance_score" in columns and "matched_keywords" in columns
    conn.close()
