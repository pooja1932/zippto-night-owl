from ask_data import answer,database
from streamlit.testing.v1 import AppTest
db=database()
assert db.execute('pragma query_only').fetchone()==(1,)
expected=[316981,32123771.74,16.8904,575.3,66.584,97.17,-52.14,85.7159,1.8104,3702,102224,14.855]
for i,value in enumerate(expected,1):
    result=answer(f'Q{i}')
    assert any(row[-1]==value for row in result[2]),result
for prompt,value in [('How many night orders in Mumbai?',8973),('Night repeat rate',85.7159),
                     ('Worst night margin by city',-52.14),('Night share',16.8904),
                     ('Compare day and night AOV',575.30),('Net GMV by city',32123771.74),
                     ('Night refund rate',2.7188),('On time night orders',80.3122)]:
    result=answer(prompt)
    assert any(row[-1]==value for row in result[2]),result
for prompt in ['weather','forecast orders','select * from raw']:
    try:answer(prompt)
    except ValueError:continue
    raise AssertionError(prompt)
app=AppTest.from_file('pages/6_Ask_the_Data.py',default_timeout=60).run()
for question in ['Night margin in Hyderabad','What about Mumbai?','And day?']:
    app.chat_input[0].set_value(question).run()
    assert not app.exception
assert [m.value for m in app.metric]==['-52.14','-9.41','97.14']
print('Chat checks passed')
