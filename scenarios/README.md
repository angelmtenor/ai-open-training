# Scenarios

A **scenario** is a folder with a `scenario.yaml` that describes its data and documents. The labs
read the YAML instead of hard-coding paths, so the same code serves any scenario: change
`--scenario`, not the code.

| Scenario | Uses | What it is |
|---|---|---|
| [`acme_crm`](acme_crm/scenario.yaml) | data, ML, LLM, RAG, agent, evals | **CRM Copilot**, the main case study: Acme Cloud's customers, subscriptions, usage, interaction notes, NPS answers and a 15-article knowledge base |
| [`course_docs`](course_docs/scenario.yaml) | RAG, agent, evals | **Course Copilot**: "ask the course", over this repository's own lessons |

## acme_crm data

All data is **synthetic**: no real company, person or customer. It is generated deterministically
by [`acme_crm/generate.py`](acme_crm/generate.py) (standard library only, fixed seed), and the CSVs
are committed so nobody needs to run it:

| Table | Rows | Grain |
|---|---|---|
| `customers.csv` | 1,200 | one per customer: name, industry, country, signup date, account manager |
| `subscriptions.csv` | 1,200 | current contract: plan, seats, add-ons, discount, MRR, status, end date |
| `monthly_usage.csv` | ~19,100 | per customer and month (2025–2026): active users, sessions, API calls, features used, tickets |
| `interactions.csv` | ~7,600 | notes from emails, calls, tickets and meetings, with topic and free text |
| `nps_responses.csv` | ~3,500 | quarterly NPS answers (0–10) with optional comment |

**How it behaves.** Each customer has a hidden risk that drifts over time and jumps on events (an
outage, a price increase, the champion leaving). Risk shows up as fewer active users, more tickets,
lower NPS and more negative notes. Customers do not leave on one bad day: churn follows risk
that stays high for months, so the signals show up *before* the customer leaves. Starter is billed
monthly and can leave any month; Business and Enterprise sign yearly contracts and mostly leave at
renewal. Churn is not a straight line either: it jumps when fewer than ~45% of seats are active
(an adoption cliff), and many tickets hurt only when the customer is already unhappy (an
interaction). About 13–16% of active customers churn in each six-month window.

**A trap on purpose.** `subscriptions.cancellation_reason` (and `end_date`/`status`) are only known
*after* a customer churns. Using them as features is data leakage. Module 04 shows what happens.

```bash
python3 scenarios/acme_crm/generate.py           # regenerate the CSVs
python3 scenarios/acme_crm/generate.py --check   # verify the committed CSVs are current (CI runs this)
```

## Add your own scenario

Copy `acme_crm/scenario.yaml`, point it to your data and documents, and run the labs with
`--scenario your_id`. Module 17 (capstone) uses this to build a new product on the same code.
