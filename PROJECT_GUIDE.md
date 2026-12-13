# ORANZA — Marketing Intelligence Studio

**Tagline:** Smarter Campaigns. Better Decisions.

ORANZA is a local Flask application for reviewing campaign requests, generated advertising allocations, historical performance evidence, and evaluator checks. Its aim is to make decisions traceable: a user can see the client goal, budget and guardrail, the placements funded by the planner, and the evidence references included with the plan.

## Problem and objective

The project receives 500 dated requests across 30 campaigns. Each request has a remaining budget, a primary objective, a qualifying outcome, and a secondary metric that must be protected. The objective is to produce a budget plan for every request using only eligible ads, scopes, and evidence available by that request's `as_of` date.

The data in this challenge is synthetic. The web app does not call a model provider. It uses deterministic Python rules and SQLite/CSV records; it must not be described as a machine-learning system.

## Five application sections

1. **Overview** — archive counts, budget totals, campaign chart, and a form for an optional client PDF report.
2. **Campaigns & Ads** — campaign brief, request list, campaign ads, recorded allocations, and simple explanations of the planning rules.
3. **Performance** — observed deliveries, event-specific cost per outcome, A/B assignments and their observed arm outcomes, and video segment measurements.
4. **Cases & Validation** — searchable request register, plan details, citations, and budget/scope/evaluator checks.
5. **Learn My Project** — workflow diagram, source-file guide, plain-language implementation notes, and interview questions with code-based answers.

Older individual routes and data APIs remain available for compatibility; the main sidebar uses these five sections.

## Technologies

- **Python** — planner, evaluator, Flask routes, and data processing.
- **Flask** — HTML pages, JSON data endpoints, local planner/evaluator controls, CSV exports, and PDF downloads.
- **Pandas** — request CSV loading, filtering, and aggregation.
- **SQLite / `sqlite3`** — read-only access to evidence and scope records.
- **HTML, CSS, JavaScript** — page structure, styling, search, filters, and dynamic tables.
- **Bootstrap 5** — responsive layout and form controls.
- **Chart.js** — interactive browser charts.
- **ReportLab** — dynamically generated PDF reports.

## Files and datasets

### Main files

| File | Purpose |
|---|---|
| `app.py` | Root Flask application, routes, APIs, database reads, and downloads. |
| `dashboard/app.py` | Compatibility launcher for the root Flask app. |
| `code/main.py` | Builds the scored `output.csv`. |
| `code/budget_optimizer.py` | Ranks evidence-qualified candidate placements and applies caps. |
| `code/performance_analysis.py` | Selects latest reports by key and calculates rates. |
| `code/evaluation_engine.py` | Checks output structure, coverage, budget arithmetic, eligibility, caps, and citations. |
| `code/client_report.py` | Creates the customizable client PDF with tables, charts, and page footers. |
| `templates/app.html` | Shared five-section application shell. |
| `templates/analysis_report.html` | Standalone downloadable HTML portfolio/audit report. |
| `static/js/app.js` | Fetches actual Flask data and renders charts, filters, tables, and explanations. |
| `static/css/oranza.css` | ORANZA orange, cream, charcoal, green, and red application styling. |

### CSV and campaign files

- `dataset/marketing_requests.csv` has 500 scored requests. Fields include case and campaign IDs, question, evidence cutoff, deadline, budget, objective, success event, and secondary limit.
- `dataset/sample_marketing_requests.csv` and `dataset/sample_output.csv` are sample materials; they are not the scored output.
- `dataset/campaign_briefs/*.md` contains the actual campaign goals, audiences, budgets, success criteria, and constraints.
- Root `output.csv` contains the generated plan per scored request and remains separate from the source data.

### SQLite tables and relationships

Each topic is kept in its own SQLite file. The planner and web app open those databases read-only.

| Database table | Main fields and relationship |
|---|---|
| `ads.sqlite` → `ads` | `ad_id`, `campaign_id`, brand, copy, CTA, media path, source. Campaign ID links ads to a client's campaign. |
| `case_scopes.sqlite` → `case_scopes` | `scope_id`, `case_id`, market, audience, platform, channel, eligibility, and cap. Case ID links a request to allowed scopes. |
| `delivery_report.sqlite` → `delivery_report` | `delivery_id`, `scope_id`, `ad_id`, date, impressions, clicks, engagement, and spend. |
| `outcome_reports.sqlite` → `outcome_reports` | `report_id`, `delivery_id`, event, stage, count, reported date, settle date, and measurement definition. Delivery ID links outcomes to delivery. |
| `secondary_reports.sqlite` → `secondary_reports` | `report_id`, `delivery_id`, metric numerator/denominator, observation window, report and settle dates. |
| `ad_limits.sqlite` → `ad_limits` | `scope_id`, `ad_id`, effective/report dates, maximum spend or capacity, and reason. |
| `ab_tests.sqlite` → `ab_tests` | `comparison_id`, arm, `delivery_id`, assignment method, changed element, held-fixed fields, and report date. |
| `video_segment_metrics.sqlite` → `video_segment_metrics` | `segment_report_id`, `delivery_id`, start/end milliseconds, playback starts/ends, CTA clicks, and report date. |

