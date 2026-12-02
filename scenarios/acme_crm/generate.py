"""Generate the synthetic Acme Cloud CRM dataset (deterministic: same seed, same files).

Pure standard library, so it runs anywhere:

    python3 scenarios/acme_crm/generate.py           # (re)write data/raw/*.csv
    python3 scenarios/acme_crm/generate.py --check   # exit 1 if the committed CSVs differ

How the data is made (so you know what a model can and cannot learn from it):

- Each customer has a hidden *risk* that drifts month to month and jumps on events (an outage, a
  price increase, the internal champion leaving). Risk drives everything observable: fewer active
  users, more support tickets, lower NPS, more negative interaction notes.
- Starter customers pay monthly and can leave any month. Business and Enterprise customers sign
  yearly contracts and almost only leave at renewal, so *when* the renewal falls matters.
- Each month a customer may churn with a probability that grows with risk. Churn therefore follows
  visible warning signs, but noisily, like real life.
- `subscriptions.cancellation_reason` is only filled *after* a customer churns. It is a deliberate
  leakage trap for module 04.
"""

from __future__ import annotations

import argparse
import csv
import io
import math
import random
import sys
from datetime import date, timedelta
from pathlib import Path

SEED = 2026
N_CUSTOMERS = 1200
FIRST_MONTH = date(2025, 1, 1)
LAST_MONTH = date(2026, 12, 1)
RENEWAL_BOOST = 3.0  # extra churn log-odds in a yearly customer's renewal month
LINEAR = 1.2  # churn log-odds per unit of sustained risk
ADOPTION_CLIFF, CLIFF_BOOST = 0.45, 1.5  # below 45% active users, churn jumps
FRUSTRATION_BOOST = 1.5  # detractor (NPS <= 6) AND 4+ tickets in 3 months
OUT = Path(__file__).resolve().parent / "data" / "raw"

PLANS = {  # list price per seat per month (EUR), seat range, share of customers, base monthly churn logit
    "starter": {"price": 12, "seats": (3, 25), "share": 0.48, "base": -4.8},
    "business": {"price": 29, "seats": (20, 160), "share": 0.37, "base": -5.2},
    "enterprise": {"price": 49, "seats": (120, 1500), "share": 0.15, "base": -5.8},
}
INDUSTRIES = ["Software", "Retail", "Healthcare", "Logistics", "Finance", "Manufacturing", "Education", "Media"]
COUNTRIES = ["Spain", "Germany", "France", "Netherlands", "Italy", "United Kingdom", "Portugal", "Ireland"]
MANAGERS = ["Alex Rivera", "Sam Okafor", "Jordan Lee", "Taylor Novak", "Morgan Silva", "Casey Brandt"]
ADDONS = ["Acme Insights", "Acme Connect", "Acme Guard"]
NAME_A = [
    "Blue",
    "North",
    "Silver",
    "Bright",
    "Iron",
    "Green",
    "Clear",
    "Swift",
    "Golden",
    "Red",
    "Harbor",
    "Pine",
    "Solar",
    "Stone",
    "River",
    "Summit",
    "Coral",
    "Maple",
    "Polar",
    "Atlas",
    "Nova",
    "Cedar",
    "Echo",
    "Vertex",
]
NAME_B = [
    "fin",
    "gate",
    "wave",
    "field",
    "crest",
    "point",
    "bridge",
    "line",
    "path",
    "works",
    "forge",
    "stack",
    "view",
    "port",
    "mark",
    "leaf",
    "base",
    "light",
    "peak",
    "core",
]
NAME_C = [
    "Logistics",
    "Clinics",
    "Foods",
    "Retail",
    "Analytics",
    "Labs",
    "Systems",
    "Media",
    "Health",
    "Partners",
    "Group",
    "Studio",
    "Finance",
    "Robotics",
    "Energy",
    "Academy",
    "Motors",
    "Travel",
    "Supply",
    "Design",
]
REASONS = [
    "price",
    "missing feature",
    "moved to competitor",
    "company downsized",
    "poor adoption",
    "support experience",
    "budget cut",
    "merged with another company",
]

