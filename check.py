from streamlit.testing.v1 import AppTest

app = AppTest.from_file('app.py', default_timeout=90).run()
assert not app.exception, app.exception


def values():
    return {m.label: m.value for m in app.metric}


assert values()['Delivered orders'] == '173,726', values()
app.selectbox[1].select('Night').run()
assert values()['Delivered orders'] == '29,343', values()
assert values()['Margin / order'] == '−₹21.52', values()
assert values()['Repeat customers'] == '85.72%', values()
assert values()['Average order value'] == '₹475.08', values()
app.selectbox[0].select('Hyderabad').run()
assert values()['Margin / order'] == '−₹52.14', values()
app.selectbox[2].select('2026-09-28').run()
app.selectbox[3].select('control').run()
app.radio[0].set_value('Store').run()
assert not app.exception and int(values()['Delivered orders'].replace(',', '')) > 0
print('Dashboard checks passed.')
