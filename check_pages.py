from pathlib import Path
from streamlit.testing.v1 import AppTest

app = AppTest.from_file('app.py', default_timeout=120).run()
assert not app.exception, app.exception
print('app.py', app.title[0].value, flush=True)

for page in sorted(Path('pages').glob('*.py')):
    app.switch_page(page.as_posix()).run()
    assert not app.exception, (page, app.exception)
    print(page.as_posix(), app.title[0].value, flush=True)
    if page.name.startswith('3_'):
        app.radio[0].set_value('Day').run()
        assert not app.exception, app.exception

print('All 7 pages passed.')
