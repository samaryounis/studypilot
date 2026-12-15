from app.ingestion.symbol_font import decode_span


def test_symbol_font_glyphs_become_math_characters():
    assert decode_span("", "SymbolMT") == "∑"
    assert decode_span("T(n)  (n)", "SymbolMT") == "T(n) ≥ Θ(n)"
    assert decode_span("", "SymbolMT") == "+="


def test_bracket_pieces_are_dropped():
    assert decode_span("", "SymbolMT") == ""


def test_wingdings_bullets_become_bullets():
    assert decode_span("Master Method", "Wingdings-Regular") == "•Master Method"


def test_normal_text_is_untouched():
    assert decode_span("Quicksort ∈ Θ(n lg n)", "ArialMT") == "Quicksort ∈ Θ(n lg n)"
