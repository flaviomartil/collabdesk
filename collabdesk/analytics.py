"""Pipeline analytics: what's open, overdue, earned, and converting."""
from datetime import date

OPEN_STAGES = ("inbound", "negotiating", "agreed", "in_production",
               "delivered", "invoiced")


def stats(db):
    deals = db.deals()
    today = date.today().isoformat()
    by_stage = {}
    for d in deals:
        s = by_stage.setdefault(d["stage"], {"count": 0, "value": 0})
        s["count"] += 1
        s["value"] += d["amount"] or 0
    open_value = sum(v["value"] for k, v in by_stage.items() if k in OPEN_STAGES)
    paid = by_stage.get("paid", {"count": 0, "value": 0})
    lost = by_stage.get("lost", {"count": 0, "value": 0})
    decided = paid["count"] + lost["count"]
    overdue_deals = [d for d in deals if d["stage"] in OPEN_STAGES
                     and d["deadline"] and d["deadline"] < today]
    overdue_dv = [v for v in db.deliverables()
                  if v["status"] != "done" and v["due"] and v["due"] < today]
    unpaid = [i for i in db.invoices() if i["status"] != "paid"]
    monthly = {}
    for i in db.invoices():
        if i["status"] == "paid" and i["paid_on"]:
            monthly[i["paid_on"][:7]] = monthly.get(i["paid_on"][:7], 0) + i["amount"]
    return {
        "by_stage": by_stage,
        "open_pipeline_value": open_value,
        "paid_total": paid["value"],
        "win_rate_pct": round(100 * paid["count"] / decided, 1) if decided else None,
        "overdue_deals": overdue_deals,
        "overdue_deliverables": overdue_dv,
        "unpaid_invoices": unpaid,
        "unpaid_total": sum(i["amount"] for i in unpaid),
        "monthly_revenue": dict(sorted(monthly.items())),
    }
