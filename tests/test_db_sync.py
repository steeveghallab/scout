import sqlite3

import db


def make_db(path, rows):
    if path.exists():
        path.unlink()
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE t (x TEXT)")
    conn.executemany("INSERT INTO t VALUES (?)", [(r,) for r in rows])
    conn.commit()
    conn.close()


def paths(tmp_path):
    return tmp_path / "scout.db", tmp_path / "dump.sql", tmp_path / "scout.db.sync"


def status(tmp_path):
    d, dump, sync = paths(tmp_path)
    return db.sync_status(d, dump, sync)


def dump_now(tmp_path):
    """What db_dump.py does: write the dump and record it as this laptop's base."""
    d, dump, sync = paths(tmp_path)
    text = db.dump_text(d)
    dump.write_text(text, encoding="utf-8")
    db.write_sync_base(db.text_hash(text), sync)
    return text


def test_no_db(tmp_path):
    assert status(tmp_path) == "no_db"


def test_no_dump(tmp_path):
    make_db(paths(tmp_path)[0], ["a"])
    assert status(tmp_path) == "no_dump"


def test_in_sync_after_dump(tmp_path):
    make_db(paths(tmp_path)[0], ["a"])
    dump_now(tmp_path)
    assert status(tmp_path) == "in_sync"


def test_line_endings_from_git_do_not_matter(tmp_path):
    d, dump, _ = paths(tmp_path)
    make_db(d, ["a"])
    dump.write_bytes(db.dump_text(d).replace("\n", "\r\n").encode("utf-8"))
    assert status(tmp_path) == "in_sync"


def test_local_changes(tmp_path):
    d = paths(tmp_path)[0]
    make_db(d, ["a"])
    dump_now(tmp_path)
    make_db(d, ["a", "b"])  # this laptop added data
    assert status(tmp_path) == "local_changes"


def test_remote_newer(tmp_path):
    d, dump, _ = paths(tmp_path)
    make_db(d, ["a"])
    dump_now(tmp_path)
    other = tmp_path / "other.db"
    make_db(other, ["a", "z"])  # the other laptop's newer state arrives via git pull
    dump.write_text(db.dump_text(other), encoding="utf-8")
    assert status(tmp_path) == "remote_newer"


def test_conflict(tmp_path):
    d, dump, _ = paths(tmp_path)
    make_db(d, ["a"])
    dump_now(tmp_path)
    other = tmp_path / "other.db"
    make_db(other, ["a", "z"])
    dump.write_text(db.dump_text(other), encoding="utf-8")
    make_db(d, ["a", "b"])
    assert status(tmp_path) == "conflict"


def test_unknown_without_sync_record(tmp_path):
    d, dump, _ = paths(tmp_path)
    make_db(d, ["a"])
    other = tmp_path / "other.db"
    make_db(other, ["z"])
    dump.write_text(db.dump_text(other), encoding="utf-8")
    assert status(tmp_path) == "unknown"