# Interaction note templates: (topic, tone, text). {p} = product, {n} = a number, {who} = a role.
NOTES = [
    ("onboarding", 1, "Kick-off call went well. {n} admins trained on {p}; they want a follow-up in two weeks."),
    ("onboarding", 1, "Customer finished onboarding checklist. Champion is the {who}, very engaged."),
    ("feature_request", 0, "Asked whether {p} can export dashboards to PDF on a schedule. Logged as a request."),
    ("feature_request", 0, "Requested SSO group sync for {p}. Would help their rollout to {n} more users."),
    ("billing", 0, "Question about the last invoice: {n} seats billed, they expected fewer. Explained proration."),
    ("billing", -1, "Unhappy about the price increase at renewal. Said they are reviewing all vendors this quarter."),
    ("bug", -1, "Reported that {p} reports load slowly for large workspaces. Ticket escalated to engineering."),
    ("bug", -1, "Sync errors in {p} for the third time this month. Customer frustrated, asked for a call."),
    ("outage", -1, "Impacted by the platform incident; {n} users could not log in for two hours. Sent RCA."),
    (
        "adoption",
        -1,
        "Usage is low: only a small part of the team logs in weekly. {who} says people went back to spreadsheets.",
    ),
    ("adoption", 1, "Usage growing; they rolled {p} out to two more departments."),
    ("relationship", -1, "Our champion, the {who}, has left the company. New contact not yet identified."),
    ("relationship", 1, "Quarterly business review: {who} happy with value, discussing {p} add-on."),
    ("renewal", 1, "Renewal confirmed verbally for another year, possibly adding {n} seats."),
    ("renewal", -1, "Renewal at risk: {who} asked for a discount and mentioned a competitor's offer."),
    ("support", 1, "Thanked support for the quick fix on the {p} integration."),
    ("support", -1, "Complained about slow support responses on a priority ticket (over {n} hours)."),
]
ROLES = ["Head of Operations", "IT Manager", "CFO", "Product Lead", "COO", "Data Manager", "CTO"]
NPS_COMMENTS = {
    "promoter": ["Great tool, the team loves it.", "Easy to use and support is fast.", "Saves us hours every week."],
    "passive": [
        "Good, but a bit expensive.",
        "Works, some features missing.",
        "OK overall, reporting could be faster.",
    ],
    "detractor": [
        "Too many sync problems.",
        "Hard to get the team to use it.",
        "Support takes too long.",
        "Not worth the price for us.",
    ],
}


def months() -> list[date]:
    out, d = [], FIRST_MONTH
    while d <= LAST_MONTH:
        out.append(d)
        d = date(d.year + (d.month == 12), d.month % 12 + 1, 1)
    return out


def month_end(d: date) -> date:
    nxt = date(d.year + (d.month == 12), d.month % 12 + 1, 1)
    return nxt - timedelta(days=1)


def sigmoid(x: float) -> float:
    return 1 / (1 + math.exp(-x))


