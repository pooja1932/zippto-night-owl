"""Local intent routing and read-only SQL/analytics answers for Ask the Data.

Only developer-defined aggregate SELECT queries ever reach SQLite (query_only=ON).
"""
from collections import Counter
from datetime import date
from math import log, sqrt
from pathlib import Path
import re
import runpy
import pandas as pd
import streamlit as st
from design import inr, pct, num

# Bump whenever chat response schema changes so stale session history is cleared.
SCHEMA_VERSION = 2

METRICS = {
    'orders': ('Delivered orders', 'count(*)'),
    'gmv': ('GMV', 'round(sum(gmv), 2)'),
    'net': ('Net GMV', 'round(sum(gmv-refund), 2)'),
    'aov': ('Average order value', 'round(avg(gmv), 2)'),
    'time': ('On-time delivery', 'round(100*avg(timely), 4)'),
    'refund': ('Refund rate', 'round(100*sum(refund)/sum(gmv), 4)'),
    'share': ('Night share', 'round(100*avg(hr<4), 4)'),
    'margin': ('Contribution / order', 'round(sum(cm)/sum(n), 2)'),
    'total_margin': ('Total contribution', 'round(sum(cm), 2)'),
    'repeat': ('Repeat customer rate', 'round(100*avg(freq>=2), 4)'),
}

EXAMPLES = {
    'margin': [
        'contribution margin per order',
        'profit loss losing money profitable profitability negative worst best loss making',
        'earn per order unit economics',
    ],
    'total_margin': [
        'total night loss total profit total contribution overall loss overall margin',
        'how much money lost overall total loss',
    ],
    'orders': [
        'orders delivered count order volume demand deliveries',
        'number of orders how many orders',
    ],
    'aov': ['aov average order value basket size ticket size'],
    'refund': ['refund rate refunds refunded percentage money back'],
    'repeat': ['repeat rate returning customers repeat buyers retention'],
    'time': ['on time delivery punctuality ontime sla percentage timely'],
    'net': ['net gmv after refunds sales revenue net'],
    'gmv': ['gmv gross merchandise value total sales'],
    'share': ['night share percentage of orders at night share of night orders'],
}

CITIES = {
    'bengaluru': 'Bengaluru',
    'bangalore': 'Bengaluru',
    'blr': 'Bengaluru',
    'mumbai': 'Mumbai',
    'bombay': 'Mumbai',
    'bom': 'Mumbai',
    'hyderabad': 'Hyderabad',
    'hyd': 'Hyderabad',
    'gurugram': 'Gurugram',
    'gurgaon': 'Gurugram',
    'ggn': 'Gurugram',
}

UNSUPPORTED_CITIES = {'delhi', 'pune', 'chennai', 'kolkata', 'noida', 'jaipur', 'ahmedabad', 'kochi'}

SUGGESTIONS_DEFAULT = [
    'Night forecast',
    'Which city is losing the most money?',
    'Compare day and night margins',
    'Free delivery impact',
    'Night repeat rate',
    'Should Zippto continue night delivery?',
]

FORECAST_SQL = (
    "SELECT date(ist,'weekday 0','-6 days') AS monday, count(*) AS orders "
    "FROM launch WHERE hr<4 GROUP BY monday ORDER BY monday"
)

SQL_INJECTION_RE = re.compile(
    r'(\b(?:select|drop|delete|insert|update|alter|create|truncate|pragma|attach|replace|union)\b'
    r'\s+(?:\*|\w+\s+(?:from|table|into|database|set)\b|from\b|table\b|into\b))'
    r'|(;\s*(?:select|drop|delete|insert|update))'
    r'|(--|/\*)',
    re.IGNORECASE,
)

CLEAN_SQL_INFO = (
    "SELECT count(*)-count(DISTINCT order_id) AS duplicates FROM raw;\n"
    "SELECT count(*) FROM raw WHERE created_at LIKE '%Z';"
)


def words(text: str) -> list[str]:
    """Lowercase and split text into alphanumeric tokens for local matching."""
    return re.findall(r'[a-z0-9]+', (text or '').lower())


def _normalize(text: str) -> str:
    return ' '.join(words(text))


def classify(text: str) -> str | None:
    """Match a user question to a metric key using local TF-IDF cosine similarity.

    Avoids any external LLM/API dependency and returns ``None`` when the best
    similarity score falls below ``0.24`` so unsupported questions are rejected
    rather than mapped to an arbitrary metric.
    """
    docs = [(k, words(t)) for k, items in EXAMPLES.items() for t in items]
    df = Counter(w for _, doc in docs for w in set(doc))

    def vector(tokens):
        v = {w: log((len(docs) + 1) / (df[w] + 1)) + 1 for w in tokens if w in df}
        length = sqrt(sum(x * x for x in v.values())) or 1
        return {w: x / length for w, x in v.items()}

    q = vector(words(text))
    score, label = max(
        (sum(q.get(w, 0) * v for w, v in vector(d).items()), k)
        for k, d in docs
    )
    return label if score >= 0.24 else None


@st.cache_resource
def database():
    """Return a cached read-only copy of the cleaned SQLite database.

    ``PRAGMA query_only=ON`` enforces read-only access at the database engine
    level as defense-in-depth alongside template-only SQL generation.
    """
    import sqlite3
    source = runpy.run_path(str(Path(__file__).with_name('analysis.py')))['db']
    db = sqlite3.connect(':memory:', check_same_thread=False)
    source.backup(db)
    source.close()
    db.execute('PRAGMA query_only=ON')
    return db


@st.cache_data
def _experiment_summary():
    from experiment import calculate
    return calculate()


