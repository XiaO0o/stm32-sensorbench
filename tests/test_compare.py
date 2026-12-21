"""Verify the planned grouping and run-level medians with synthetic metrics."""

import pytest

from host.compare import summarize, wait_evidence


def synthetic():
    labels = ("AN", "AD", "AD", "AN", "AN", "AD", "BD", "BN", "BN", "BD", "BD", "BN")
    return [dict(order=i, run_id=str(i), variant=v, load="normal" if load == "N" else "delayed",
                 boot_id=0, eligible=i * 100, pauses=i, max_ms=i ** 2)
            for i, (v, load) in enumerate(labels, 1)]


def test_run_medians_sort_by_order_and_keep_equal_weights():
    medians = summarize(synthetic()[::-1])
    assert [m["pauses"] for m in medians] == [4, 3, 9, 10]
    assert [m["max_ms"] for m in medians] == [16, 9, 81, 100]
    assert all("boot_id" not in m and "order" not in m for m in medians)


def test_reject_partial_duplicate_or_mislabeled_campaign():
    rows = synthetic()
    with pytest.raises(ValueError, match="twelve"):
        summarize(rows[:-1])
    with pytest.raises(ValueError, match="incorrect"):
        summarize(rows[:-1] + [rows[0]])
    rows[0]["load"] = "delayed"
    with pytest.raises(ValueError, match="incorrect"):
        summarize(rows)


def test_wait_evidence_is_half_open_and_counts_each_sequence_once(tmp_path):
    (tmp_path / "samples.csv").write_text("seq,t_us\n1,99\n2,100\n2,100\n3,109\n4,110\n")
    result = dict(variant="B", start_us=90, end_us=120, injections=[
        dict(seq=1, before_us=100, after_us=110),
        dict(seq=3, before_us=110, after_us=121),
    ])
    first, partial = wait_evidence(tmp_path, result)
    assert first["elapsed_us"] == 10 and first["samples_during_wait"] == 2
    assert not partial["full_window"] and partial["samples_during_wait"] is None
