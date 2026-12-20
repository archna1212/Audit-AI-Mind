from app.verify import quote_in_chunk, verify

CHUNK = ("The model was trained for 900K steps on 12 GPUs with a batch size of 256 "
         "per GPU, and the final state at the end of the training was selected as "
         "the backbone model.")


# --- Things that SHOULD be accepted --------------------------------------

def test_exact_quote_is_found():
    ok, score = quote_in_chunk("trained for 900K steps on 12 GPUs", CHUNK)
    assert ok
    assert score == 1.0


def test_case_and_spacing_are_ignored():
    ok, _ = quote_in_chunk("TRAINED for   900K steps\non 12 GPUs", CHUNK)
    assert ok


def test_small_letter_typo_is_tolerated():
    # fuzzy matching forgives tiny extraction glitches in words
    ok, _ = quote_in_chunk("trained for 900K steps on 12 GPUz with a batch size", CHUNK)
    assert ok


def test_ellipsis_joined_quote_is_accepted():
    ok, _ = quote_in_chunk("trained for 900K steps ... selected as the backbone model", CHUNK)
    assert ok


# --- Things that SHOULD be rejected --------------------------------------

def test_made_up_quote_is_rejected():
    ok, _ = quote_in_chunk("trained for 500K steps on 64 TPUs", CHUNK)
    assert not ok


def test_ellipsis_with_one_fake_part_is_rejected():
    ok, _ = quote_in_chunk("trained for 900K steps ... fine-tuned on ImageNet data", CHUNK)
    assert not ok


def test_quote_with_one_wrong_number_is_rejected():
    # BUG FOUND 2026-12-20: "16 GPUs" passed because it is 95% similar to "12 GPUs"
    ok, _ = quote_in_chunk(
        "trained for 900K steps on 16 GPUs with a batch size of 256 per GPU", CHUNK)
    assert not ok


def test_missing_brackets_in_formula_is_rejected():
    # real case q08 (2026-12-18): model dropped the brackets in D^(-γ)
    text = "When applicable, we also show power-law fits ∝D^(-γ) to the metrics."
    ok, _ = quote_in_chunk("we also show power-law fits ∝D^-γ to the metrics", text)
    assert not ok


# --- verify(): the whole claim list --------------------------------------

def test_claim_citing_unknown_chunk_fails():
    chunks = [{"id": "p1-0001", "page": 4, "text": CHUNK}]
    result = {"claims": [
        {"text": "a", "chunk_id": "p1-0001", "quote": "on 12 GPUs"},
        {"text": "b", "chunk_id": "p1-9999", "quote": "on 12 GPUs"},  # not retrieved
    ]}
    report = verify(result, chunks)
    assert report[0]["ok"] is True
    assert report[0]["page"] == 4
    assert report[1]["ok"] is False
    assert report[1]["page"] is None