# SameNumber

A report may not state one figure two ways. One question, asked about one document and a
short list of named metrics:

        does this document give the same number every time it talks about a metric?

    document  ->  contract numbers the sentences
              ->  model names one sentence per metric
              ->  code extracts the digits and compares them
              ->  CONSISTENT | CONTRADICTED | INCOMPLETE | UNUSABLE

## Why that matters

Reports are written by several hands and read by one. The summary says the team is 42 people,
the body says 47. The deck says revenue of 1.2 million, the appendix says 1,150,000. Nobody
lies; two drafts survive into one document, and the reader has no way to see it. Every
downstream check that reads one of those numbers inherits the ambiguity.

This contract makes the document answer for itself. It splits the text into numbered
sentences, asks a model which sentences state a figure for each named metric, and then
extracts the numbers **itself** and compares them:

    two sentences about one metric, with no number in common  ->  CONTRADICTED

The metric list is not stored and does not need a setup transaction: it arrives with the
call, so the same deployed contract can audit a headcount report and a token supply report.
Each metric carries a plain-words label (`arr:annual recurring revenue`) because a bare code
is not something a document can be expected to contain. The first live case failed exactly
there: `arr` returned nothing until the label was allowed to say what the metric is.

## Live on Studio

    contract       0x6593949EE569C48ED57912fbdCf32d85D2083b8e
    explorer       https://explorer-studio.genlayer.com/address/0x6593949EE569C48ED57912fbdCf32d85D2083b8e
    deploy tx      0x0925ed1cb0ded3385b57d9c391c7dc9ccb307b628ed9abbaaa357013cd4c3aca
    owner          0x74b60694EfBBCF6B5F78240Ed61139282b4C17A9
    site_label     quarterly

Two cases were checked against that deployment, one clean and one conflicted:

| case | metrics asked | verdict | stated | missing | contested | counts | is_consistent |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `q1` | `headcount:number of employees, revenue:quarterly revenue, churn:customer churn rate` | `CONSISTENT` | `churn,headcount,revenue` | `` | `` | `3,3` | `true` |
| `q2` | `headcount:number of employees, revenue:quarterly revenue` | `CONTRADICTED` | `headcount,revenue` | `` | `headcount` | `2,2` | `false` |

`is_consistent` also returns `false` for a case id that was never registered.

## Why the digits and not the quotation

Comparing model-produced text across validators is forbidden, and it is forbidden for a
reason that already cost one deployment in the previous build: `"Approved: Bob Ruiz."` and
`"Approved: Bob Ruiz"` split an honest five-node consensus. Here the model never produces the
number at all. It produces an integer sentence number, the contract reads that sentence, and
the compared value is the digits code found inside it:

    line of the signal    OK:headcount=s2:42|headcount=s4:47
    agreement requires    exact string equality after the validator re-runs the reading

`_parse_signal` then re-derives every digit from the sentence in the stored text and rejects
the signal if any number does not belong to that sentence, so a leader cannot report a
figure the document does not contain.

## What is deterministic and what is not

The model answers one narrow question: which sentence number states a figure for this metric.
Everything else is contract code:

1. `_units` splits the document on `;`, `!`, `?` and newlines, and on `.` only when the dot
   is not inside a number, so `12.5` survives as one sentence. More than 60 sentences is
   refused (`TOO_MANY_UNITS`); the text is never silently trimmed.
2. `_numbers` canonicalises `1,200` to `1200` and reads the digits of a sentence. A sentence
   with no digits never counts, whatever the model said.
3. A metric counts as stated only for sentences the model named that lie inside the document
   and that actually hold a number. A metric with no such sentence is `INCOMPLETE` and is
   named in `missing_of`.
4. `CONTRADICTED` requires two stated sentences for the same metric whose digit sets share
   nothing. `{42, 47}` against `{47}` shares 47 and is **not** a contradiction, which is the
   difference between a range and a disagreement.
5. A metric outside the closed list, or the same sentence named twice, is discarded rather
   than counted. Every verdict, list and count is computed after the agreed signal.

## The four verdicts

    CONSISTENT     every asked metric was stated, and no two sentences disagree
    CONTRADICTED   at least one metric is stated twice with no number in common
    INCOMPLETE     at least one asked metric is stated nowhere in the document
    UNUSABLE       the reading could not be turned into sentences at all

A contradiction outranks a missing metric: `CONTRADICTED` wins even when another asked
metric is absent, because the document already contradicts itself.

## Usage

    check(case_id, metrics, text)

    metrics  "headcount:number of employees,revenue:quarterly revenue,churn:customer churn rate"
    text     "Quarterly summary. Headcount closed the quarter at 42 people. Revenue for the
              quarter was 1,200 thousand. Churn for the quarter was 3.5 percent."

Views, all read-only: `config`, `site_name`, `case_count`, `verdict_of`, `is_consistent`,
`stated_of`, `missing_of`, `contested_of`, `counts_of`, `figures_of`, `unit_count_of`,
`unit_text`, `text_of`. `figures_of(case_id, code)` returns `s2:42|s4:47`, and
`unit_text(case_id, 4)` returns the sentence itself, so anyone can audit the verdict without
trusting the model.

## Refusals

    BAD_SITE_LABEL     3-64 characters at deploy
    BAD_CASE_ID        letters, digits, dash, underscore, dot, 1-32 characters
    CASE_EXISTS        a case id is checked once and never overwritten
    BAD_TEXT           under 20 or over 4000 characters
    NO_UNITS           the text holds no words to split
    TOO_MANY_UNITS     more than 60 sentences
    NO_METRICS         the metric list is empty
    TOO_MANY_METRICS   more than 8 metrics
    BAD_METRIC         code is 2-16 characters of letters, digits, dash, underscore or dot
    METRIC_DUP         the same code twice in one call
    BAD_LABEL          a label is 3-60 characters, or is missing for a bare code

## Tests

42 direct-mode tests, no network: the GenVM runs in memory, the model is mocked.

    python3 -m venv .venv
    .venv/bin/pip install -r requirements-dev.txt
    .venv/bin/python scripts/prepare_test_sdk.py
    .venv/bin/pytest tests/direct -q

## Licence

MIT. One contract per week, category 52.
