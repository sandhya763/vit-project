import pymupdf
import pytest

from experiments import attacks as A
from sealedpaper_fingerprinting import models as m
from sealedpaper_fingerprinting.service import Conflict, FingerprintService
from sealedpaper_fingerprinting.tokens import make_token, sha256_hex
from sealedpaper_fingerprinting.validation import InvalidPDF
from sealedpaper_fingerprinting.watermark import WatermarkConfig, apply_watermark

from .conftest import SECRET, target


def check(service, data):
    return service.verify(data, "inv").report


def test_unique_generation_and_assignment(service, db):
    records = [service.generate(actor="admin", **target(f"C-{i}")) for i in range(30)]
    assert len({r.fingerprint_code for r in records}) == 30
    assert len({r.tracking_code for r in records}) == 30
    assert [r.centre_id for r in records] == [f"C-{i}" for i in range(30)]
    assert db.query(m.FingerprintAssignment).count() == 30
    with pytest.raises(Conflict):
        service.generate(actor="admin", **target("C-0"))


def test_copies_differ_hashes_stored_original_preserved(service, two_copies, original, db):
    before = bytes(original)
    (_, a, ha), (_, b, hb) = two_copies.values()
    assert a != b and original == before
    assert ha.output_sha256 == sha256_hex(a) != hb.output_sha256
    assert (service.storage.originals / f"{sha256_hex(original)}.pdf").read_bytes() == original
    assert len(list(service.storage.copies.iterdir())) == 2
    assert db.query(m.DocumentHash).count() == 2


def test_watermarks_on_every_page_without_leaking_centre(two_copies, original):
    record, data, _ = two_copies["C-1"]
    with pymupdf.open(stream=data) as doc, pymupdf.open(stream=original) as src:
        assert doc.page_count == src.page_count == 3
        for page, source in zip(doc, src):
            text = page.get_text()
            assert record.tracking_code in text and "SPFP1." in text
            assert "C-1" not in text
            for line in source.get_text().splitlines():
                assert line in text
            assert len(page.get_xobjects()) >= 1  # forensic pattern
        assert record.tracking_code in doc.metadata["subject"]
        assert "C-1" not in str(doc.metadata)


def test_configuration_placement_and_centre_opt_in(original):
    for placement in ("header", "left_margin", "right_margin", "diagonal"):
        cfg = WatermarkConfig(placement=placement, show_centre_id=True, visible_opacity=0.3)
        data, _, _ = apply_watermark(original, secret=SECRET, code="ab" * 8,
                                     tracking_code="SP-AAAAA-BBBBB", config=cfg, centre_id="C-SHOWN")
        with pymupdf.open(stream=data) as doc:
            assert "C-SHOWN" in doc[0].get_text()
    with pytest.raises(ValueError):
        WatermarkConfig(forensic_opacity=0.9)


def test_exact_copy_identifies_correct_centre(service, two_copies, db):
    for centre, (record, data, _) in two_copies.items():
        report = check(service, data)
        assert (report["outcome"], report["centre_id"], report["fingerprint_id"]) == (
            "attributed", centre, record.fingerprint_id)
        assert report["evidence_quality"] == "exact_copy" and report["confidence_score"] == 0.99
        assert report["integrity"]["status"] == "unmodified"
    assert db.query(m.DetectionEvent).count() > 0


@pytest.mark.parametrize("attack", [
    A.compress, A.strip_metadata, lambda d: A.select_pages(d, [2]),
    lambda d: A.select_pages(d, [2, 0, 1]), lambda d: A.crop_box(d, 0.08),
    lambda d: A.raster_crop(d, 0.08), lambda d: A.rasterise(d, 100, 60),
    lambda d: A.print_scan(d, "moderate"),
], ids=["compress", "no_metadata", "extract", "reorder", "cropbox", "raster_crop", "image", "sim_print_scan"])
def test_survives_modification(service, two_copies, attack):
    report = check(service, attack(two_copies["C-2"][1]))
    assert report["outcome"] == "attributed" and report["centre_id"] == "C-2"
    assert "forensic_dot_pattern" in report["detection_method"]


@pytest.mark.parametrize("attack", [A.rotate_90, A.photo_perspective, lambda d: A.raster_crop(d, 0.22)],
                         ids=["rotate90", "photo", "heavy_crop"])
