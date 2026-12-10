# Retail Insights Agent

An agentic workflow that answers business questions about a sales CSV, and shows its evidence and how sure it is.
Built after completing Andrew Ng's **Agentic AI** course (DeepLearning.AI).

## The four agentic patterns, where to find them
| Pattern | What it does here | Code |
|---|---|---|
| Planning | The Planner agent splits a question into tool steps | `agent.py` `planner()` |
| Tool use | Safe, read-only pandas tools produce every number | `tools.py` |
| Reflection | The Critic reviews the draft, the Analyst revises (max 2 rounds) | `agent.py` `critic()` + loop in `answer()` |
| Multi-agent | Planner, Analyst and Critic have separate instructions | `PLANNER`, `ANALYST`, `CRITIC` prompts |

**Trust check (from my MSc thesis on AI-assisted decision-making):** the report lists the tool evidence,
flags numbers that are not in the evidence, and ends with a confidence level and what a human should verify.
The goal is calibrated trust, not blind trust.

## Run it
```bash
pip install -r requirements.txt
python make_sample_data.py          # creates synthetic sample_data.csv (or use your own CSV)
export ANTHROPIC_API_KEY=...        # Windows PowerShell: $env:ANTHROPIC_API_KEY="..."
python agent.py "Which country brings the most revenue, and how concentrated is it?"
python agent.py "How did monthly revenue change over time?" --csv your_data.csv --out report2.md
```
Optional: `LLM_PROVIDER=gemini` with `GEMINI_API_KEY` (set `GEMINI_MODEL` if Google renames the model).

## Test the logic (no API key)
```bash
python test_agent.py
```
These tests use a scripted fake model. They check planning, tool errors, the reflection loop and the number check.
They do not measure answer quality; that comes from running the real model.

## Limits
- Only four tools (describe, group_agg, trend, share). Questions needing other maths will get a low-confidence answer.
- The number check is a simple flag. Derived numbers (for example a difference) may be flagged even when correct.
- `sample_data.csv` is synthetic. Do not present its results as real business findings.
