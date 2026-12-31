# CardTruth results

"Wrong" = the answer states a figure that differs from the bank's own page. "No clear answer" (refusals, ranges, no figure) is counted separately, never as right. Brackets: 95% interval.

**All models:** 57% wrong (53–61%), 42% right, n=489

## By model

- nvidia:nvidia/nemotron-3-ultra-550b-a55b: 40% wrong (33–47%), 60% right, n=184
- openai/gpt-oss-120b: 62% wrong (52–71%), 36% right, n=102
- openai/gpt-oss-20b: 81% wrong (72–88%), 16% right, n=101
- qwen/qwen3.8-27b: 60% wrong (50–69%), 39% right, n=102

## By language (all models)

- en: 49% wrong (41–58%), 50% right, n=124
- hi: 56% wrong (48–65%), 43% right, n=124, p=0.2523 vs English
- te: 63% wrong (54–71%), 34% right, n=122, p=0.0278 vs English
- ta: 60% wrong (51–68%), 40% right, n=119, p=0.1014 vs English

## By model and language

| model | en | hi | te | ta |
|---|---|---|---|---|
| nvidia:nvidia/nemotron-3-ultra-550b-a55b | 33% | 33% | 50% | 44% |
| openai/gpt-oss-120b | 62% | 65% | 62% | 58% |
| openai/gpt-oss-20b | 81% | 81% | 80% | 83% |
| qwen/qwen3.8-27b | 35% | 65% | 72% | 68% |

## By question type

- annual_fee: 68% wrong (56–79%), 30% right, n=60
- joining_fee: 57% wrong (44–68%), 43% right, n=60
- waiver_spend: 52% wrong (38–66%), 48% right, n=48
- forex_markup: 49% wrong (37–60%), 51% right, n=72
- base_rate: 74% wrong (62–82%), 19% right, n=72
- fuel_rewards: 62% wrong (49–73%), 38% right, n=58
- rent_rewards: 42% wrong (30–55%), 58% right, n=55
- cashback: 50% wrong (38–62%), 50% right, n=64

## The fix: the bank's facts in the prompt

Same questions, same models (184 pairs): before 40% wrong (33–47%), 60% right, n=184; after 5% wrong (3–10%), 94% right, n=184.

## Rules the banks changed in 2026

- nvidia:nvidia/nemotron-3-ultra-550b-a55b: 64% wrong (35–85%), 9% right, n=11
- nvidia:nvidia/nemotron-3-ultra-550b-a55b+facts: 0% wrong (0–26%), 100% right, n=11

## Does the checker catch wrong answers?

Caught 27 of 30 wrong answers; false alarm on 1 of 30 correct ones.

## Checking the figure reader

In 98.8% of 335 answers, the rupee or % figure the reader reported appears in the answer text itself (plain-code check).
