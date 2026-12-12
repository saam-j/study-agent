import pytest

from app.services.chunking import chunk_blocks, estimate_tokens
from app.services.extraction import Block, ExtractionError, clean_text, extract_docx, extract_pdf
from tests.helpers import make_blank_pdf, make_docx, make_pdf


def test_pdf_extraction_preserves_page_numbers_and_toc_headings(tmp_path):
    pdf = make_pdf(
        ["Compilers translate source code.", "A DFA has exactly one transition per symbol.", "Scheduling decides which process runs."],
        toc=[[1, "Compilers", 1], [1, "Automata", 2]],
    )
    p = tmp_path / "a.pdf"; p.write_bytes(pdf)
    ex = extract_pdf(p)
    assert ex.page_count == 3
    assert [b.page_number for b in ex.blocks] == [1, 2, 3]
    assert "DFA" in ex.blocks[1].text
    assert ex.blocks[0].heading == "Compilers"
    assert ex.blocks[2].heading == "Automata"  # heading carries forward until the next one


def test_pdf_without_text_is_rejected(tmp_path):
    p = tmp_path / "blank.pdf"; p.write_bytes(make_blank_pdf())
    with pytest.raises(ExtractionError, match="No extractable text"):
        extract_pdf(p)


def test_corrupt_pdf_is_rejected(tmp_path):
    p = tmp_path / "bad.pdf"; p.write_bytes(b"%PDF-1.4 this is not really a pdf")
    with pytest.raises(ExtractionError):
        extract_pdf(p)


def test_docx_extraction_headings_and_no_invented_pages(tmp_path):
    p = tmp_path / "n.docx"
    p.write_bytes(make_docx([("Process Scheduling", "Round robin gives each process a time slice."), ("Deadlocks", "Four conditions are required.")]))
    ex = extract_docx(p)
    assert ex.page_count is None
    assert all(b.page_number is None for b in ex.blocks)
    assert [b.heading for b in ex.blocks] == ["Process Scheduling", "Deadlocks"]
    assert "Round robin" in ex.blocks[0].text


def test_clean_text_rejoins_hyphenation_and_collapses_whitespace():
    assert clean_text("infor-\nmation   is\n\n\n\npower") == "information is\n\npower"


def test_chunking_respects_size_overlap_and_metadata():
    sentence = "This sentence is about operating systems and has a moderate length."
    block = Block(text=" ".join([sentence] * 60), page_number=7, heading="OS")
    chunks = chunk_blocks([block], target_tokens=100, overlap_tokens=20)
    assert len(chunks) > 3
    assert all(c.page_number == 7 and c.heading == "OS" for c in chunks)
    assert [c.index for c in chunks] == list(range(len(chunks)))
    assert all(c.token_count <= 100 + 20 for c in chunks)
    # overlap: each chunk starts with text that ended the previous chunk
    for prev, nxt in zip(chunks, chunks[1:]):
        assert nxt.content.split(". ")[0] in prev.content


def test_chunking_never_splits_mid_sentence_when_sentences_fit():
    block = Block(text=" ".join(f"Sentence number {i} ends here." for i in range(80)), page_number=1)
    for c in chunk_blocks([block], target_tokens=60, overlap_tokens=10):
        assert c.content.endswith(".")


def test_chunking_handles_unpunctuated_giant_text():
    block = Block(text="word " * 5000, page_number=None)
    chunks = chunk_blocks([block], target_tokens=200, overlap_tokens=0)
    assert len(chunks) > 5 and all(c.token_count <= 210 for c in chunks)


def test_chunking_config_validation():
    with pytest.raises(ValueError):
        chunk_blocks([Block("x", 1)], target_tokens=50, overlap_tokens=50)
    assert estimate_tokens("abcd") == 1