def _unrounded_q12():
    """Return unrounded ``(free_rate, control_rate, lift_pct)`` for Q12.

    Uses ``LEFT JOIN`` from ``assignment`` so zero-order assigned users remain
    in each denominator, and skips SQL rounding so callers never round an
    already-rounded percentage (e.g., ``14.8549978%`` -> ``14.85%``, not ``14.86%``).
    """
    sql = """
    WITH rates_by_group AS (
      SELECT experiment_group, 1.0*count(l.order_id)/count(DISTINCT a.customer_id) AS rate
      FROM assignment a LEFT JOIN launch l ON a.customer_id=l.customer_id AND l.hr<4
      GROUP BY experiment_group)
    SELECT f.rate, c.rate, 100.0*(f.rate/c.rate-1)
    FROM rates_by_group f CROSS JOIN rates_by_group c
    WHERE f.experiment_group='free_delivery' AND c.experiment_group='control'
    """
    return database().execute(sql).fetchone()


def _format_metric(key: str, value) -> str:
    if key in ('margin', 'aov'):
        return inr(value, 2)
    if key in ('total_margin', 'gmv', 'net'):
        return inr(value, 2)
    if key in ('time', 'refund', 'share', 'repeat'):
        return pct(value, 2)
    return num(value, 0)


def _format_table_value(col_name: str, value) -> str:
    if isinstance(value, str):
        return value
    if value is None:
        return '—'
    lower = col_name.lower()
    if '₹' in col_name or any(t in lower for t in ('margin', 'contribution', 'gmv', 'aov', 'loss', 'profit')):
        return inr(value, 2)
    if '%' in col_name or 'rate' in lower or 'share' in lower or 'on-time' in lower or 'lift' in lower:
        return pct(value, 2)
    if 'orders' in lower or 'rows' in lower or 'count' in lower or 'customers' in lower:
        return num(value, 0)
    if isinstance(value, float):
        return f'{value:,.4f}'.rstrip('0').rstrip('.')
    return str(value)


def _is_forecast_intent(s: str, tokens: set[str]) -> bool:
    if tokens & {'forecast', 'forecasts', 'forecasting', 'predict', 'predicted', 'prediction', 'predictions', 'projection', 'projections', 'expected', 'future', 'upcoming'}:
        if tokens & {'night', 'nights', 'demand', 'order', 'orders', 'week', 'weeks', 'month', 'next', 'four', '4', 'forecast', 'predict', 'prediction', 'future'}:
            # Exclude pure past questions mentioning "expected" like "expected refund"
            if not (tokens & {'refund', 'refunds', 'on', 'time', 'repeat', 'margin', 'experiment', 'waiver'} and 'forecast' not in tokens and 'predict' not in tokens):
                return True
    phrases = (
        'next 4 weeks',
        'next four weeks',
        'next month',
        'coming weeks',
        'four week demand',
        '4 week demand',
    )
    return any(p in s for p in phrases)


def _is_why_loss_intent(s: str, tokens: set[str]) -> bool:
    return bool(
        ('why' in tokens and tokens & {'losing', 'loss', 'losses', 'negative', 'unprofitable', 'lose', 'money', 'margin', 'night'})
        or any(p in s for p in ('drivers of night loss', 'loss drivers', 'cost breakdown', 'breakdown of night cost', 'where does each rupee go', 'unit economics breakdown', 'why are nights losing', 'why night orders lose'))
    )


def _is_recommendation_intent(s: str, tokens: set[str]) -> bool:
    return bool(
        any(p in s for p in (
            'should zippto continue',
            'should we continue',
            'should zippto keep',
            'continue night delivery',
            'keep night delivery',
            'stop night delivery',
            'shut down night',
            'pause expansion',
            'business recommendation',
            'recommendation',
            'what should zippto do',
            'what should we do',
            'next steps',
            'action plan',
            'expand night',
        ))
        or ('should' in tokens and tokens & {'continue', 'expand', 'stop', 'keep', 'pause', 'night'})
    )


def _is_experiment_intent(s: str, tokens: set[str]) -> bool:
    return bool(
        tokens & {'experiment', 'waiver', 'ab', 'randomization', 'randomized', 'srm', 'conversion'}
        or ('free' in tokens and tokens & {'delivery', 'fee', 'control', 'impact', 'lift', 'offer'})
        or ('control' in tokens and tokens & {'group', 'free', 'compare', 'vs', 'versus'})
        or 'did free delivery pay off' in s
        or 'fee waiver' in s
    )


def _is_data_quality_intent(s: str, tokens: set[str]) -> bool:
    return bool(
        tokens & {'duplicate', 'duplicates', 'dedup', 'deduplicated', 'utc', 'timezone', 'cleaned', 'cleaning', 'audit', 'test', 'cancelled', 'canceled', 'alias', 'aliases', 'spelling'}
        or 'data quality' in s
        or 'how many raw' in s
    )


def _build_forecast_response(previous=None) -> dict:
    from growth import load_bonus, forecast

    *_, weekly = load_bonus()
    scores, tests, out = forecast(weekly)
    model = scores.index[0]
    mae = float(scores.loc[model, 'Mean MAE'])
    total = int(out['Forecast'].sum())
    per_week = int(out['Forecast'].iloc[0])
    start_dt = out.index[0]
    end_dt = out.index[-1] + pd.Timedelta(days=6)
    last_obs_dt = weekly.index[-1] + pd.Timedelta(days=6)
    today = date.today()
    today_note = (
        f"Because the dataset ends on {last_obs_dt.strftime('%d %b %Y')}, this four-week planning window "
        f"({start_dt.strftime('%d %b %Y')} – {end_dt.strftime('%d %b %Y')}) immediately follows the observed history "
        f"— it is not a forecast starting from today ({today.strftime('%d %b %Y')})."
    )
    rows = [
        (dt.strftime('%d %b %Y'), (dt + pd.Timedelta(days=6)).strftime('%d %b %Y'), int(val))
        for dt, val in out['Forecast'].items()
    ]
    summary = (
        f"Across the four weeks following the dataset (**{start_dt.strftime('%d %b')} – {end_dt.strftime('%d %b %Y')}**), "
        f"Zippto is projected to see **{total:,} night orders** (~**{per_week:,} orders per week**) using the "
        f"**{model}** baseline, which achieved the lowest rolling validation MAE of **{mae:,.1f} orders/week**."
    )
    methodology = (
        "Reuses `growth.load_bonus()` and `growth.forecast()`. The SQL query extracts weekly night deliveries "
        "(00:00–03:59 IST) for all four cities. Python evaluates three baselines (Last week, Recent four-week average, "
        "All available average) using expanding-window rolling cutoffs (weeks 4–7) with equal weight across horizons H1–H4."
    )
    limitations = (
        f"{today_note} Only eight weeks of launch history and one full four-week test window are available, "
        "so validation error may be optimistic and assumes no change in store coverage, holidays, or promotions."
    )
    return {
        'status': 'ok',
        'intent': 'forecast',
        'title': f'Night demand forecast · {start_dt.strftime("%d %b")} – {end_dt.strftime("%d %b %Y")}',
        'summary': summary,
        'metric': {'label': 'Predicted 4-week total', 'value': f'{total:,} orders'},
        'columns': ['Week starting', 'Week ending', 'Predicted orders'],
        'rows': [(d.strftime('%d %b %Y'), int(v)) for d, v in out['Forecast'].items()],
        'display_rows': rows,
        'display_columns': ['Week starting', 'Week ending', 'Predicted orders'],
        'extra_metrics': [
            ('Orders / week', f'{per_week:,}'),
            ('Selected model', model),
            ('Validation MAE', f'{mae:,.1f}'),
        ],
        'sql': FORECAST_SQL,
        'methodology': methodology,
        'limitations': limitations,
        'chart': ('forecast', weekly, out['Forecast']),
        'link': ('pages/5_Night_Forecast.py', 'Open Night Forecast page'),
        'context': ('orders', [], 'Night', False),
        'suggestions': ['Why are night orders losing money?', 'Which city is losing the most money?', 'Should Zippto continue night delivery?'],
    }


