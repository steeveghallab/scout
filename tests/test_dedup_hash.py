import hashlib

from discovery.base import BaseSource


def test_dedup_hash_is_sha256_of_normalized_title_and_key(source):
    result = source.compute_dedup_hash("Software Engineer", "acme.com")
    expected = hashlib.sha256(
        f"{BaseSource._norm('Software Engineer')}|{BaseSource._norm('acme.com')}".encode()
    ).hexdigest()
    assert result == expected


def test_dedup_hash_stable_across_case_and_whitespace(source):
    a = source.compute_dedup_hash("Software Engineer", "acme.com")
    b = source.compute_dedup_hash("  software   engineer  ", "ACME.COM")
    assert a == b


def test_dedup_hash_differs_by_company_key(source):
    a = source.compute_dedup_hash("Software Engineer", "acme.com")
    b = source.compute_dedup_hash("Software Engineer", "other.com")
    assert a != b


def test_dedup_hash_appends_source_and_external_id_when_given(source):
    without_id = source.compute_dedup_hash("Software Engineer", "acme.com")
    with_id = source.compute_dedup_hash("Software Engineer", "acme.com", external_id="123")
    assert with_id != without_id
    assert with_id == hashlib.sha256(
        f"{BaseSource._norm('Software Engineer')}|{BaseSource._norm('acme.com')}|dummy:123".encode()
    ).hexdigest()


def test_dedup_hash_no_external_id_falls_back_to_title_and_key_only(source):
    a = source.compute_dedup_hash("Software Engineer", "acme.com", external_id="")
    b = source.compute_dedup_hash("Software Engineer", "acme.com")
    assert a == b
