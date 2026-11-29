"""Direct-mode tests for SameNumber. No network, no Studio: the GenVM runs in memory.

ASCII only.
"""

import pytest

PROMPT = r"(?s).*THE METRICS \(closed list.*"

# s1 heading / s2 headcount 42 / s3 arr 1200 / s4 churn 3.5
CLEAN = (
    "Quarterly summary. The team is 42 people after the hiring round. "
    "Revenue ended at 1,200 thousand for the quarter. Churn was 3.5 percent in the quarter."
)

# s2 says 42 people, s5 says 47 people
CONFLICT = (
    "Quarterly summary. The team is 42 people after the hiring round. "
    "Revenue ended at 1,200 thousand for the quarter. Churn was 3.5 percent. "
    "The team is 47 people once contractors are counted."
)

# a range that contains the other figure is not a disagreement
RANGE = (
    "Quarterly summary. The team moved from 42 to 47 people this quarter. "
    "The team is 47 people once contractors are counted."
)

PARTIAL = (
    "Quarterly summary. The team is 42 people after the hiring round. "
    "Revenue was discussed at length in the appendix."
)


def _run(direct_deploy, label="quarterly"):
    return direct_deploy("contracts/same_number.py", label)


def _f(metric, sentence):
    return '{"metric": "' + metric + '", "sentence": ' + str(sentence) + "}"


def _figures(*items):
    return '{"figures": [' + ", ".join(items) + "]}"


# --------------------------------------------------------------- the clean case
def test_one_number_per_metric_is_consistent(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(
        PROMPT, _figures(_f("headcount", 2), _f("arr", 3), _f("churn", 4))
    )

    assert gate.check("q1", "headcount,arr,churn", CLEAN) == "CONSISTENT"
    assert gate.stated_of("q1") == "arr,churn,headcount"
    assert gate.missing_of("q1") == ""
    assert gate.contested_of("q1") == ""
    assert gate.counts_of("q1") == "3,3"
    assert gate.is_consistent("q1") is True


def test_the_figures_are_read_out_of_the_sentences_by_code(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _figures(_f("headcount", 2), _f("arr", 3)))

    gate.check("q2", "headcount,arr", CLEAN)

    assert gate.figures_of("q2", "headcount") == "s2:42"
    assert gate.figures_of("q2", "arr") == "s3:1200"
    assert gate.figures_of("q2", "churn") == ""
    assert gate.unit_count_of("q2") == 4
    assert gate.unit_text("q2", 3) == (
        "revenue ended at 1,200 thousand for the quarter"
    )


def test_a_comma_separated_thousand_is_the_same_number(direct_vm, direct_deploy):
    """1,200 and 1200 must not look like a disagreement."""
    gate = _run(direct_deploy)
    text = (
        "Quarterly summary. Revenue ended at 1,200 thousand. "
        "Revenue is 1200 thousand for the quarter."
    )
    direct_vm.mock_llm(PROMPT, _figures(_f("arr", 2), _f("arr", 3)))

    assert gate.check("q3", "arr", text) == "CONSISTENT"
    assert gate.figures_of("q3", "arr") == "s2:1200|s3:1200"


# ------------------------------------------------------------ the contradiction
def test_two_sentences_that_never_agree_are_a_contradiction(
    direct_vm, direct_deploy
):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(
        PROMPT, _figures(_f("headcount", 2), _f("arr", 3), _f("churn", 4), _f("headcount", 5))
    )

    assert gate.check("c1", "headcount,arr,churn", CONFLICT) == "CONTRADICTED"
    assert gate.contested_of("c1") == "headcount"
    assert gate.stated_of("c1") == "arr,churn,headcount"
    assert gate.counts_of("c1") == "3,3"
    assert gate.figures_of("c1", "headcount") == "s2:42|s5:47"
    assert gate.is_consistent("c1") is False


def test_a_range_that_contains_the_other_figure_is_not_a_contradiction(
    direct_vm, direct_deploy
):
    """{42, 47} against {47} share 47, so the two statements are not in conflict."""
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _figures(_f("headcount", 2), _f("headcount", 3)))

    assert gate.check("c2", "headcount", RANGE) == "CONSISTENT"
    assert gate.figures_of("c2", "headcount") == "s2:42+47|s3:47"


def test_a_contradiction_beats_a_missing_metric(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _figures(_f("headcount", 2), _f("headcount", 5)))

    assert gate.check("c3", "headcount,arr", CONFLICT) == "CONTRADICTED"
    assert gate.contested_of("c3") == "headcount"
    assert gate.missing_of("c3") == "arr"


