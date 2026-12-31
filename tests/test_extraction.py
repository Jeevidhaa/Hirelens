import pymupdf as fitz
from datetime import date

from services import demo, extraction


def _docs(n=6, seed=11):
    return demo.make_documents(n, seed=seed, today=date(2026, 11, 4))


def test_all_three_formats_round_trip_the_name_and_email():
    for fname, data, truth, _ in _docs(9):
        ex = extraction.extract(fname, data)
        assert ex.status == "complete", (fname, ex.error)
        assert truth.email in ex.text
        assert truth.name.lower() in ex.text.lower()


def test_pdf_is_read_with_a_pdf_library_not_decoded_as_utf8():
    fname, data, truth, _ = next(d for d in _docs(6) if d[0].endswith(".pdf"))
    assert data[:4] == b"%PDF"
    ex = extraction.extract(fname, data)
    assert ex.page_count and ex.page_count >= 1
    assert "\x00" not in ex.text and "endobj" not in ex.text
    assert truth.email in ex.text


def test_image_only_pdf_reports_needs_ocr_not_an_empty_success():
    doc = fitz.open()
    doc.new_page()
    data = doc.tobytes()
    ex = extraction.extract("scan.pdf", data)
    assert ex.status == "needs_ocr"
    assert "OCR" in ex.error


def test_validation_rejects_bad_files():
    assert "Unsupported" in extraction.validate_upload("cv.exe", b"abc")
    assert "empty" in extraction.validate_upload("cv.txt", b"")
    assert "not a valid PDF" in extraction.validate_upload("cv.pdf", b"hello world")
    assert "not a valid DOCX" in extraction.validate_upload("cv.docx", b"hello world")
    big = b"x" * (6 * 1024 * 1024)
    assert "limit" in extraction.validate_upload("cv.txt", big)


def test_corrupt_pdf_fails_cleanly():
    ex = extraction.extract("bad.pdf", b"%PDF-1.4 this is not really a pdf")
    assert ex.status == "failed" and ex.error


def test_txt_encodings_do_not_crash():
    text = "Name: Zoë Café\nEmail: z@example.com\n" + "Python developer. " * 5
    for enc in ("utf-8", "cp1252", "utf-16"):
        ex = extraction.extract("cv.txt", text.encode(enc))
        assert ex.status == "complete", enc
        assert "Python" in ex.text
