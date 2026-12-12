"""Local web dashboard (stdlib http.server). Binds to localhost by default."""
import html
import json
from http.server import BaseHTTPRequestHandler, HTTPServer

from .analytics import stats
from .rates import rate_card


def _e(x):
    return html.escape(str(x if x is not None else ""))


def dashboard_html(db):
    p, s = db.profile(), stats(db)
    deal_rows = "".join(
        f"<tr><td>{_e(d['brand'])}</td><td>{_e(d['title'])}</td>"
        f"<td>{_e(d['stage'])}</td><td>₹{d['amount']:,}</td>"
        f"<td>{_e(d['deadline'] or '-')}</td></tr>" for d in db.deals())
    stage_rows = "".join(
        f"<tr><td>{_e(k)}</td><td>{v['count']}</td><td>₹{v['value']:,}</td></tr>"
        for k, v in s["by_stage"].items())
    return f"""<!doctype html><html><head><meta charset="utf-8">
<title>CollabDesk</title><style>body{{font-family:system-ui,sans-serif;
max-width:900px;margin:32px auto;color:#111}}table{{width:100%;
border-collapse:collapse;margin:16px 0}}td,th{{padding:8px;
border-bottom:1px solid #ddd;text-align:left}}
.cards{{display:flex;gap:12px}}.card{{background:#f4f4f5;border-radius:12px;
padding:16px;flex:1}}.card b{{font-size:1.4em;display:block}}</style></head>
<body><h1>CollabDesk — {_e(p.get('name') or 'Creator')}</h1>
<div class="cards">
<div class="card"><b>₹{s['open_pipeline_value']:,}</b>Open pipeline</div>
<div class="card"><b>₹{s['paid_total']:,}</b>Paid total</div>
<div class="card"><b>₹{s['unpaid_total']:,}</b>Unpaid invoices</div>
<div class="card"><b>{len(s['overdue_deliverables'])}</b>Overdue deliverables</div>
</div>
<h2>Pipeline by stage</h2>
<table><tr><th>Stage</th><th>Deals</th><th>Value</th></tr>{stage_rows}</table>
<h2>Deals</h2>
<table><tr><th>Brand</th><th>Title</th><th>Stage</th><th>Amount</th>
<th>Deadline</th></tr>{deal_rows}</table>
<p>API: <a href="/api/stats">/api/stats</a> · <a href="/api/deals">/api/deals</a>
· <a href="/api/rate-card">/api/rate-card</a></p></body></html>"""


def make_handler(db):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, body, ctype="text/html; charset=utf-8"):
            data = body.encode() if isinstance(body, str) else body
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path == "/api/stats":
                s = stats(db)
                s = {k: v for k, v in s.items()
                     if k not in ("overdue_deals", "overdue_deliverables",
                                  "unpaid_invoices")}
                self._send(json.dumps(s, indent=2), "application/json")
            elif self.path == "/api/deals":
                self._send(json.dumps(db.deals(), indent=2), "application/json")
            elif self.path == "/api/rate-card":
                self._send(json.dumps(rate_card(db.profile()), indent=2),
                           "application/json")
            else:
                self._send(dashboard_html(db))
    return H


def serve(db, host="127.0.0.1", port=8765):
    httpd = HTTPServer((host, port), make_handler(db))
    print(f"CollabDesk dashboard: http://{host}:{port}  (Ctrl+C to stop)")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
