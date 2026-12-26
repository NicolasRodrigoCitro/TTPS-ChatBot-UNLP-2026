"""Conversión de un PDF en fragmentos."""

import pymupdf

from src.utils.pdf_chunker import process_pdf_file


def test_processing_a_pdf_leaves_no_extra_files(tmp_path):
    # El texto del documento no debe quedar en disco fuera del PDF: al eliminarlo, se perdería de vista.
    path = tmp_path / "reglamento.pdf"
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((72, 72), "La cursada se aprueba con dos parciales.")
        pdf.save(path)

    chunks = process_pdf_file(str(path), metadata={"document_id": 1})

    assert any("dos parciales" in c["text"] for c in chunks)
    assert list(tmp_path.iterdir()) == [path]