def test_two_disagreements_are_both_named(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = (
        "Quarterly summary. The team is 42 people. Revenue was 1,200 thousand. "
        "The team is 47 people. Revenue was 1,500 thousand."
    )
    direct_vm.mock_llm(
        PROMPT,
        _figures(_f("headcount", 2), _f("arr", 3), _f("headcount", 4), _f("arr", 5)),
    )

    assert gate.check("c4", "arr,headcount", text) == "CONTRADICTED"
    assert gate.contested_of("c4") == "arr,headcount"
    assert gate.counts_of("c4") == "2,2"


# ---------------------------------------------------------------- the silence
def test_a_metric_with_no_figure_is_incomplete(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _figures(_f("headcount", 2)))

    assert gate.check("i1", "headcount,arr", PARTIAL) == "INCOMPLETE"
    assert gate.stated_of("i1") == "headcount"
    assert gate.missing_of("i1") == "arr"
    assert gate.counts_of("i1") == "1,2"
    assert gate.is_consistent("i1") is False


def test_an_empty_answer_is_a_document_that_never_answered(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, '{"figures": []}')

    assert gate.check("i2", "arr,headcount", CLEAN) == "INCOMPLETE"
    assert gate.stated_of("i2") == ""
    assert gate.missing_of("i2") == "arr,headcount"
    assert gate.counts_of("i2") == "0,2"


def test_a_sentence_with_no_number_does_not_count(direct_vm, direct_deploy):
    """The model naming a sentence is not enough: the contract has to find a figure."""
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _figures(_f("arr", 1)))

    assert gate.check("i3", "arr", CLEAN) == "INCOMPLETE"
    assert gate.missing_of("i3") == "arr"
    assert gate.figures_of("i3", "arr") == ""


# ------------------------------------------------------------------ refusals of input
def test_a_metric_outside_the_list_is_ignored(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _figures(_f("ebitda", 2), _f("headcount", 2)))

    assert gate.check("r1", "headcount", CLEAN) == "CONSISTENT"
    assert gate.stated_of("r1") == "headcount"


def test_the_same_sentence_named_twice_counts_once(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _figures(_f("arr", 3), _f("arr", 3)))

    assert gate.check("r2", "arr", CLEAN) == "CONSISTENT"
    assert gate.figures_of("r2", "arr") == "s3:1200"


# ------------------------------------------------------------ unusable readings
def test_prose_instead_of_figures_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, "The numbers in this report look consistent to me.")

    assert gate.check("u1", "arr", CLEAN) == "UNUSABLE"
    assert gate.stated_of("u1") == ""
    assert gate.missing_of("u1") == "arr"
    assert gate.counts_of("u1") == "0,1"
    assert gate.is_consistent("u1") is False


def test_a_payload_without_figures_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, '{"map": {"arr": 3}}')

    assert gate.check("u2", "arr", CLEAN) == "UNUSABLE"


def test_an_entry_that_is_not_an_object_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, '{"figures": ["arr"]}')

    assert gate.check("u3", "arr", CLEAN) == "UNUSABLE"


def test_a_sentence_number_as_text_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, '{"figures": [{"metric": "arr", "sentence": "3"}]}')

    assert gate.check("u4", "arr", CLEAN) == "UNUSABLE"


def test_a_sentence_number_outside_the_document_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _figures(_f("arr", 9)))

    assert gate.check("u5", "arr", CLEAN) == "UNUSABLE"


def test_a_metric_that_is_not_a_string_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, '{"figures": [{"metric": 3, "sentence": 3}]}')

    assert gate.check("u6", "arr", CLEAN) == "UNUSABLE"


# -------------------------------------------------------------------- validator
def test_validator_agrees_on_the_derived_signal(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _figures(_f("headcount", 2), _f("arr", 3)))
    gate.check("v1", "arr,headcount", CLEAN)

    assert direct_vm.run_validator() is True


def test_validator_rejects_a_sentence_the_leader_invented(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _figures(_f("arr", 3)))
    gate.check("v2", "arr", CLEAN)

    assert direct_vm.run_validator(leader_result={"signal": "OK:arr=s3:1200|arr=s4:3.5"}) is False


def test_validator_rejects_digits_that_are_not_in_the_sentence(
    direct_vm, direct_deploy
):
    """The signal carries digits, and digits must be the ones the sentence holds."""
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _figures(_f("arr", 3)))
    gate.check("v3", "arr", CLEAN)

    assert direct_vm.run_validator(leader_result={"signal": "OK:arr=s3:999"}) is False