def _build_why_loss_response() -> dict:
    from audit_metrics import metrics

    _, _, _, frame, stores, days, cost, active = metrics()
    totals = frame.groupby('band').sum(numeric_only=True)
    unit = totals.div(totals['orders'], axis=0)
    night = unit.loc['Night']
    day = unit.loc['Day']
    total_fixed = float(totals.loc['Night', 'store_cost'])
    total_night_cm = float(totals.loc['Night', 'contribution'])

    rows = [
        ('Average order value (GMV)', round(float(night['GMV']), 2), round(float(day['GMV']), 2)),
        ('Less: Discounts', -round(float(night['discount']), 2), -round(float(day['discount']), 2)),
        ('Goods margin (22% of net GMV)', round(float(night['goods_margin']), 2), round(float(day['goods_margin']), 2)),
        ('Add: Delivery fees', round(float(night['fees']), 2), round(float(day['fees']), 2)),
        ('Less: Rider cost', -round(float(night['rider']), 2), -round(float(day['rider']), 2)),
        ('Less: Packaging', -round(float(night['packaging']), 2), -round(float(day['packaging']), 2)),
        ('Before store costs', round(float(night['variable_margin']), 2), round(float(day['variable_margin']), 2)),
        ('Less: Fixed night store cost', -round(float(night['store_cost']), 2), -round(float(day['store_cost']), 2)),
        ('Contribution per order', round(float(night['contribution']), 2), round(float(day['contribution']), 2)),
    ]
    summary = (
        f"Night orders lose **{inr(night['contribution'], 2)} per order** (**{inr(total_night_cm, 0)}** total) for two combined reasons: "
        f"(1) **fixed dark-store costs** add **{inr(night['store_cost'], 2)}/order** "
        f"({stores} stores × {days} nights × {inr(cost, 0)} = {inr(total_fixed, 0)}), and "
        f"(2) **thinner variable economics** leave only **{inr(night['variable_margin'], 2)}/order** before store costs "
        f"(vs **{inr(day['variable_margin'], 2)}** during the day) due to smaller baskets ({inr(night['GMV'], 2)} vs {inr(day['GMV'], 2)}) "
        f"and higher night rider payouts ({inr(night['rider'], 2)} vs {inr(day['rider'], 2)})."
    )
    sql = (
        "SELECT band, round(sum(before_store)/count(*), 2) AS before_store, "
        "round(sum(cm)/sum(n), 2) AS contribution_per_order "
        "FROM margins JOIN launch USING(city, band) GROUP BY band"
    )
    return {
        'status': 'ok',
        'intent': 'loss_drivers',
        'title': 'Why night orders are losing money · Per-order economics',
        'summary': summary,
        'metric': {'label': 'Night contribution / order', 'value': inr(night['contribution'], 2)},
        'extra_metrics': [
            ('Before store costs', inr(night['variable_margin'], 2)),
            ('Fixed store cost / order', inr(-night['store_cost'], 2)),
            ('Total night contribution', inr(total_night_cm, 0)),
        ],
        'columns': ['Line item', 'Night (₹)', 'Day (₹)'],
        'rows': rows,
        'display_columns': ['Line item', 'Night (₹ / order)', 'Day (₹ / order)'],
        'display_rows': [(a, inr(b, 2), inr(c, 2)) for a, b, c in rows],
        'sql': (Path(__file__).parent / 'sql' / 'q06.sql').read_text(encoding='utf8'),
        'methodology': (
            "Reuses `audit_metrics.metrics()`. Revenue is 22% of (GMV − discount) plus delivery fee, "
            "minus rider cost, packaging, and enabled-store fixed charges across all 56 nights."
        ),
        'limitations': "All 896 enabled store-nights had deliveries in v1.1. Refunds are tracked separately in Net GMV.",
        'chart': None,
        'link': ('pages/3_Unit_Economics.py', 'Open Unit Economics page'),
        'context': ('margin', [], 'Night', False),
        'suggestions': ['Which city is losing the most money?', 'What is the total night loss?', 'Free delivery impact'],
    }