def generate(rng: random.Random) -> dict[str, list[dict]]:
    """Return the tables as lists of row dicts."""
    customers, subscriptions, usage, interactions, nps = [], [], [], [], []
    used_names: set[str] = set()
    all_months = months()
    note_id = 0

    for i in range(1, N_CUSTOMERS + 1):
        cid = f"C{i:04d}"
        while True:
            name = f"{rng.choice(NAME_A)}{rng.choice(NAME_B)} {rng.choice(NAME_C)}"
            if name not in used_names:
                used_names.add(name)
                break
        plan = rng.choices(list(PLANS), weights=[p["share"] for p in PLANS.values()])[0]
        lo, hi = PLANS[plan]["seats"]
        seats = int(math.exp(rng.uniform(math.log(lo), math.log(hi))))
        signup = date(2022, 1, 1) + timedelta(days=rng.randrange(0, (date(2026, 9, 30) - date(2022, 1, 1)).days))
        discount = rng.choice([0, 0, 0, 5, 10, 15, 20]) if plan != "starter" else rng.choice([0, 0, 0, 10])
        addons = [a for a in ADDONS if rng.random() < {"starter": 0.1, "business": 0.35, "enterprise": 0.7}[plan]]
        mrr = round(seats * PLANS[plan]["price"] * (1 - discount / 100) * (1 + 0.15 * len(addons)), 2)
        industry, country = rng.choice(INDUSTRIES), rng.choice(COUNTRIES)
        manager = rng.choice(MANAGERS)

        # Hidden risk: a stable component (fit with the product) plus a random walk with event shocks.
        risk = rng.gauss(0, 0.8) + (0.35 if plan == "starter" else 0) - (0.3 if addons else 0)
        pressure = risk  # customers do not leave on a bad day: churn follows *sustained* risk
        recent_usage: list[float] = []  # last 3 months of active ratio
        recent_tickets: list[int] = []  # last 3 months of tickets
        last_score: int | None = None  # latest NPS answer
        end_date = None
        reason = None
        active_months = [m for m in all_months if m >= date(signup.year, signup.month, 1)]

        for m in active_months:
            tenure = (m.year - signup.year) * 12 + m.month - signup.month
            events: list[str] = []
            risk += rng.gauss(0, 0.12) - 0.03 * risk  # slow drift, mean-reverting: today's signals predict tomorrow
            if rng.random() < 0.025:
                risk += 0.9
                events.append("outage")
            if rng.random() < 0.02:
                risk += 1.0
                events.append("champion_left")
            if m.month == signup.month and tenure >= 12 and rng.random() < 0.3:
                risk += 0.6
                events.append("price_increase")

            active_ratio = min(1.0, max(0.02, rng.gauss(0.72 - 0.18 * risk, 0.05)))
            active_users = max(1, round(seats * active_ratio))
            tickets = sum(rng.random() < min(0.95, 0.08 * (1 + max(risk, 0)) * seats**0.25) for _ in range(6))
            recent_usage = [*recent_usage[-2:], active_ratio]
            recent_tickets = [*recent_tickets[-2:], tickets]
            usage.append(
                {
                    "customer_id": cid,
                    "month": m.isoformat(),
                    "seats": seats,
                    "active_users": active_users,
                    "sessions": round(active_users * rng.uniform(8, 22) * (1.1 - 0.1 * risk)),
                    "api_calls": round(active_users * rng.uniform(5, 60)) if "Acme Connect" in addons else 0,
                    "features_used": max(1, min(25, round(rng.gauss(12 - 2.5 * risk, 2.5)))),
                    "tickets_opened": tickets,
                }
            )

            # Interaction notes: more of them, and more negative, when risk is high.
            n_notes = sum(rng.random() < 0.12 + 0.10 * max(risk, 0) for _ in range(2)) + (1 if events else 0)
            for _ in range(n_notes):
                want_negative = rng.random() < sigmoid(1.6 * risk - 0.4) or bool(events)
                pool = [t for t in NOTES if (t[1] < 0) == want_negative]
                if "outage" in events:
                    pool = [t for t in NOTES if t[0] == "outage"]
                elif "champion_left" in events:
                    pool = [t for t in NOTES if t[0] == "relationship" and t[1] < 0]
                elif "price_increase" in events:
                    pool = [t for t in NOTES if t[0] in ("billing", "renewal") and t[1] < 0]
                topic, _tone, text = rng.choice(pool)
                note_id += 1
                interactions.append(
                    {
                        "interaction_id": f"I{note_id:05d}",
                        "customer_id": cid,
                        "date": (m + timedelta(days=rng.randrange(0, 28))).isoformat(),
                        "channel": rng.choice(["email", "call", "ticket", "meeting"]),
                        "topic": topic,
                        "author": manager if topic in ("relationship", "renewal", "onboarding") else "Support",
                        "text": text.format(
                            p=rng.choice(["Acme Workspace", *addons]), n=rng.randint(2, 40), who=rng.choice(ROLES)
                        ),
                    }
                )
                events = []  # one forced note per event

            if m.month in (3, 6, 9, 12) and rng.random() < 0.55:
                score = max(0, min(10, round(rng.gauss(8.2 - 1.6 * risk, 1.0))))
                last_score = score
                kind = "promoter" if score >= 9 else "passive" if score >= 7 else "detractor"
                nps.append(
                    {
                        "customer_id": cid,
                        "date": month_end(m).isoformat(),
                        "score": score,
                        "comment": rng.choice(NPS_COMMENTS[kind]) if rng.random() < 0.6 else "",
                    }
                )

            # Starter is billed monthly and can leave any month. Business and Enterprise sign yearly
            # contracts: they almost only leave at renewal (the last month of each contract year).
            pressure = 0.75 * pressure + 0.25 * risk
            logit = PLANS[plan]["base"] + LINEAR * pressure - (0.4 if tenure > 24 else 0)
            # Real churn is not a straight line. Two non-linear effects seen in most SaaS products:
            if sum(recent_usage) / len(recent_usage) < ADOPTION_CLIFF:  # adoption cliff: a threshold
                logit += CLIFF_BOOST
            if last_score is not None and last_score <= 6 and sum(recent_tickets) >= 4:  # interaction:
                logit += FRUSTRATION_BOOST  # many tickets only hurt when the customer is already unhappy
            if plan != "starter":
                logit += RENEWAL_BOOST if tenure % 12 == 11 else -2.5
            hazard = sigmoid(logit)
            if rng.random() < hazard:
                end_date = month_end(m)
                reason = rng.choice(REASONS[:5]) if risk > 0.5 else rng.choice(REASONS)
                break

        customers.append(
            {
                "customer_id": cid,
                "name": name,
                "industry": industry,
                "country": country,
                "signup_date": signup.isoformat(),
                "account_manager": manager,
            }
        )
        subscriptions.append(
            {
                "customer_id": cid,
                "plan": plan,
                "seats": seats,
                "addons": ";".join(addons),
                "discount_pct": discount,
                "mrr_eur": mrr,
                "start_date": signup.isoformat(),
                "end_date": end_date.isoformat() if end_date else "",
                "status": "churned" if end_date else "active",
                "cancellation_reason": reason or "",  # leakage trap: only known after churn
            }
        )

    interactions.sort(key=lambda r: (r["date"], r["interaction_id"]))
    for n, row in enumerate(interactions, 1):
        row["interaction_id"] = f"I{n:05d}"
    return {
        "customers": customers,
        "subscriptions": subscriptions,
        "monthly_usage": usage,
        "interactions": interactions,
        "nps_responses": nps,
    }


def to_csv(rows: list[dict]) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="fail if the committed CSVs are out of date")
    args = parser.parse_args()
    tables = {name: to_csv(rows) for name, rows in generate(random.Random(SEED)).items()}
    if args.check:
        stale = [
            n
            for n, text in tables.items()
            if not (OUT / f"{n}.csv").exists() or (OUT / f"{n}.csv").read_text(encoding="utf-8") != text
        ]
        if stale:
            print(f"out of date: {', '.join(stale)} — run: python3 scenarios/acme_crm/generate.py")
            return 1
        print("✓ acme_crm data is up to date")
        return 0
    OUT.mkdir(parents=True, exist_ok=True)
    for name, text in tables.items():
        (OUT / f"{name}.csv").write_text(text, encoding="utf-8")
        print(f"wrote {name}.csv ({text.count(chr(10)) - 1} rows, {len(text) // 1024} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
