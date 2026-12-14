"""scripts/make_town_list.py — the website's town list: the towns over 1,000 people, the regions and the countries."""

import gzip
import importlib.util
import sqlite3
from pathlib import Path

spec = importlib.util.spec_from_file_location("make_town_list",
                                              Path(__file__).parent.parent / "scripts/make_town_list.py")
mtl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mtl)


def _place_data(folder: Path) -> Path:
    db = folder / "places.sqlite"
    con = sqlite3.connect(db)
    con.executescript("""
        CREATE TABLE place (gid INTEGER, name TEXT, lat REAL, lon REAL, cc TEXT, admin1 TEXT, big INTEGER, pop INTEGER);
        CREATE TABLE region (name TEXT, cc TEXT, admin1 TEXT, pop INTEGER);
        CREATE TABLE country (name TEXT, cc TEXT, pop INTEGER);
    """)
    con.executemany("INSERT INTO place VALUES (?, ?, ?, ?, ?, ?, ?, ?)", [
        (1, "barcelona", 41.38879, 2.15899, "ES", "56", 1, 1686208),
        (1, "barcelona", 41.38879, 2.15899, "ES", "56", 1, 1686208),   # the same name twice: once in the list
        (1, "barna", 41.38879, 2.15899, "ES", "56", 1, 1686208),
        (2, "girona", 41.98311, 2.82493, "ES", "56", 1, 103369),
        (3, "vilanoveta", 41.2, 1.7, "ES", "56", 1, 999),              # under 1,000 people
        (4, "mas pere", 41.3, 1.8, "ES", "56", 0, 5000),               # neither people nor a seat
    ])
    con.executemany("INSERT INTO region VALUES (?, ?, ?, ?)", [
        ("catalonia", "ES", "56", 8012231), ("catalunya", "ES", "56", 8012231)])
    con.executemany("INSERT INTO country VALUES (?, ?, ?)", [
        ("spain", "ES", 49355143), ("espana", "ES", 49355143), ("es", "ES", 49355143)])
    con.commit()
    con.close()
    (folder / "admin1CodesASCII.txt").write_text("ES.56\tCataluña\tCatalonia\t3336901\n", encoding="utf-8")
    (folder / "countryInfo.txt").write_text(
        "#ISO\tISO3\n" + "\t".join(["ES", "ESP", "724", "SP", "Spain", "Madrid", "504782", "49355143", "EU"]) + "\n",
        encoding="utf-8")
    return db


def test_the_list_holds_the_towns_over_1000_people_the_regions_and_the_countries(tmp_path):
    out = tmp_path / "towns.tsv.gz"
    mtl.write_town_list(_place_data(tmp_path), out, 1000)
    lines = gzip.decompress(out.read_bytes()).decode("utf-8").splitlines()
    assert lines == sorted(lines)
    assert set(lines) == {
        "C\tes\tES", "C\tespana\tES", "C\tspain\tES",
        "CN\tES\tSpain",
        "R\tcatalonia\tES\t56", "R\tcatalunya\tES\t56",
        "RN\tES\t56\tCatalonia",
        "T\tbarcelona\tES\t56\t1686208\t41.389\t2.159",
        "T\tbarna\tES\t56\t1686208\t41.389\t2.159",
        "T\tgirona\tES\t56\t103369\t41.983\t2.825",
    }
    assert len(lines) == len(set(lines))
