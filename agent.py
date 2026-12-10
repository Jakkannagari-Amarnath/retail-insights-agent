"""Retail Insights Agent: an agentic workflow that answers business questions from a CSV file.

The four agentic design patterns used (Andrew Ng, DeepLearning.AI "Agentic AI"):
  1. PLANNING        planner() breaks the question into tool steps
  2. TOOL USE        tools.DataTools runs each step on the data (numbers come from tools only)
  3. REFLECTION      critic() reviews the draft, analyst() revises it (up to MAX_ROUNDS)
  4. MULTI-AGENT     three roles with their own instructions: Planner, Analyst, Critic
Extra trust feature (from my MSc thesis on AI trust calibration): every report shows its evidence,
flags numbers that are not in the evidence, and ends with a confidence level and what to verify."""
import json, re, sys, argparse
import pandas as pd
import llm
from tools import DataTools

MAX_ROUNDS = 2
MAX_STEPS = 5

PLANNER = ("You are the PLANNER agent. Break the business question into at most 5 tool calls on a pandas table. "
           "Reply with JSON only: {\"steps\":[{\"tool\":\"name\",\"args\":{...},\"why\":\"short reason\"}]}.")
ANALYST = ("You are the ANALYST agent. Write a short answer (max 150 words) using ONLY the evidence given. "
           "Cite evidence ids like [E1]. Do not invent numbers. If evidence is not enough, say so.")
CRITIC = ("You are the CRITIC agent. Check the draft against the evidence. Find unsupported claims, wrong numbers, "
          "and missing caveats. Reply with JSON only: {\"ok\":true|false,\"issues\":[\"...\"],"
          "\"confidence\":\"Low|Medium|High\",\"verify\":[\"what a human should double-check\"]}.")

def parse_json(text):
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("No JSON found in model reply")
    return json.loads(m.group(0))

def planner(question, tools):  # PATTERN 1: planning
    user = f"Question: {question}\n\nTable:\n{tools.schema()}\n\nTools:\n{tools.tool_help()}"
    return parse_json(llm.ask(PLANNER, user))["steps"][:MAX_STEPS]

def run_steps(steps, tools):  # PATTERN 2: tool use
    evidence = []
    for i, s in enumerate(steps, 1):
        try:
            result = tools.call(s["tool"], s.get("args", {}))
        except Exception as e:  # the agent sees errors as evidence, never crashes
            result = {"error": str(e)}
        evidence.append({"id": f"E{i}", "tool": s["tool"], "args": s.get("args", {}), "why": s.get("why", ""), "result": result})
    return evidence

def analyst(question, evidence, feedback=None, previous=None):
    user = f"Question: {question}\n\nEvidence:\n{json.dumps(evidence, indent=1)}"
    if previous:
        user += f"\n\nPrevious draft:\n{previous}\n\nCritic issues to fix:\n{json.dumps(feedback)}"
    return llm.ask(ANALYST, user).strip()

def critic(question, evidence, draft):  # PATTERN 3: reflection (reviewer role)
    user = f"Question: {question}\n\nEvidence:\n{json.dumps(evidence, indent=1)}\n\nDraft:\n{draft}"
    return parse_json(llm.ask(CRITIC, user))

def numbers_in(text):
    return [float(x.replace(",", "")) for x in re.findall(r"-?\d[\d,]*\.?\d*", text) if x.strip(",")]

def unsupported_numbers(draft, evidence):
    """Flag numbers in the draft that do not appear in the evidence (1% tolerance). A flag, not a block."""
    ev = numbers_in(json.dumps(evidence))
    flagged = []
    for n in numbers_in(draft):
        if abs(n) < 10:  # ignore small counters such as [E1], 'top 3'
            continue
        if not any(abs(n - e) <= max(0.01 * abs(e), 0.01) for e in ev):
            flagged.append(n)
    return sorted(set(flagged))

def answer(question, tools, log=print):
    log("PLANNER: planning steps")
    steps = planner(question, tools)
    for s in steps: log(f"  step: {s['tool']} {s.get('args', {})}  ({s.get('why', '')})")
    log("TOOLS: running steps")
    evidence = run_steps(steps, tools)
    log("ANALYST: first draft")
    draft = analyst(question, evidence)
    review, rounds = None, 0
    while True:  # PATTERN 3: reflection loop (the last revision is always reviewed again)
        rounds += 1
        log(f"CRITIC: review round {rounds}")
        review = critic(question, evidence, draft)
        if review.get("ok") or rounds > MAX_ROUNDS:
            break
        log(f"  issues: {review.get('issues')}")
        log("ANALYST: revising draft")
        draft = analyst(question, evidence, review.get("issues"), draft)
    approved = bool(review.get("ok"))
    if not approved:  # never show high confidence when the critic still has open issues
        review["confidence"] = "Low"
        review.setdefault("verify", []).extend(f"Open critic issue: {i}" for i in review.get("issues", []))
    flagged = unsupported_numbers(draft, evidence)
    return {"question": question, "steps": steps, "evidence": evidence, "answer": draft,
            "review": review, "rounds": rounds, "approved": approved, "unsupported_numbers": flagged}

def to_markdown(r):
    md = [f"# Question\n{r['question']}\n", f"# Answer\n{r['answer']}\n", "# Evidence (from tools)"]
    for e in r["evidence"]:
        md.append(f"**{e['id']}** `{e['tool']}({e['args']})`: {e['why']}\n```\n{json.dumps(e['result'], indent=1)}\n```")
    rv = r["review"] or {}
    md.append(f"# Trust check\n- Critic confidence: **{rv.get('confidence', 'n/a')}** after {r['rounds']} review round(s)")
    md.append(f"- Critic approved the final answer: **{'yes' if r['approved'] else 'no (open issues below)'}**")
    md.append("- Numbers in the answer that are not directly in the evidence (verify): " +
              (", ".join(map(str, r["unsupported_numbers"])) or "none"))
    for v in rv.get("verify", []): md.append(f"- A human should check: {v}")
    return "\n".join(md)

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Retail Insights Agent")
    ap.add_argument("question"); ap.add_argument("--csv", default="sample_data.csv")
    ap.add_argument("--out", default="report.md")
    a = ap.parse_args()
    df = pd.read_csv(a.csv)
    result = answer(a.question, DataTools(df))
    open(a.out, "w", encoding="utf-8").write(to_markdown(result))
    print(f"\nSaved {a.out}\n\n{result['answer']}")