def test_validator_rejects_a_metric_outside_the_list(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _figures(_f("arr", 3)))
    gate.check("v4", "arr", CLEAN)

    assert direct_vm.run_validator(leader_result={"signal": "OK:arr=s3:1200|ebitda=s2:42"}) is False


def test_validator_rejects_a_reading_reported_as_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _figures(_f("arr", 3)))
    gate.check("v5", "arr", CLEAN)

    assert direct_vm.run_validator(leader_result={"signal": "UNUSABLE"}) is False


def test_validator_rejects_a_payload_without_a_signal(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _figures(_f("arr", 3)))
    gate.check("v6", "arr", CLEAN)

    assert direct_vm.run_validator(leader_result={"figures": "arr=s3:1200"}) is False


def test_validator_rejects_a_leader_that_errored(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _figures(_f("arr", 3)))
    gate.check("v7", "arr", CLEAN)

    assert direct_vm.run_validator(leader_error=RuntimeError("boom")) is False


# --------------------------------------------------------------------- refusals
def test_an_unknown_case_fails_closed(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    assert gate.is_consistent("never-seen") is False
    assert gate.verdict_of("never-seen") == ""
    assert gate.figures_of("never-seen", "arr") == ""


def test_a_case_is_checked_once(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, '{"figures": []}')
    gate.check("x1", "arr", CLEAN)
    with direct_vm.expect_revert("CASE_EXISTS"):
        gate.check("x1", "arr", CLEAN)


def test_a_case_id_with_spaces_is_refused(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    with direct_vm.expect_revert("BAD_CASE_ID"):
        gate.check("bad id", "arr", CLEAN)


def test_a_short_document_is_refused(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    with direct_vm.expect_revert("BAD_TEXT"):
        gate.check("x2", "arr", "too short")


def test_an_empty_metric_list_is_refused(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    with direct_vm.expect_revert("NO_METRICS"):
        gate.check("x3", "", CLEAN)


def test_a_duplicate_metric_is_refused(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    with direct_vm.expect_revert("METRIC_DUP"):
        gate.check("x4", "arr,arr", CLEAN)


def test_a_bad_metric_code_is_refused(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    with direct_vm.expect_revert("BAD_METRIC"):
        gate.check("x5", "a b", CLEAN)


def test_too_many_metrics_are_refused(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    codes = []
    for index in range(9):
        codes.append("met" + str(index))
    with direct_vm.expect_revert("TOO_MANY_METRICS"):
        gate.check("x6", ",".join(codes), CLEAN)


def test_a_document_with_too_many_sentences_is_refused(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    pieces = []
    for index in range(61):
        pieces.append("Item " + str(index) + " was noted in the review.")
    with direct_vm.expect_revert("TOO_MANY_UNITS"):
        gate.check("x7", "arr", " ".join(pieces))


def test_a_document_with_no_words_is_refused(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    with direct_vm.expect_revert("NO_UNITS"):
        gate.check("x8", "arr", "." * 24)


# ------------------------------------------------------------------- the labels
def test_a_metric_carries_a_plain_words_label(direct_vm, direct_deploy):
    """A bare code is not something a document can be expected to contain."""
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _figures(_f("arr", 3)))

    verdict = gate.check("l1", "arr:annual recurring revenue,churn:customer churn", CLEAN)
    assert verdict == "INCOMPLETE"
    assert gate.figures_of("l1", "arr") == "s3:1200"
    assert gate.missing_of("l1") == "churn"


def test_a_metric_without_a_label_uses_its_code(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _figures(_f("headcount", 2)))

    assert gate.check("l3", "headcount,churn", CLEAN) == "INCOMPLETE"
    assert gate.stated_of("l3") == "headcount"


def test_a_bad_label_is_refused(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    with direct_vm.expect_revert("BAD_LABEL"):
        gate.check("l4", "arr:a,b", CLEAN)


def test_a_label_too_short_is_refused(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    with direct_vm.expect_revert("BAD_LABEL"):
        gate.check("l5", "arr:x", CLEAN)


# ----------------------------------------------------------------------- views
def test_the_views_describe_the_deployment(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    assert gate.site_name() == "quarterly"
    assert gate.case_count() == 0
    assert gate.config() == "quarterly|0 cases"


def test_the_case_count_moves(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, '{"figures": []}')
    gate.check("y1", "arr", CLEAN)
    gate.check("y2", "arr", CLEAN)
    assert gate.case_count() == 2
    assert gate.config() == "quarterly|2 cases"


def test_a_short_site_label_is_refused(direct_vm, direct_deploy):
    with pytest.raises(Exception, match="BAD_SITE_LABEL"):
        direct_deploy("contracts/same_number.py", "ab")