def _build_experiment_response(previous=None) -> dict:
    c, f, srm, res = _experiment_summary()
    sql = (Path(__file__).parent / 'sql' / 'q12.sql').read_text(encoding='utf8')
    q12_row = database().execute(sql).fetchone()
    # Calculate percentage lift from unrounded rates to avoid double rounding.
    free_rate, ctrl_rate, lift_pct = _unrounded_q12()

    conv = res.iloc[1]
    orders = res.iloc[2]
    aov = res.iloc[3]
    var_cm = res.iloc[4]
    full_cm = res.iloc[5]
    trend = res.iloc[6]

    summary = (
        f"Free delivery lifted night order volume by **{pct(lift_pct, 2, signed=True)}** "
        f"(**{free_rate:.4f}** vs **{ctrl_rate:.4f}** orders per assigned user; p < 0.001), "
        f"but **reduced before-store contribution by {inr(var_cm['Difference'], 2)} per assigned user** "
        f"(95% CI: {inr(var_cm['95% low'], 2)} to {inr(var_cm['95% high'], 2)}). "
        f"Conversion change ({conv['Difference']:+.2f} pp) and AOV change ({inr(aov['Difference'], 2)}) "
        f"have confidence intervals that include zero, and the weekly gap shrank between weeks 1–4 and weeks 5–8 "
        f"({trend['Difference']:+.4f} orders/user/week)."
    )
    rows = [
        (r['Measure'], float(r['Control']), float(r['Free delivery']), float(r['Difference']),
         f"{r['95% low']:.4f} to {r['95% high']:.4f}", '<0.001' if r['p'] < 0.001 else f"{r['p']:.3f}")
        for _, r in res.iloc[:7].iterrows()
    ]
    return {
        'status': 'ok',
        'intent': 'experiment',
        'title': 'Experiment · Free delivery vs Control (42,000 assigned users)',
        'summary': summary,
        'metric': {'label': 'Night order lift', 'value': pct(lift_pct, 2, signed=True)},
        'extra_metrics': [
            ('Before store / user', inr(var_cm['Difference'], 2, signed=True)),
            ('Control / user', f'{ctrl_rate:.4f}'),
            ('Free delivery / user', f'{free_rate:.4f}'),
        ],
        'columns': ['Free / user', 'Control / user', 'Lift (%)'],
        'rows': [q12_row],
        'display_columns': ['Measure', 'Control', 'Free delivery', 'Difference', '95% CI', 'p-value'],
        'display_rows': [
            (m, f'{a:.4f}', f'{b:.4f}', f'{d:+.4f}', ci, p) for m, a, b, d, ci, p in rows
        ],
        'sql': sql,
        'methodology': (
            f"Reuses `experiment.calculate()` and Q12 SQL. Two-sided normal tests over Control ({c:,}) "
            f"and Free delivery ({f:,}) users (50/50 split check p = {srm:.3f}), including zero-order assignments."
        ),
        'limitations': (
            "The experiment tests the free-delivery fee waiver only, not whether to keep stores open at night. "
            "Allocated margin links customers sharing the same store-night fixed cost, so use before-store contribution for fee decisions."
        ),
        'chart': ('lines', res.iloc[7:].set_index('Measure')[['Control', 'Free delivery']]),
        'link': ('pages/1_Experiment.py', 'Open Experiment page'),
        'context': None,
        'suggestions': ['Should Zippto continue night delivery?', 'Compare day and night margins', 'Night forecast'],
    }


def _build_recommendation_response() -> dict:
    from audit_metrics import metrics
    from growth import load_bonus, forecast

    _, _, _, frame, stores, days, cost, _ = metrics()
    totals = frame.groupby('band').sum(numeric_only=True)
    unit = totals.div(totals['orders'], axis=0)
    night_cm = float(unit.loc['Night', 'contribution'])
    day_cm = float(unit.loc['Day', 'contribution'])
    night_total = float(totals.loc['Night', 'contribution'])
    night_by_city = frame[frame['band'] == 'Night'].copy()
    night_by_city['margin_per_order'] = night_by_city['contribution'] / night_by_city['orders']
    night_by_city = night_by_city.sort_values('margin_per_order')
    worst = night_by_city.iloc[0]
    best = night_by_city.iloc[-1]

    _, _, _, res = _experiment_summary()
    var_diff = float(res.iloc[4]['Difference'])
    lift = float(res.iloc[2]['Difference'] / res.iloc[2]['Control'] * 100)

    *_, weekly = load_bonus()
    _, _, out = forecast(weekly)
    fc_total = int(out['Forecast'].sum())

    summary = (
        f"**Recommendation: Pause expansion, end blanket free delivery, and fix unit economics before scaling.**\n\n"
        f"- **Economics:** Night orders average **{inr(night_cm, 2)}** ({inr(night_total, 0)} total) vs **{inr(day_cm, 2)}** during the day.\n"
        f"- **City focus:** Start with **{worst['city']}** ({inr(worst['margin_per_order'], 2)}/order); "
        f"**{best['city']}** is closest to break-even ({inr(best['margin_per_order'], 2)}/order).\n"
        f"- **Fee waiver:** Free delivery grew orders by **+{lift:.2f}%** but lowered before-store contribution by **{inr(var_diff, 2)}/user** — keep standard fees and test narrower minimum-order offers.\n"
        f"- **Near-term demand:** Forecast predicts **~{fc_total:,} night orders** over the next four weeks post-dataset, so focus on basket size, delivery fees, and store hours rather than volume alone."
    )
    city_rows = [
        (r['city'], int(r['orders']), inr(r['contribution'], 0), inr(r['margin_per_order'], 2))
        for _, r in night_by_city.iterrows()
    ]
    return {
        'status': 'ok',
        'intent': 'recommendation',
        'title': 'Business recommendation · Pause expansion & end blanket fee waiver',
        'summary': summary,
        'metric': {'label': 'Night margin / order', 'value': inr(night_cm, 2)},
        'extra_metrics': [
            ('Worst city', f"{worst['city']} ({inr(worst['margin_per_order'], 2)})"),
            ('Closest to break-even', f"{best['city']} ({inr(best['margin_per_order'], 2)})"),
            ('Free delivery / user', inr(var_diff, 2, signed=True)),
        ],
        'columns': ['City', 'Night orders', 'Total contribution (₹)', 'Margin / order (₹)'],
        'rows': [(r['city'], int(r['orders']), round(float(r['contribution']), 2), round(float(r['margin_per_order']), 2)) for _, r in night_by_city.iterrows()],
        'display_columns': ['City', 'Night orders', 'Total contribution', 'Margin / order'],
        'display_rows': city_rows,
        'sql': (Path(__file__).parent / 'sql' / 'q06.sql').read_text(encoding='utf8'),
        'methodology': (
            "Synthesizes live metrics from `audit_metrics.metrics()`, `experiment.calculate()`, and `growth.forecast()`. "
            "No numbers are hardcoded."
        ),
        'limitations': (
            "Eight weeks of launch data cannot measure long-term customer lifetime value or holiday spikes. "
            "Re-evaluate city-level profitability after restoring standard delivery fees or adjusting night store schedules."
        ),
        'chart': None,
        'link': ('pages/3_Unit_Economics.py', 'Review Unit Economics'),
        'context': ('margin', [], 'Night', True),
        'suggestions': ['Why are night orders losing money?', 'Free delivery impact', 'Night forecast'],
    }


