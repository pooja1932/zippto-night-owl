import pandas as pd
from streamlit.testing.v1 import AppTest
from ask_data import answer, ask, database
from design import build_forecast_figure, inr
from growth import forecast, load_bonus

db = database()
assert db.execute('pragma query_only').fetchone() == (1,)

# Verify Indian rupee formatting helper
assert inr(631513, 0) == '₹6,31,513'
assert inr(-21.52, 2) == '−₹21.52'
assert inr(97.17, 2) == '₹97.17'
assert inr(32123771.74, 2) == '₹3,21,23,771.74'
assert inr(-0.001, 2) == '₹0.00'

# Official competition Q1–Q12
expected = [316981, 32123771.74, 16.8904, 575.3, 66.584, 97.17, -52.14, 85.7159, 1.8104, 3702, 102224, 14.855]
for i, value in enumerate(expected, 1):
    result = answer(f'Q{i}')
    assert any(row[-1] == value for row in result[2]), (i, result)

# Core NL metrics
for prompt, value in [
    ('How many night orders in Mumbai?', 8973),
    ('Night repeat rate', 85.7159),
    ('Worst night margin by city', -52.14),
    ('which city is losing the most money?', -52.14),
    ('Night share', 16.8904),
    ('Compare day and night AOV', 575.30),
    ('Net GMV by city', 32123771.74),
    ('Night refund rate', 2.7188),
    ('On time night orders', 80.3122),
    ('how many duplicates were removed?', 3702),
]:
    result = answer(prompt)
    assert any(row[-1] == value for row in result[2]), (prompt, result)

# Forecasting natural-language variations (all reuse growth.forecast)
for prompt in [
    'night forecast',
    'forecast',
    'forecast night orders',
    'predict next 4 weeks',
    'what is the future night demand?',
    'how many night orders are expected?',
    'demand prediction',
    'expected orders next month',
]:
    res = ask(prompt)
    assert res['status'] == 'ok' and res['intent'] == 'forecast', (prompt, res)
    assert sum(row[1] for row in res['rows']) == 14152, (prompt, res['rows'])
    assert 'not a forecast starting from today' in res['limitations'].lower()

# Verify chronological forecast chart dates
*_, weekly = load_bonus()
_, _, out = forecast(weekly)
fig = build_forecast_figure(weekly, out['Forecast'])
expected_labels = pd.date_range('2026-09-28', periods=12, freq='7D').strftime('%d %b').tolist()
assert list(fig.data[0].x) == expected_labels, fig.data[0].x
assert list(fig.data[1].x) == expected_labels, fig.data[1].x
assert fig.layout.xaxis.categoryorder == 'array'
assert list(fig.layout.xaxis.categoryarray) == expected_labels

# Financial, experiment, loss drivers, comparison, recommendation intents
total_loss = ask('what is the total night loss?')
assert total_loss['status'] == 'ok' and total_loss['rows'][0][0] < 0, total_loss

is_prof = ask('is night delivery profitable?')
assert is_prof['status'] == 'ok' and 'no' in is_prof['summary'].lower(), is_prof

why_loss = ask('why are night orders losing money?')
assert why_loss['status'] == 'ok' and why_loss['intent'] == 'loss_drivers', why_loss

exp = ask('what is the impact of free delivery?')
assert exp['status'] == 'ok' and exp['intent'] == 'experiment' and abs(exp['rows'][0][2] - 14.855) < 0.01, exp
assert exp['metric']['value'] == '+14.85%', exp['metric']
assert '+14.85%' in exp['summary'] and '14.86%' not in exp['summary'], exp['summary']

q12 = ask('Q12')
assert q12['metric']['value'] == '+14.85%', q12['metric']
assert '+14.85%' in q12['summary'] and '14.86%' not in q12['summary'], q12['summary']
assert q12['display_rows'][0][2] == '14.8550%', q12['display_rows']

exp2 = ask('free delivery impact')
assert exp2['status'] == 'ok' and exp2['intent'] == 'experiment', exp2
assert exp2['metric']['value'] == '+14.85%', exp2['metric']

rec = ask('should Zippto continue night delivery?')
assert rec['status'] == 'ok' and rec['intent'] == 'recommendation' and 'pause expansion' in rec['summary'].lower(), rec
assert '+14.85%' in rec['summary'] and '14.86%' not in rec['summary'], rec['summary']

cmp_cities = ask('compare Bengaluru and Hyderabad')
assert cmp_cities['status'] == 'ok' and len(cmp_cities['rows']) == 2, cmp_cities

# Unsupported, SQL injection, and ambiguous prompts
for prompt in ['weather', 'select * from raw', 'drop table launch', 'tell me a joke', 'delhi orders']:
    res = ask(prompt)
    assert res['status'] == 'unsupported', (prompt, res)
    try:
        answer(prompt)
    except ValueError:
        continue
    raise AssertionError(f'Expected ValueError for: {prompt}')

ambig = ask('Hyderabad')
assert ambig['status'] == 'clarify', ambig

# Multi-turn conversational follow-up in Streamlit AppTest
app = AppTest.from_file('app.py', default_timeout=120).run().switch_page('pages/6_Ask_the_Data.py').run()
assert not app.exception, app.exception
for question in [
    'What is the night margin in Hyderabad?',
    'What about Mumbai?',
    'And during the day?',
]:
    app.chat_input[0].set_value(question).run()
    assert not app.exception, app.exception

metric_vals = [m.value for m in app.metric]
assert metric_vals == ['−₹52.14', '−₹9.41', '₹97.14'], metric_vals

app.chat_input[0].set_value('night forecast').run()
assert not app.exception, app.exception
assert any('14,152' in m.value for m in app.metric), [m.value for m in app.metric]

# Regression: asking for the same chart twice must not raise StreamlitDuplicateElementId.
app.chat_input[0].set_value('night forecast').run()
assert not app.exception, app.exception

print('Chat checks passed.')
