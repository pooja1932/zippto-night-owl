import streamlit as st
import pandas as pd
from ask_data import answer
st.set_page_config(page_title="Night Owl | Ask the data",layout="wide")
from design import shell, bars, waterfall
shell()
st.caption("Zippto  /  LOCAL DATA CHAT")
st.title("Ask the data")
st.write("Explore delivered orders from 28 Sep to 22 Nov 2026 IST. Type Q1 through Q12 for the official question periods.")
st.caption("Local keyword and TF-IDF matching with fixed SQL templates. Check the interpreted scope below each question. Overview filters do not apply.")
with st.expander("What can I ask?"):
    st.write("Ask one metric at a time. Try orders, GMV, net GMV, AOV, on-time %, refund rate, repeat rate, night share or margin per order. Compare day and night or rank by city. Follow up with ‘What about Mumbai?’ or ‘And day?’")
    st.write("Cities include Mumbai, Bengaluru, Hyderabad and Gurugram. Night runs from midnight to before 04:00. Repeat means two or more orders within the selected scope. For experiment lift ask Q12.")
history=st.session_state.setdefault('data_history',[])
choices=['Worst night margin by city','Compare day and night AOV','Night repeat rate','Q12']
prompt=None
for col,choice in zip(st.columns(2)+st.columns(2),choices):
    if col.button(choice,width='stretch'):prompt=choice
if st.button('Clear conversation'):
    history.clear()
typed=st.chat_input('Try “How many night orders in Mumbai?”',max_chars=240)
prompt=typed or prompt
if prompt:
    previous=history[-1][1][-1] if history and history[-1][1] else None
    try:
        history.append((prompt,answer(prompt,previous),None))
    except ValueError as err:
        history.append((prompt,None,str(err)))
    del history[:-10]
for question,result,error in history:
    with st.chat_message('user'):
        st.text(question)
    with st.chat_message('assistant'):
        if error:
            st.info(error)
            continue
        title,columns,rows,sql,_=result
        st.caption(title)
        if len(columns)==1:
            st.metric(columns[0],f'{rows[0][0]:,}')
        else:
            st.dataframe(pd.DataFrame(rows,columns=columns),hide_index=True)
        with st.expander("Inspect SQL"):
            st.code(sql,language='sql')
            st.caption("See the main page’s SQL tab for the shared cleaning and cost definitions.")