def _build_data_quality_response(tokens: set[str]) -> dict:
    from audit_metrics import metrics

    audit, changes, matched, frame, *_ = metrics()
    q10 = database().execute((Path(__file__).parent / 'sql' / 'q10.sql').read_text(encoding='utf8')).fetchone()[0]
    q11 = database().execute((Path(__file__).parent / 'sql' / 'q11.sql').read_text(encoding='utf8')).fetchone()[0]
    q01 = database().execute((Path(__file__).parent / 'sql' / 'q01.sql').read_text(encoding='utf8')).fetchone()[0]
    raw_total = int(audit['Before'].iloc[0])

    if tokens & {'duplicate', 'duplicates', 'dedup', 'deduplicated'}:
        summary = f"Cleaning removed **{q10:,} duplicate order rows** (out of {raw_total:,} raw rows) after normalizing city spellings and converting UTC timestamps to IST."
        metric = {'label': 'Duplicate rows removed', 'value': f'{q10:,}'}
        sql = (Path(__file__).parent / 'sql' / 'q10.sql').read_text(encoding='utf8')
        rows = [(q10,)]
        cols = ['Duplicate rows']
    elif 'utc' in tokens or 'timezone' in tokens:
        summary = f"**{q11:,} raw rows** carried UTC timestamps (`Z` suffix), and **{changes:,}** of them crossed the 04:00 IST day/night boundary after adding +5h30m."
        metric = {'label': 'Raw UTC rows', 'value': f'{q11:,}'}
        sql = (Path(__file__).parent / 'sql' / 'q11.sql').read_text(encoding='utf8')
        rows = [(q11,)]
        cols = ['Raw UTC rows']
    else:
        summary = (
            f"From **{raw_total:,} raw rows**, cleaning produced **{q01:,} delivered orders** across all 16 weeks "
            f"(**{int(frame['orders'].sum()):,}** since launch). It normalized city aliases, converted **{q11:,} UTC timestamps** "
            f"to IST (**{changes:,}** switching day/night), removed **{q10:,} duplicates**, excluded test/cancelled rows, "
            f"and linked **{matched:,} refunds** to parent orders."
        )
        metric = {'label': 'Cleaned delivered orders', 'value': f'{q01:,}'}
        sql = CLEAN_SQL_INFO
        cols = ['Action', 'Before', 'Affected', 'After']
        rows = [tuple(r) for r in audit.itertuples(index=False, name=None)]

    display_rows = [
        (r[0], f'{int(r[1]):,}', f'{int(r[2]):,}', f'{int(r[3]):,}') if len(r) == 4 else (f'{int(r[0]):,}',)
        for r in rows
    ]
    return {
        'status': 'ok',
        'intent': 'data_quality',
        'title': 'Data quality & cleaning summary · All 16 weeks',
        'summary': summary,
        'metric': metric,
        'columns': cols,
        'rows': rows,
        'display_columns': cols,
        'display_rows': display_rows,
        'sql': sql,
        'methodology': (
            "Reuses `audit_metrics.metrics()` and official SQL templates (Q1, Q10, Q11). "
            "Normalization runs before deduplication so equivalent records collapse cleanly."
        ),
        'limitations': "Refunds reduce net GMV in Q2 and refund rate in Q9 without changing delivered order counts.",
        'chart': None,
        'link': ('pages/2_Data_Quality.py', 'Open Data Quality page'),
        'context': None,
        'suggestions': ['Q1', 'Q11', 'Which city is losing the most money?'],
    }


