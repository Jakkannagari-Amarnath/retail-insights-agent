"""Tests the agent LOGIC with a scripted fake LLM (no API key needed).
These tests check planning, tool use, the reflection loop and the number check. They do not test model quality."""
import json, pandas as pd
import llm, agent
from tools import DataTools

df = pd.read_csv("sample_data.csv")
tools = DataTools(df)

def make_fake(critic_replies):
    critic_iter = iter(critic_replies)
    def fake(system, user, max_tokens=1500):
        if "PLANNER" in system:
            return json.dumps({"steps": [
                {"tool": "group_agg", "args": {"by": "Country", "value": "Revenue", "agg": "sum", "top": 3}, "why": "revenue by country"},
                {"tool": "share", "args": {"by": "Country", "value": "Revenue", "top": 1}, "why": "top country share"},
                {"tool": "bad_tool", "args": {}, "why": "should fail safely"}]})
        if "ANALYST" in system:
            ev = json.loads(user.split("Evidence:\n")[1].split("\n\nPrevious")[0])
            top = list(ev[0]["result"].items())[0]
            if "Previous draft" in user:   # revised draft: only evidence numbers
                return f"{top[0]} leads with revenue {top[1]} [E1]."
            return f"{top[0]} leads with revenue {top[1]} [E1] and 99999 customers."  # one invented number
        return next(critic_iter)
    return fake

def test_reflection_fixes_draft():
    llm.ask = make_fake([json.dumps({"ok": False, "issues": ["99999 customers is not in evidence"], "confidence": "Low", "verify": []}),
                         json.dumps({"ok": True, "issues": [], "confidence": "High", "verify": ["check E3 error"]})])
    r = agent.answer("Which country sells most?", tools, log=lambda *_: None)
    assert r["rounds"] == 2 and "99999" not in r["answer"]
    assert r["review"]["confidence"] == "High"

def test_tool_error_becomes_evidence():
    llm.ask = make_fake([json.dumps({"ok": True, "issues": [], "confidence": "Medium", "verify": []})])
    r = agent.answer("q", tools, log=lambda *_: None)
    assert "error" in r["evidence"][2]["result"]

def test_unsupported_number_flagged():
    llm.ask = make_fake([json.dumps({"ok": True, "issues": [], "confidence": "Medium", "verify": []})])
    r = agent.answer("q", tools, log=lambda *_: None)   # critic approves a draft that still has 99999
    assert 99999.0 in r["unsupported_numbers"]

def test_unresolved_issues_force_low_confidence():
    bad = json.dumps({"ok": False, "issues": ["still wrong"], "confidence": "High", "verify": []})
    llm.ask = make_fake([bad, bad, bad])
    r = agent.answer("q", tools, log=lambda *_: None)
    assert r["rounds"] == agent.MAX_ROUNDS + 1 and r["approved"] is False
    assert r["review"]["confidence"] == "Low"
    assert "still wrong" in " ".join(r["review"]["verify"])
    assert "no (open issues" in agent.to_markdown(r)

def test_tools_are_read_only_and_validated():
    try: tools.call("group_agg", {"by": "Nope", "value": "Revenue"}); assert False
    except ValueError: pass
    assert tools.call("describe", {"column": "Country"})["unique"] == 5

if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"): f(); print("PASS", n)
