"""Creates sample_data.csv (synthetic retail sales) so you can try the agent. Replace it with your own CSV."""
import numpy as np, pandas as pd
rng = np.random.default_rng(7)
n = 6000
countries = ["United Kingdom", "Germany", "France", "Netherlands", "Spain"]
products = {"Ceramic Mug": 4.5, "Notebook": 3.2, "Desk Lamp": 22.0, "Backpack": 35.0, "Water Bottle": 9.5, "Headphones": 48.0}
dates = pd.to_datetime("2024-01-01") + pd.to_timedelta(rng.integers(0, 730, n), unit="D")
c = rng.choice(countries, n, p=[.45, .2, .15, .12, .08])
p = rng.choice(list(products), n)
q = rng.integers(1, 8, n)
price = np.array([products[x] for x in p]) * rng.uniform(.9, 1.1, n)
df = pd.DataFrame({"InvoiceDate": dates.date, "Country": c, "Product": p, "Quantity": q,
                   "UnitPrice": price.round(2), "CustomerID": rng.integers(1000, 1800, n)})
df["Revenue"] = (df.Quantity * df.UnitPrice).round(2)
df.sort_values("InvoiceDate").to_csv("sample_data.csv", index=False)
print("sample_data.csv written", df.shape)