def _build_q_response(i: int) -> dict:
    sql = (Path(__file__).parent / 'sql' / f'q{i:02}.sql').read_text(encoding='utf8')
    rows = database().execute(sql).fetchall()
    meta = [
        ('Delivered orders · All 16 weeks', ['Delivered orders'], 'There are **{v}** cleaned delivered orders across all 16 weeks.'),
        ('Net GMV by city · Since launch', ['City', 'Net GMV (₹)'], 'Ranked by Net GMV (GMV minus refunds) since launch, **{top}** leads at **{top_v}**.'),
        ('Night share · Since launch', ['Night share (%)'], 'Night deliveries (00:00–03:59 IST) account for **{v}** of orders since launch.'),
        ('Average order value · Since launch', ['Hour band', 'AOV (₹)'], 'Since launch, Day and Night average order values are shown below.'),
        ('On-time delivery · Since launch', ['Hour band', 'On-time (%)'], 'On-time delivery rates (delivered within promised minutes) by band are shown below.'),
        ('Contribution margin / order · Since launch', ['Hour band', 'Margin / order (₹)'], 'Contribution per order after variable and fixed night store costs is shown below.'),
        ('Worst night margin city · Since launch', ['City', 'Night margin / order (₹)'], '**{top}** has the most negative night contribution margin per order at **{top_v}**.'),
        ('Night repeat rate · Since launch', ['Night repeat rate (%)'], '**{v}** of night customers since launch placed 2 or more night orders.'),
        ('Refunded GMV rate · Since launch', ['Hour band', 'Refund rate (%)'], 'Refunded GMV as a percentage of GMV by band is shown below.'),
        ('Duplicate order rows removed', ['Duplicate rows'], '**{v}** duplicate order rows were removed during cleaning.'),
        ('Raw UTC timestamp rows', ['Raw UTC rows'], '**{v}** raw rows carried UTC (`Z`) timestamps before IST conversion.'),
        ('Experiment · Orders per assigned user', ['Free / user', 'Control / user', 'Lift (%)'], 'Free delivery placed **{a:.4f}** vs **{b:.4f}** night orders per assigned user — a **{c}** lift.'),
    ]
    title, cols, tmpl = meta[i - 1]
    metric = None
    if len(cols) == 1:
        val_str = _format_table_value(cols[0], rows[0][0])
        summary = tmpl.format(v=val_str)
        metric = {'label': cols[0], 'value': val_str}
    elif i == 12:
        free_unrounded, ctrl_unrounded, lift_unrounded = _unrounded_q12()
        summary = tmpl.format(a=free_unrounded, b=ctrl_unrounded, c=pct(lift_unrounded, 2, signed=True))
        metric = {'label': 'Free delivery lift', 'value': pct(lift_unrounded, 2, signed=True)}
    elif i in (2, 7):
        top_city, top_val = rows[0]
        summary = tmpl.format(top=top_city, top_v=_format_table_value(cols[1], top_val))
        if i == 7:
            metric = {'label': f'{top_city} night margin', 'value': inr(top_val, 2)}
    else:
        parts = [f'**{r[0]}**: {_format_table_value(cols[1], r[1])}' for r in rows]
        summary = tmpl + ' ' + ' · '.join(parts) + '.'

    if i == 12:
        free_unrounded, ctrl_unrounded, lift_unrounded = _unrounded_q12()
        display_rows = [(f'{free_unrounded:.6f}', f'{ctrl_unrounded:.6f}', f'{lift_unrounded:.4f}%')]
    else:
        display_rows = [
            tuple(_format_table_value(c, v) for c, v in zip(cols, r))
            for r in rows
        ]
    return {
        'status': 'ok',
        'intent': f'q{i}',
        'title': f'Q{i} · {title}',
        'summary': summary,
        'metric': metric,
        'columns': cols,
        'rows': rows,
        'display_columns': cols,
        'display_rows': display_rows,
        'sql': sql,
        'methodology': 'Executed using the official competition SQL template against the read-only SQLite database.',
        'limitations': 'Uses the original competition scope, independent of Overview dashboard filters.',
        'chart': None,
        'link': ('app.py', 'View all 12 answers on Overview') if i != 12 else ('pages/1_Experiment.py', 'Open Experiment page'),
        'context': None,
        'suggestions': ['Compare day and night margins', 'Night forecast', 'Should Zippto continue night delivery?'],
    }


def _build_city_compare_response(cityset: list[str], band: str) -> dict:
    in_clause = ', '.join(repr(c) for c in cityset)
    band_filter = f" AND band='{band}'" if band in ('Night', 'Day') else ''
    band_label = band or 'All hours'
    sql = (
        f"SELECT l.city, count(*) AS orders, round(sum(l.gmv-l.refund),2) AS net_gmv, "
        f"round(avg(l.gmv),2) AS aov, round(100*avg(l.timely),2) AS on_time, "
        f"round(100*sum(l.refund)/sum(l.gmv),2) AS refund_pct, "
        f"round(m.cm/m.n,2) AS margin "
        f"FROM launch l JOIN (SELECT city, sum(cm) AS cm, sum(n) AS n FROM margins "
        f"WHERE city IN ({in_clause}){band_filter} GROUP BY city) m ON l.city=m.city "
        f"WHERE l.city IN ({in_clause}){band_filter} "
        f"GROUP BY l.city, m.cm, m.n ORDER BY margin DESC"
    )
    rows = database().execute(sql).fetchall()
    cols = ['City', 'Orders', 'Net GMV (₹)', 'AOV (₹)', 'On-time (%)', 'Refund rate (%)', 'Margin / order (₹)']
    display_rows = [tuple(_format_table_value(c, v) for c, v in zip(cols, r)) for r in rows]
    summary = (
        f"Comparing **{' vs '.join(cityset)}** ({band_label}, since launch): "
        + ' · '.join(f"**{r[0]}** has {num(r[1])} orders and {inr(r[6], 2)} margin/order" for r in rows)
        + '.'
    )
    return {
        'status': 'ok',
        'intent': 'city_compare',
        'title': f"{' vs '.join(cityset)} · {band_label} · Since launch",
        'summary': summary,
        'metric': None,
        'columns': cols,
        'rows': rows,
        'display_columns': cols,
        'display_rows': display_rows,
        'sql': sql,
        'methodology': 'Combines delivered order metrics from `launch` with city-level contribution margins from `margins` (fixed store costs included for Night).',
        'limitations': 'Reflects delivered orders since 28 Sep 2026 IST.',
        'chart': None,
        'link': ('pages/3_Unit_Economics.py', 'Open Unit Economics page'),
        'context': ('margin', cityset, band, True),
        'suggestions': [f'What about {c}?' for c in cityset] + ['Compare day and night margins'],
    }


