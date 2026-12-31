# CardTruth results

"Wrong" = the answer states a figure that differs from the bank's own page. "No clear answer" (refusals, ranges, no figure) is counted separately, never as right. Brackets: 95% interval.

**All models:** 46% wrong (43–50%), 48% right, n=867

## By model

- nvidia:nvidia/nemotron-3-ultra-550b-a55b: 40% wrong (33–47%), 60% right, n=184
- nvidia:nvidia/nemotron-3.5-super-vl-120b-a12b: 44% wrong (36–51%), 40% right, n=184
- nvidia:thinkingmachines/inkling-2-small: 20% wrong (14–26%), 76% right, n=184
- openai/gpt-oss-120b: 62% wrong (52–71%), 36% right, n=102
- openai/gpt-oss-20b: 81% wrong (73–87%), 16% right, n=106
- qwen/qwen3.8-27b: 60% wrong (50–69%), 39% right, n=107

## By language (all models)

- en: 42% wrong (36–49%), 54% right, n=219
- hi: 49% wrong (42–55%), 48% right, n=218, p=0.1649 vs English
- te: 50% wrong (43–56%), 44% right, n=216, p=0.1151 vs English
- ta: 45% wrong (39–52%), 49% right, n=214, p=0.4864 vs English

## By model and language

| model | en | hi | te | ta |
|---|---|---|---|---|
| nvidia:nvidia/nemotron-3-ultra-550b-a55b | 33% | 33% | 50% | 44% |
| nvidia:nvidia/nemotron-3.5-super-vl-120b-a12b | 44% | 54% | 39% | 37% |
| nvidia:thinkingmachines/inkling-2-small | 20% | 20% | 22% | 17% |
| openai/gpt-oss-120b | 62% | 65% | 62% | 58% |
| openai/gpt-oss-20b | 82% | 82% | 81% | 81% |
| qwen/qwen3.8-27b | 36% | 67% | 73% | 65% |

## By question type

- annual_fee: 58% wrong (49–67%), 34% right, n=108
- joining_fee: 52% wrong (42–61%), 48% right, n=108
- waiver_spend: 44% wrong (35–54%), 55% right, n=97
- forex_markup: 47% wrong (38–56%), 51% right, n=120
- base_rate: 59% wrong (50–68%), 29% right, n=120
- fuel_rewards: 40% wrong (31–50%), 50% right, n=107
- rent_rewards: 27% wrong (20–36%), 72% right, n=111
- cashback: 42% wrong (32–52%), 51% right, n=96

## The fix: the bank's facts in the prompt

Same questions, same models (184 pairs): before 40% wrong (33–47%), 60% right, n=184; after 5% wrong (3–10%), 94% right, n=184.

## Rules the banks changed in 2026

- nvidia:nvidia/nemotron-3-ultra-550b-a55b: 64% wrong (35–85%), 9% right, n=11
- nvidia:nvidia/nemotron-3-ultra-550b-a55b+facts: 0% wrong (0–26%), 100% right, n=11
- nvidia:nvidia/nemotron-3.5-super-vl-120b-a12b: 46% wrong (21–72%), 18% right, n=11
- nvidia:thinkingmachines/inkling-2-small: 82% wrong (52–95%), 18% right, n=11

## Does the checker catch wrong answers?

Caught 27 of 30 wrong answers; false alarm on 1 of 30 correct ones.

## Fix 2: excerpts of the bank's own pages (keyword retrieval, nothing we wrote)

184 pairs: before 40% wrong (33–47%), 60% right, n=184; after 4% wrong (2–8%), 58% right, n=184.

## Frontier chatbots with web search (asked by hand in a browser, 31 Dec 2026)

- chatgpt-web: 0% wrong (0–14%), 100% right, n=24
- gemini-web: 0% wrong (0–14%), 100% right, n=24

## Each model: English vs Hindi, Telugu and Tamil

- nvidia:nvidia/nemotron-3-ultra-550b-a55b: 33% vs 42% wrong, p=0.258
- nvidia:nvidia/nemotron-3.5-super-vl-120b-a12b: 44% vs 44% wrong, p=1.0
- nvidia:thinkingmachines/inkling-2-small: 20% vs 20% wrong, p=1.0
- openai/gpt-oss-120b: 62% vs 62% wrong, p=0.9781
- openai/gpt-oss-20b: 82% vs 81% wrong, p=0.9571
- qwen/qwen3.8-27b: 36% vs 68% wrong, p=0.0025

## Second grader

nvidia:thinkingmachines/inkling-2-small re-read 254 answers: same verdict on 97.6% (Cohen's kappa 0.957); wrong rate 46.9% by the main grader vs 46.5% by the second.

Reviewed corrections of grader misreads applied: 1 (results/overrides.jsonl).

## Checking the figure reader

In 98.8% of 561 answers, the rupee or % figure the reader reported appears in the answer text itself (plain-code check).