def test_unsupported_modifications_are_inconclusive(service, two_copies, attack):
    report = check(service, attack(two_copies["C-2"][1]))
    assert report["outcome"] == "inconclusive"
    assert report["centre_id"] is None and report["confidence_score"] == 0


def test_unmarked_and_unregistered_are_not_attributed(service, two_copies, original):
    assert check(service, original)["centre_id"] is None
    foreign, _, _ = apply_watermark(original, secret=SECRET, code="cd" * 8,
                                    tracking_code="SP-ZZZZZ-ZZZZZ", config=WatermarkConfig())
    report = check(service, foreign)
    assert report["outcome"] == "unknown_fingerprint" and report["centre_id"] is None
    assert check(service, A.rasterise(foreign))["outcome"] == "inconclusive"


def test_forged_token_is_rejected(service, two_copies, original):
    code = two_copies["C-1"][0].fingerprint_code
    forged = make_token(b"attacker" * 6, code)
    with pymupdf.open(stream=original) as doc:
        doc[0].insert_text((40, 400), forged, render_mode=3, fontsize=4)
        data = doc.tobytes()
    report = check(service, data)
    assert report["centre_id"] is None
    assert any("invalid authentication" in o for o in report["integrity"]["observations"])


def test_transplanted_token_and_splice_give_conflict(service, two_copies):
    (ra, a, _), (_, b, _) = two_copies.values()
    with pymupdf.open(stream=b) as doc:
        doc[0].insert_text((40, 300), make_token(SECRET, ra.fingerprint_code), render_mode=3, fontsize=4)
        transplanted = doc.tobytes()
    with pymupdf.open(stream=a) as da, pymupdf.open(stream=b) as dbb:
        out = pymupdf.open()
        out.insert_pdf(da, to_page=0)
        out.insert_pdf(dbb, from_page=1)
        spliced = out.tobytes()
    for data in (transplanted, spliced):
        report = check(service, data)
        assert report["outcome"] == "conflict" and report["centre_id"] is None


def test_tampered_content_is_flagged(service, two_copies):
    with pymupdf.open(stream=two_copies["C-1"][1]) as doc:
        doc[0].insert_text((100, 400), "altered question", fontsize=12)
        data = doc.tobytes()
    report = check(service, data)
    assert report["centre_id"] == "C-1" and report["integrity"]["status"] == "modified"


def test_tracking_code_alone_is_only_a_weak_lead(service, two_copies):
    record = two_copies["C-1"][0]
    doc = pymupdf.open()
    doc.new_page().insert_text((50, 50), record.tracking_code)
    report = check(service, doc.tobytes())
    assert report["outcome"] == "weak_lead" and report["confidence_score"] == 0.35


def _encrypted():
    doc = pymupdf.open()
    doc.new_page()
    return doc.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="u", owner_pw="o")


@pytest.mark.parametrize("data", [b"", b"hello", b"%PDF-1.7\ngarbage", _encrypted()],
                         ids=["empty", "text", "corrupt", "encrypted"])
def test_invalid_pdfs_rejected(service, data):
    with pytest.raises(InvalidPDF):
        service.verify(data, "inv")


def test_already_fingerprinted_input_rejected(service, two_copies):
    with pytest.raises(InvalidPDF):
        service.distribute(two_copies["C-1"][1], actor="admin", **target("C-3"))


def test_encrypt_runs_after_fingerprinting(service, original):
    seen = []

    def fake_encrypt(data, centre_id):  # spy standing in for the host's encryption service
        seen.append((data, centre_id))
        return "ciphertext-ref"

    record, ref, hashes = service.fingerprint_then_encrypt(original, encrypt=fake_encrypt,
                                                           actor="admin", **target("C-9"))
    assert ref == "ciphertext-ref" and seen[0][1] == "C-9"
    assert sha256_hex(seen[0][0]) == hashes.output_sha256
    assert record.tracking_code in pymupdf.open(stream=seen[0][0])[0].get_text()


def test_audit_log(service, db, two_copies):
    events = {e.event_type for e in db.query(m.AuditEvent)}
    assert {"fingerprint_created", "fingerprint_applied"} <= events


def test_weak_secret_rejected(tmp_path):
    from sealedpaper_fingerprinting.config import Settings
    with pytest.raises(ValueError):
        Settings(secret=b"short", storage_dir=tmp_path)
