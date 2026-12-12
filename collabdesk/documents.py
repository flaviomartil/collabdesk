"""Invoice math (GST), UPI payment link, printable invoice + media-kit HTML."""
import html
import urllib.parse


def invoice_totals(amount, gst_rate=18, intra_state=True):
    """Return GST breakdown. intra_state -> CGST+SGST, else IGST."""
    gst = round(amount * gst_rate / 100, 2)
    if intra_state:
        half = round(gst / 2, 2)
        return {"subtotal": amount, "cgst": half, "sgst": round(gst - half, 2),
                "igst": 0, "gst_total": gst, "total": round(amount + gst, 2)}
    return {"subtotal": amount, "cgst": 0, "sgst": 0, "igst": gst,
            "gst_total": gst, "total": round(amount + gst, 2)}


def upi_link(upi_id, name, amount, note=""):
    """Standard UPI deep link (works with GPay/PhonePe/Paytm QR scanners)."""
    params = {"pa": upi_id, "pn": name, "am": f"{amount:.2f}", "cu": "INR"}
    if note:
        params["tn"] = note
    return "upi://pay?" + urllib.parse.urlencode(params)


def _e(x):
    return html.escape(str(x or ""))


def invoice_html(profile, deal, invoice, intra_state=True):
    t = invoice_totals(invoice["amount"], invoice["gst_rate"], intra_state)
    pay = ""
    if profile.get("upi_id"):
        link = upi_link(profile["upi_id"], profile.get("name", ""),
                        t["total"], invoice["number"])
        pay = f'<p>Pay via UPI: <a href="{_e(link)}">{_e(profile["upi_id"])}</a></p>'
    gst_rows = (f"<tr><td>CGST</td><td>₹{t['cgst']:,.2f}</td></tr>"
                f"<tr><td>SGST</td><td>₹{t['sgst']:,.2f}</td></tr>"
                if intra_state else
                f"<tr><td>IGST</td><td>₹{t['igst']:,.2f}</td></tr>")
    return f"""<!doctype html><html><head><meta charset="utf-8">
<title>{_e(invoice['number'])}</title>
<style>body{{font-family:system-ui,sans-serif;max-width:720px;margin:40px auto;color:#111}}
table{{width:100%;border-collapse:collapse}}td{{padding:8px;border-bottom:1px solid #ddd}}
.total{{font-weight:700;font-size:1.2em}}</style></head><body>
<h1>Invoice {_e(invoice['number'])}</h1>
<p><b>From:</b> {_e(profile.get('name'))} ({_e(profile.get('handle'))})
{f"<br>GSTIN: {_e(profile['gstin'])}" if profile.get('gstin') else ''}
<br><b>To:</b> {_e(deal.get('brand'))}<br>
<b>Issued:</b> {_e(invoice['issued'])} &nbsp; <b>Due:</b> {_e(invoice.get('due') or '-')}</p>
<table><tr><td>{_e(deal['title'])}</td><td>₹{t['subtotal']:,.2f}</td></tr>
{gst_rows}
<tr class="total"><td>Total</td><td>₹{t['total']:,.2f}</td></tr></table>
{pay}<p><small>Generated with CollabDesk. This is a billing document, not tax advice — verify GST treatment (SAC, place of supply, reverse charge) with your CA before filing.</small></p></body></html>"""


def mediakit_html(profile, card):
    rows = "".join(
        f"<tr><td>{_e(r['deliverable'].replace('_', ' ').title())}</td>"
        f"<td>₹{r['low']:,}</td><td><b>₹{r['fair']:,}</b></td>"
        f"<td>₹{r['high']:,}</td></tr>" for r in card)
    return f"""<!doctype html><html><head><meta charset="utf-8">
<title>{_e(profile.get('name'))} — Media Kit</title>
<style>body{{font-family:system-ui,sans-serif;max-width:760px;margin:40px auto;color:#111}}
.stats{{display:flex;gap:16px}}.stat{{background:#f4f4f5;border-radius:12px;padding:16px;flex:1}}
.stat b{{font-size:1.5em;display:block}}table{{width:100%;border-collapse:collapse}}
td,th{{padding:8px;border-bottom:1px solid #ddd;text-align:left}}</style></head><body>
<h1>{_e(profile.get('name'))}</h1>
<p>{_e(profile.get('handle'))} · {_e(profile.get('platform'))} ·
{_e(profile.get('niche'))} · {_e(profile.get('city'))}</p>
<p>{_e(profile.get('bio'))}</p>
<div class="stats">
<div class="stat"><b>{profile.get('followers', 0):,}</b>Followers</div>
<div class="stat"><b>{profile.get('avg_views', 0):,}</b>Avg views</div>
<div class="stat"><b>{profile.get('engagement_rate', 0)}%</b>Engagement</div></div>
<h2>Rate card (INR)</h2>
<table><tr><th>Deliverable</th><th>From</th><th>Standard</th><th>Premium</th></tr>
{rows}</table>
<p>Contact: {_e(profile.get('email'))} · Rates are indicative; final quote
depends on brief, usage rights and timeline. Generated with CollabDesk.</p>
</body></html>"""
