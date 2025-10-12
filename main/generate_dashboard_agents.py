import os, json, datetime, pathlib
import pandas as pd
import plotly.express as px

LOG_DIR = "./logs"
OUTPUT_HTML = "./dashboard.html"

# ---------- Collect all JSON logs ----------
records = []
for root, _, files in os.walk(LOG_DIR):
    for f in files:
        if f.endswith(".json"):
            path = os.path.join(root, f)
            try:
                with open(path, "r") as fp:
                    data = json.load(fp)
                    txn = data.get("txn", {})
                    records.append({
                        "time": data.get("timestamp_utc") or data.get("trace", {}).get("started_at"),
                        "txn_id": txn.get("txn_id"),
                        "amount": txn.get("amount"),
                        "score": data.get("score"),
                        "decision": data.get("decision"),
                        "agent_name": data.get("agent_name", "UnknownAgent"),
                    })
            except Exception as e:
                print(f"⚠️ Skipped {path}: {e}")

if not records:
    print("⚠️ No logs found. Run some transactions first.")
    exit()

df = pd.DataFrame(records)
df["time"] = pd.to_datetime(df["time"], errors="coerce")
df = df.sort_values("time", ascending=False)

# ---------- Decision color map ----------
def decision_color(dec):
    if "REFUND" in dec: return "red"
    if "ESCALATE" in dec: return "orange"
    if "APPROVE" in dec: return "green"
    return "gray"

df["color"] = df["decision"].apply(decision_color)

# ---------- Summary statistics ----------
summary = (
    df.groupby(["agent_name", "decision"])
      .size()
      .reset_index(name="count")
      .sort_values(["agent_name", "count"], ascending=[True, False])
)
total_txn = len(df)

# ---------- Visualization 1: Pie chart by decision ----------
fig1 = px.pie(
    df,
    names="decision",
    title=f"Decision Distribution (Total {total_txn} Txns)",
    color="decision",
    color_discrete_map={"APPROVE":"green","REFUND":"red","ESCALATE":"orange"}
)

# ---------- Visualization 2: Bar chart by Agent ----------
fig2 = px.bar(
    summary,
    x="agent_name",
    y="count",
    color="decision",
    title="Decisions by Agent",
    text="count",
    color_discrete_map={"APPROVE":"green","REFUND":"red","ESCALATE":"orange"},
)
fig2.update_traces(textposition="outside")

# ---------- Visualization 3: Scatter plot of scores ----------
fig3 = px.scatter(
    df,
    x="time",
    y="score",
    color="decision",
    symbol="agent_name",
    title="Score vs Time (colored by Decision)",
    hover_data=["txn_id","amount","agent_name"],
    color_discrete_map={"APPROVE":"green","REFUND":"red","ESCALATE":"orange"},
)

# ---------- Create HTML table ----------
def color_cell(dec):
    color = decision_color(dec)
    return f'<td style="color:{color};font-weight:bold;">{dec}</td>'

rows_html = ""
for _, row in df.iterrows():
    rows_html += f"""
    <tr>
        <td>{row['time']}</td>
        <td>{row['txn_id']}</td>
        <td>{row['amount']}</td>
        <td>{row['score']:.2f}</td>
        <td>{row['agent_name']}</td>
        {color_cell(row['decision'])}
    </tr>"""

table_html = f"""
<table border="1" cellspacing="0" cellpadding="6" style="width:95%;margin:auto;border-collapse:collapse;">
<tr style="background:#333;color:white;text-align:center;">
<th>Time</th><th>Txn ID</th><th>Amount</th><th>Score</th><th>Agent</th><th>Decision</th></tr>
{rows_html}
</table>
"""

# ---------- Compose final HTML ----------
html = f"""
<html>
<head>
<title>Agentic AI Fraud Dashboard</title>
<script src="https://cdn.plot.ly/plotly-latest.min.js"></script>
<style>
body {{ font-family: Arial, sans-serif; background-color: #f5f7fa; }}
h1,h2 {{ text-align:center; color:#222; }}
.container {{ width:95%; margin:auto; }}
</style>
</head>
<body>
<h1>🧠 Agentic AI Fraud Detection Dashboard</h1>
<h2>All Agents • All Scenarios</h2>
<div class="container">
    <div id="fig1"></div>
    <div id="fig2"></div>
    <div id="fig3"></div>
</div>
{table_html}
<script>
Plotly.newPlot('fig1', {fig1.to_plotly_json()});
Plotly.newPlot('fig2', {fig2.to_plotly_json()});
Plotly.newPlot('fig3', {fig3.to_plotly_json()});
</script>
</body>
</html>
"""

pathlib.Path(OUTPUT_HTML).write_text(html, encoding="utf-8")
print(f"✅ Dashboard created: {OUTPUT_HTML}")
