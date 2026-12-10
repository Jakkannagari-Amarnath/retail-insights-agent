"""PATTERN 2: TOOL USE.
The agent never calculates numbers itself. It can only call these safe, read-only tools.
Every result is stored as evidence, so each number in the report can be traced to a tool call."""
import pandas as pd

class DataTools:
    def __init__(self, df: pd.DataFrame):
        self.df = df

    def schema(self) -> str:
        lines = [f"- {c} ({t})" for c, t in self.df.dtypes.astype(str).items()]
        return f"{len(self.df)} rows\n" + "\n".join(lines)

    def _col(self, name):
        if name not in self.df.columns:
            raise ValueError(f"Unknown column '{name}'. Columns: {list(self.df.columns)}")
        return name

    def describe(self, column):
        s = self.df[self._col(column)]
        if pd.api.types.is_numeric_dtype(s):
            d = s.describe()
            return {k: round(float(v), 2) for k, v in d.items()}
        return {"unique": int(s.nunique()), "top": s.value_counts().head(5).to_dict()}

    def group_agg(self, by, value, agg="sum", top=5):
        if agg not in ("sum", "mean", "count"):
            raise ValueError("agg must be sum, mean or count")
        g = self.df.groupby(self._col(by))[self._col(value)].agg(agg)
        g = g.sort_values(ascending=False).head(int(top))
        return {str(k): round(float(v), 2) for k, v in g.items()}

    def trend(self, date_col, value, freq="M"):
        d = self.df.copy()
        d[self._col(date_col)] = pd.to_datetime(d[date_col])
        s = d.set_index(date_col)[self._col(value)].resample(freq).sum()
        return {str(k.date()): round(float(v), 2) for k, v in s.items()}

    def share(self, by, value, top=3):
        g = self.df.groupby(self._col(by))[self._col(value)].sum().sort_values(ascending=False)
        total = g.sum()
        return {"total": round(float(total), 2),
                "top_share_pct": {str(k): round(float(v / total * 100), 1) for k, v in g.head(int(top)).items()}}

    TOOLS = {"describe": ("column",), "group_agg": ("by", "value", "agg?", "top?"),
             "trend": ("date_col", "value", "freq?"), "share": ("by", "value", "top?")}

    def call(self, name, args):
        if name not in self.TOOLS:
            raise ValueError(f"Unknown tool '{name}'. Allowed: {list(self.TOOLS)}")
        return getattr(self, name)(**args)

    def tool_help(self):
        return "\n".join(f"- {n}({', '.join(a)})" for n, a in self.TOOLS.items())