def ask(text: str, previous=None) -> dict:
    """Route a plain-English question to a validated local analytics response.

    Evaluation order:
    1. Reject empty input, arbitrary SQL-like payloads, and unknown cities.
    2. Match explicit competition questions (``Q1``–``Q12``).
    3. Match high-priority domain intents (recommendation, forecast, loss
       drivers, free-delivery experiment, and data quality).
    4. Extract city, hour band, comparison flags, and metric key (TF-IDF plus
       explicit phrase overrides).
    5. Carry forward missing scope from ``previous`` for conversational follow-ups.
    6. Execute only developer-approved read-only SQLite templates or reuse
       shared Python modules (``audit_metrics``, ``experiment``, ``growth``).
    """
    raw = (text or '').strip()
    if not raw:
        return {
            'status': 'clarify',
            'intent': 'empty',
            'title': 'Ask a question',
            'summary': 'Type a question about night demand, margins, cities, experiment results, or Q1–Q12.',
            'suggestions': SUGGESTIONS_DEFAULT,
            'context': previous,
        }

    if SQL_INJECTION_RE.search(raw):
        return {
            'status': 'unsupported',
            'intent': 'blocked_sql',
            'title': 'Read-only assistant',
            'summary': 'For safety, arbitrary SQL queries cannot be executed. Ask in plain English or type **Q1–Q12** to run approved read-only queries.',
            'suggestions': SUGGESTIONS_DEFAULT,
            'context': previous,
        }

    s = _normalize(raw)
    tokens = set(s.split())

    bad_city = sorted(tokens & UNSUPPORTED_CITIES)
    if bad_city:
        name = bad_city[0].title()
        return {
            'status': 'unsupported',
            'intent': 'unknown_city',
            'title': f'{name} is not in the dataset',
            'summary': f'Zippto Night Owl covers four launch cities: **Bengaluru**, **Mumbai**, **Gurugram**, and **Hyderabad**. Try asking about one of these cities instead.',
            'suggestions': ['Night margin in Hyderabad', 'Compare Bengaluru and Hyderabad', 'Which city is losing the most money?'],
            'context': previous,
        }

    # 1. Explicit Q1–Q12 lookup
    q_match = re.fullmatch(r'(?:q|question) ?([1-9]|1[012])', s)
    if q_match:
        return _build_q_response(int(q_match.group(1)))
    if '16 weeks' in s and tokens & {'delivered', 'orders', 'total', 'how'}:
        return _build_q_response(1)

    # 2. High-priority domain intents
    if _is_recommendation_intent(s, tokens):
        return _build_recommendation_response()
    if _is_forecast_intent(s, tokens):
        return _build_forecast_response(previous)
    if _is_why_loss_intent(s, tokens):
        return _build_why_loss_response()
    if _is_experiment_intent(s, tokens):
        return _build_experiment_response(previous)
    if _is_data_quality_intent(s, tokens):
        return _build_data_quality_response(tokens)

    # 3. Extract city, time band, and comparison flags
    cityset = sorted({CITIES[w] for w in tokens if w in CITIES})
    night = bool(tokens & {'night', 'nights', 'midnight', 'nighttime', 'overnight', 'late'})
    day = bool(tokens & {'day', 'daytime', 'days'})
    both_bands = (night and day) or bool(
        re.search(r'\b(day\s+(?:and|vs|versus)\s+night|night\s+(?:and|vs|versus)\s+day)\b', s)
    )
    band = 'Both' if both_bands else 'Night' if night else 'Day' if day else ''
    split = bool(tokens & {'city', 'cities', 'rank', 'ranking', 'where', 'worst', 'best', 'most', 'unprofitable', 'lowest', 'highest'}) or len(cityset) > 1

    # 4. Determine metric key
    key = classify(re.sub(r'\b(night|nights|day|days|nighttime|daytime|compare|vs|versus)\b', '', s))

    # Explicit phrase overrides for precision
    total_loss_phrase = (
        ('total' in tokens or 'overall' in tokens or 'cumulative' in tokens)
        and bool(tokens & {'loss', 'losses', 'profit', 'margin', 'contribution', 'losing', 'money'})
    )
    if total_loss_phrase:
        key = 'total_margin'
    else:
        for pattern, name in [
            ('net gmv', 'net'),
            ('after refund', 'net'),
            ('on time', 'time'),
            ('ontime', 'time'),
            ('punctual', 'time'),
            ('refund', 'refund'),
            ('repeat', 'repeat'),
            ('returning', 'repeat'),
            ('average order', 'aov'),
            ('basket size', 'aov'),
            ('aov', 'aov'),
            ('share', 'share'),
            ('losing the most', 'margin'),
            ('most unprofitable', 'margin'),
            ('unprofitable', 'margin'),
            ('profitable', 'margin'),
            ('profitability', 'margin'),
            ('contribution', 'margin'),
            ('margin', 'margin'),
            ('losing', 'margin'),
            ('loss', 'margin'),
            ('profit', 'margin'),
        ]:
            if pattern in s:
                key = name
                break
    if ('percentage of orders' in s or 'percent of orders' in s or 'share of orders' in s) and night and key not in ('time', 'refund', 'repeat'):
        key = 'share'
    if key == 'orders' and 'gmv' in tokens:
        key = 'gmv'

    # 5. Conversational follow-up handling
    is_followup = bool(
        previous
        and (
            s.startswith(('and ', 'what about ', 'how about ', 'same ', 'now ', 'during ', 'in ', 'for '))
            or (not key and (cityset or band or split))
        )
    )
    if is_followup and previous:
        old_key, old_cities, old_band, old_split = previous
        if not key:
            key = old_key
        if not cityset and not (tokens & {'city', 'cities', 'all', 'overall', 'rank', 'ranking'}):
            cityset = old_cities
            split = old_split
        elif cityset and len(cityset) == 1:
            split = False
        if not band:
            band = old_band

    # Multi-city comparison without an explicit metric
    if len(cityset) >= 2 and not key:
        return _build_city_compare_response(cityset, band)

    # Ambiguous or unsupported checks
    if not key:
        if cityset or band or tokens & {'compare', 'rate', 'metric', 'summary', 'stats', 'performance', 'how'}:
            return {
                'status': 'clarify',
                'intent': 'clarify',
                'title': 'Which metric would you like to check?',
                'summary': 'I can calculate orders, GMV, Net GMV, AOV, on-time %, refund rate, repeat rate, night share, contribution margin, total night loss, forecasts, or experiment lift.',
                'suggestions': ['Compare day and night margins', 'Which city is losing the most money?', 'Night repeat rate', 'Night forecast'],
                'context': previous,
            }
        return {
            'status': 'unsupported',
            'intent': 'unsupported',
            'title': 'Not supported yet',
            'summary': (
                'I couldn’t map that to a verified Zippto Night Owl calculation. '
                'Try asking about **night forecast**, **unit economics**, **city profitability**, **free delivery impact**, '
                '**data cleaning**, **business recommendations**, or **Q1–Q12**.'
            ),
            'suggestions': SUGGESTIONS_DEFAULT,
            'context': previous,
        }

    # Special handling: share of night orders
    if key == 'share':
        if day and not night:
            return {
                'status': 'clarify',
                'intent': 'share_day',
                'title': 'Night share definition',
                'summary': 'Ask for **night share** (00:00–03:59 IST). Day share is simply 100% minus night share.',
                'suggestions': ['Night share', 'Compare day and night orders'],
                'context': previous,
            }
        band = ''

    # Special handling: "is night delivery profitable?" / city ranking defaults to Night when asking worst/losing/most unprofitable
    if key in ('margin', 'total_margin') and not band and tokens & {'losing', 'unprofitable', 'loss', 'worst'}:
        band = 'Night'

    conditions = []
    if cityset:
        conditions.append('city IN (' + ', '.join(repr(c) for c in cityset) + ')')
    if band in ('Night', 'Day'):
        conditions.append(f"band='{band}'")
    where = ' WHERE ' + ' AND '.join(conditions) if conditions else ''

    dims = (['city'] if split else []) + (['band'] if band == 'Both' else [])
    prefix = ''.join(f'{d}, ' for d in dims)
    group = ' GROUP BY ' + ', '.join(dims) if dims else ''
    label, expr = METRICS[key]
    source = 'margins' if key in ('margin', 'total_margin') else 'launch'
    if key == 'repeat':
        source = f'(SELECT {prefix}customer_id, count(*) AS freq FROM launch{where} GROUP BY {prefix}customer_id)'
        where = ''
    sql = f'SELECT {prefix}{expr} AS result FROM {source}{where}{group}'
    if dims:
        order_dir = 'ASC' if (tokens & {'lowest', 'worst', 'negative', 'losing', 'loss', 'unprofitable'} or key == 'total_margin' and 'worst' in tokens) else 'DESC'
        sql += f' ORDER BY result {order_dir}'

    rows = database().execute(sql).fetchall()
    dim_labels = ['City' if d == 'city' else 'Hour band' for d in dims]
    unit_suffix = {
        'gmv': ' (₹)', 'net': ' (₹)', 'aov': ' (₹)', 'margin': ' (₹)', 'total_margin': ' (₹)',
        'time': ' (%)', 'refund': ' (%)', 'share': ' (%)', 'repeat': ' (%)',
    }.get(key, '')
    cols = dim_labels + [label + unit_suffix]
    display_rows = [tuple(_format_table_value(c, v) for c, v in zip(cols, r)) for r in rows]

    scope_city = ', '.join(cityset) or 'All cities'
    scope_band = band or 'All hours'
    title = f'{scope_city} · {scope_band} · Since launch'
    metric_obj = None
    if len(dims) == 0 and rows:
        val_str = _format_metric(key, rows[0][0])
        metric_obj = {'label': f'{label} ({scope_city}, {scope_band})', 'value': val_str}
        if key == 'margin' and ('profitable' in tokens or 'profitability' in tokens):
            verdict = '**Yes** — profitable' if rows[0][0] > 0 else '**No** — losing money'
            summary = f"{verdict} at **{val_str} per order** ({scope_city}, {scope_band}, after fixed night store costs where applicable)."
        elif key == 'total_margin':
            summary = f"Total contribution for **{scope_city} · {scope_band}** since launch is **{val_str}** (after fixed night store costs)."
        else:
            summary = f"**{label}** for **{scope_city} · {scope_band}** since launch is **{val_str}**."
    elif len(dims) == 1 and dims[0] == 'city' and rows:
        top_city, top_val = rows[0]
        top_str = _format_metric(key, top_val)
        if key in ('margin', 'total_margin') and tokens & {'lowest', 'worst', 'losing', 'loss', 'unprofitable'}:
            summary = f"**{top_city}** is losing the most at **{top_str}** ({scope_band}, since launch). Full ranking below:"
        else:
            summary = f"**{label}** by city ({scope_band}, since launch) — led by **{top_city}** at **{top_str}**."
    else:
        summary = f"**{label}** comparison for **{scope_city} · {scope_band}** since launch:"

    chart = None
    if len(dims) == 1 and len(rows) > 1 and key in ('margin', 'total_margin', 'aov', 'gmv', 'net', 'orders', 'refund', 'time'):
        chart_df = pd.DataFrame(rows, columns=[dim_labels[0], label]).set_index(dim_labels[0])
        chart = ('bars', chart_df)
    elif len(dims) == 2 and rows:
        chart_df = pd.DataFrame(rows, columns=[dim_labels[0], dim_labels[1], label]).pivot(
            index=dim_labels[0], columns=dim_labels[1], values=label
        )
        chart = ('bars', chart_df)

    link = ('pages/3_Unit_Economics.py', 'Open Unit Economics page') if key in ('margin', 'total_margin') else None
    new_ctx = (key, cityset, band, split)
    return {
        'status': 'ok',
        'intent': key,
        'title': title,
        'summary': summary,
        'metric': metric_obj,
        'columns': cols,
        'rows': rows,
        'display_columns': cols,
        'display_rows': display_rows,
        'sql': sql,
        'methodology': (
            "Computed live via a developer-approved read-only SQLite SELECT query over cleaned delivered orders since 28 Sep 2026 IST. "
            + ("Fixed night store costs (16 stores × 56 nights) are included from the `margins` view." if key in ('margin', 'total_margin') else "")
        ).strip(),
        'limitations': 'Follows the cleaned launch scope; independent of Overview page filters.',
        'chart': chart,
        'link': link,
        'context': new_ctx,
        'suggestions': (
            ['What about Mumbai?', 'And during the day?', 'Why are night orders losing money?']
            if cityset else ['Which city is losing the most money?', 'Night forecast', 'Free delivery impact']
        ),
    }


def answer(text: str, previous=None):
    """Backwards-compatible tuple interface: (title, columns, rows, sql, context)."""
    res = ask(text, previous)
    if res['status'] != 'ok':
        raise ValueError(re.sub(r'\*\*', '', res['summary']))
    return res['title'], res['columns'], res['rows'], res['sql'], res['context']