The common join keys are `case_id`, `campaign_id`, `ad_id`, `scope_id`, and `delivery_id`. Outcome and secondary reports attach to a delivery; a case scope joins the request to its allowed market and placement context.

## Planner and business rules

`code/main.py` reads the request and uses `as_of` as the evidence cutoff. It loads eligible scopes, campaign-owned ads, deliveries, latest outcome and secondary reports, and applicable spending limits. Reports dated after the cutoff are not used. Outcomes and secondary values still settling after the cutoff are not treated as confirmed.

`code/budget_optimizer.py` requires a positive settled outcome and a measured secondary metric that satisfies the request's `<=` or `>=` rule. It ranks the remaining candidates as follows:

- `cost_per_outcome`: lower observed delivery spend divided by settled qualifying outcomes ranks first.
- `max_confirmed_outcomes`: higher settled outcome counts rank first.
- `net_value`: where signed value information exists, projected contribution is calculated as `floor(request budget × outcomes / observed spend) × (value − incentive) − request budget`. Non-positive or unsupported projected contribution is not funded.

The allocator then limits the assignment by remaining request budget, scope caps, and ad-specific caps. For net-value requests it considers one top candidate. Unused budget remains unallocated. These are historical evidence heuristics, not a causal media-response curve.

### Performance calculations

`code/performance_analysis.py` selects the latest record for a key (for example, delivery plus event) at or before the cutoff. A rate is `100 × numerator / denominator` when a denominator is available. In the web performance report, cost per outcome is `delivery spend / settled count` for one named event. Events stay separate; CPO means cost per order only when the event describes an order.

### A/B tests, video, forecast, fatigue, and risk

- A/B data contains assigned arms and the changed/held-fixed design fields. The interface reports descriptive outcomes by arm and may identify a lower observed cost for a comparable event. It does **not** calculate statistical significance or prove causality.
- Video records show starts, ends, and CTA clicks per time segment; these are observed counts.
- `code/forecasting.py` returns no estimate with fewer than five observations. At five or more, it returns an arithmetic historical mean, not a causal or budget-response forecast.
- Creative fatigue is a web-only descriptive CTR screen: at least four daily points, at least 1,000 impressions in each half, and a 20% decline threshold. It is not proof of fatigue.
- Risk detection is rule-based (for example, missing outcomes, missing secondary evidence, or spend beyond budget). It is not an AI risk model.

## Evaluation and evidence

`code/evaluation_engine.py` checks header and JSON shape, exact request coverage, duplicate IDs, budget reconciliation, eligible scopes, campaign ads, scope caps, nonnegative allocations, and citations for funded plans. It writes `code/evaluation/evaluation.md` and a usage report. A PASS means those coded checks pass; it is not proof of campaign success.

Plans carry `evidence_refs_json` with source IDs and short descriptions. Case review pages show these references so a reviewer can trace the records behind a recommendation. The application does not fill missing values with invented evidence.

## System architecture and workflow

```text
CSV requests + campaign briefs + SQLite evidence
                    ↓
        Python/Pandas input processing
                    ↓
        Evidence cutoff and eligibility checks
                    ↓
       Deterministic budget allocation rules
                    ↓
      Cap checks and budget reconciliation
                    ↓
 Historical performance, A/B, and video views
                    ↓
       Evidence references and evaluation
                    ↓
 Flask dashboard + CSV + client PDF report
```

Flask serves the page shell and JSON routes. Browser JavaScript calls those routes to render filtered tables and charts. The PDF route filters the same request and output records by campaign and request evidence date, then uses ReportLab to create a multi-page PDF. Client name, campaign, date range, and included report sections come from the form. The PDF includes methodology and limitations. The HTML analysis report remains available separately.

## Run the project

From the repository root:

```powershell
python -m pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:5000/` and start at **Overview**. To regenerate the official scored output and evaluation:

```powershell
python code/main.py
python code/evaluation_engine.py
```

The Overview page's **Export client report** form generates a PDF download. Select a client name, campaign, optional request date range, and sections. The Cases & Validation page and campaign workspace each provide CSV downloads. Source datasets and SQLite files are not edited by the dashboard.

## Advantages and limitations

The application is local, deterministic, and auditable; it records source references and preserves unallocated budget when evidence or limits do not support spending. The supplied challenge data is synthetic. The allocator is not a causal optimization model; A/B results are descriptive; forecasts are historical means; and evaluator verdicts cover coded constraints rather than business impact. Human review is still needed before a real campaign is booked.
