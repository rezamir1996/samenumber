# Evidence

Everything below was read back from Studio and from the chain, not copied from a screenshot.

    contract     0x6593949EE569C48ED57912fbdCf32d85D2083b8e
    explorer     https://explorer-studio.genlayer.com/address/0x6593949EE569C48ED57912fbdCf32d85D2083b8e
    owner        0x74b60694EfBBCF6B5F78240Ed61139282b4C17A9
    site_label   quarterly

## Transactions, in the order they happened

| # | what | tx hash | outcome |
| --- | --- | --- | --- |
| 1 | deploy, bare metric codes | `0xf1a5e6dddcf28d007c4436f96afbfd496e441b33903e318947508d3f5ba826ca` | FINALIZED, contract `0xe88370C003123D8b61dD21081Cddf0697993d735` |
| 2 | `check q1` on the bare codes | `0x22c60dc1ba018eb1f8f3a1bcbb295997ee3610fcfabd18514cc372d6940e4a5a` | FINALIZED, `INCOMPLETE`, `missing` `arr` |
| 3 | `check q2` on the bare codes | `0x9e7845ae7d6756b326673b8ba6211d580d3b9d3f4447b09a793da231991b7bdf` | FINALIZED, `CONTRADICTED` on `headcount`, `missing` `arr` |
| 4 | deploy, `code:label` metrics | `0x0925ed1cb0ded3385b57d9c391c7dc9ccb307b628ed9abbaaa357013cd4c3aca` | FINALIZED, contract `0x6593949EE569C48ED57912fbdCf32d85D2083b8e` |
| 5 | `check q1` with labels | `0xdd173924a04465b18316ea11941167e5d8a2439008ed7768c464d8db9e8294e2` | FINALIZED, `CONSISTENT` |
| 6 | `check q2` with labels | `0x754d5af2aa306c371c084e3d83ce1230ac6e82ac844aaf0b503f4ce2047d9d3b` | FINALIZED, `CONTRADICTED` on `headcount` |

Transactions 1 to 3 are part of the evidence, not a footnote. The first deploy asked for a
metric by its bare code, `arr`, and the document never uses that word, so the revenue
sentence was never found:

    v1  check q1  headcount,arr,churn               -> INCOMPLETE  stated "churn,headcount"  missing "arr"
    v1  check q2  headcount,arr                     -> CONTRADICTED contested "headcount"  missing "arr"

The contradiction engine was already correct in v1: it found 42 against 47 on `headcount`
with no number shared. What was missing was a way to tell the model what a code means. The
fix is one line of input format rather than a new mechanism:

    before   arr
    after    arr:annual recurring revenue

Both the failed calls and the fixed calls stay on chain. The redeploy carries the label
support, plus `MIN_LABEL` 3 and `MAX_LABEL` 60, `_valid_label()` and the revert `BAD_LABEL`.

## State read back from 0x6593949EE569C48ED57912fbdCf32d85D2083b8e

    config()      'quarterly|2 cases'
    site_name()   'quarterly'
    case_count()  2

| view | `q1` | `q2` |
| --- | --- | --- |
| `verdict_of` | `CONSISTENT` | `CONTRADICTED` |
| `stated_of` | `churn,headcount,revenue` | `headcount,revenue` |
| `missing_of` | `` | `` |
| `contested_of` | `` | `headcount` |
| `counts_of` | `3,3` | `2,2` |
| `is_consistent` | `True` | `False` |

    figures_of("q1", "headcount")  -> s2:42
    figures_of("q1", "revenue")    -> s3:1200
    figures_of("q1", "churn")      -> s4:3.5
    figures_of("q2", "headcount")  -> s2:42|s4:47
    figures_of("q2", "revenue")    -> s3:1200

`is_consistent("never-registered")` returns `False`, `verdict_of` returns `""` and
`figures_of` returns `""`, so a consumer that asks about a case the contract does not hold
gets a refusal, not a pass.

## The two documents

`q1` was checked on the clean text, asked for three metrics:

    Quarterly summary. Headcount closed the quarter at 42 people.
    Revenue for the quarter was 1,200 thousand.
    Churn for the quarter was 3.5 percent.

One sentence per metric, `3,3`, `CONSISTENT`. Note `1,200` is read as `1200`, so a document
that also wrote `1200` would not look like a disagreement.

`q2` was checked on the conflicted text, asked for two metrics:

    Quarterly summary. Headcount closed the quarter at 42 people.
    Revenue for the quarter was 1,200 thousand.
    After the acquisition the headcount of the group is 47 people.

Two sentences about headcount, `42` and `47`, sharing no number, so the metric is contested
and `is_consistent` is `False`. Revenue is stated once and is not in doubt.

## The audit path for one figure

    unit_count_of("q1")  -> 4
    unit_text("q1", 2)   -> "headcount closed the quarter at 42 people"
    unit_text("q1", 3)   -> "revenue for the quarter was 1,200 thousand"
    unit_text("q2", 4)   -> "after the acquisition the headcount of the group is 47 people"

The verdict says headcount in `q2` stands on sentences 2 and 4; both sentences are readable
by anyone, and the digits `42` and `47` in the stored figures are the digits those sentences
contain, re-derived by contract code after the agreed reading.

## Source integrity

The code in transaction 4 was decoded from the deploy payload: 20384 bytes with `\r\n` line
endings, equal to `contracts/same_number.py` on `main` (19871 bytes) after normalising line
endings and dropping the final newline that Studio removes. It contains `_valid_label`, so
the labelled-metric version is what is actually running.

Gates before that deploy: 42 direct-mode tests passed, `genvm-lint check` clean, 14 methods
(13 view, 1 write), `genvm-lint typecheck` clean, ASCII only, 0 non-ASCII bytes in contract
and tests.
