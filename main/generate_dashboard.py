import json, pathlib, datetime

HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Fraud Agent Decisions</title>
<style>
  body {{ font-family: Arial, sans-serif; margin: 20px; }}
  h1 {{ color: #333; }}
  table {{ width: 100%; border-collapse: collapse; margin-top: 20px; }}
  th, td {{ padding: 10px; border: 1px solid #ddd; text-align: left; }}
  th {{ background-color: #f4f4f4; }}
  .APPROVE {{ background-color: #d4edda; }}    /* green */
  .REFUND {{ background-color: #f8d7da; }}     /* red */
  .ESCALATE {{ background-color: #fff3cd; }}   /* orange */
</style>
</head>
<body>
<h1>Fraud Agent Decisions – {date}</h1>
<table>
  <tr>
    <th>Txn ID</th>
    <th>Score</th>
    <th>Decision</th>
    <th>Analyst Explanation</th>
    <th>Customer Explanation</th>
    <th>Trace</th>
  </tr>
  {rows}
</table>
</body>
</html>
"""

ROW_TEMPLATE = """
<tr class="{decision}">
  <td>{txn_id}</td>
  <td>{score}</td>
  <td>{decision}</td>
  <td>{analyst}</td>
  <td>{customer}</td>
  <td>{trace}</td>
</tr>
"""

def generate_dashboard(log_dir="logs"):
    # latest date folder
    today = datetime.date.today().isoformat()
    path = pathlib.Path(log_dir) / today
    if not path.exists():
        print(f"No logs found for {today} in {path}")
        return

    rows_html = ""
    for file in sorted(path.glob("*.json")):
        data = json.loads(file.read_text())
        rows_html += ROW_TEMPLATE.format(
            txn_id=data["txn"].get("txn_id", ""),
            score=data.get("score", data.get("score_status", "")),
            decision=data["decision"],
            analyst=data["explanations"]["analyst"],
            customer=data["explanations"]["customer"],
            trace=" → ".join(data["trace"]),
        )

    html = HTML_TEMPLATE.format(date=today, rows=rows_html)
    outfile = pathlib.Path("dashboard.html")
    outfile.write_text(html, encoding="utf-8")
    print(f"Dashboard generated: {outfile.resolve()}")

if __name__ == "__main__":
    generate_dashboard()
