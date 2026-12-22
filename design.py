"""Presentation helpers shared by all seven Streamlit pages."""
import streamlit as st
import plotly.graph_objects as go
from pathlib import Path

mint,blue,red,gold='#65DECA','#8EA9FF','#FF9092','#F7C777'
links=[('app.py','Overview','dashboard'),('pages/3_Unit_Economics.py','Unit economics','payments'),
       ('pages/1_Experiment.py','Experiment','science'),('pages/4_Daytime_Behaviour.py','Daytime behaviour','groups'),
       ('pages/5_Night_Forecast.py','Night forecast','timeline'),('pages/2_Data_Quality.py','Data quality','fact_check'),
       ('pages/6_Ask_the_Data.py','Ask the data','forum')]

def shell():
    st.markdown("""<style>
    [data-testid="stMetricLabel"] p, .stButton button p{white-space:normal!important;overflow-wrap:anywhere;line-height:1.35}
    .stMainBlockContainer{max-width:1420px;padding-top:3.8rem}
    [data-testid="stSidebar"]{background:#101b2e;border-right:1px solid #223451}
    [data-testid="stSidebar"] .stVerticalBlock{gap:.65rem}
    h1,h2,h3{letter-spacing:-.035em}
    h1{font-size:clamp(1.8rem,3vw,2.6rem)!important}
    [data-testid="stMetric"]{min-height:108px;padding:16px 18px;border:1px solid #2a3b54;border-radius:14px;
    background:linear-gradient(115deg,#172740,#121e32)}
    [data-testid="stMetricValue"]{font-size:clamp(1.35rem,2.1vw,2.05rem);font-weight:600;letter-spacing:-.035em}
    [data-testid="stMetricLabel"] p{color:#bfd0e6}
    [data-testid="stCaptionContainer"] p{color:#a8bbd4}
    .brand{font-size:1.35rem;font-weight:700;letter-spacing:-.04em;margin-bottom:12px}
    .brand span{color:#65deca;margin-right:10px;font-size:1.8rem}
    .section{padding-bottom:8px;font-size:.7rem;font-weight:700;letter-spacing:.14em;color:#92aacb;margin:15px 0 2px}
    .decision{padding:16px 20px;background:linear-gradient(100deg,#162f36,#122039);border-left:3px solid #65deca;
    border-radius:4px 14px 14px 4px;color:#dae9f6;line-height:1.55}
    .decision b{color:#80ebd8}
    </style>""",unsafe_allow_html=True)
    with st.sidebar:
        st.markdown('<div class="brand"><span>◐</span>Zippto / Night Owl</div>',unsafe_allow_html=True)
        for i,(path,label,icon) in enumerate(links):
            if i in [0,3,5]:
                heading={0:'PERFORMANCE',3:'GROWTH',5:'DATA EXPLORER'}[i]
                st.markdown(f'<div class="section">{heading}</div>',unsafe_allow_html=True)
            if Path(path).exists():
                st.page_link(path,label=label,icon=f':material/{icon}:')
        st.divider()
        st.caption("Launch period · 28 Sep – 22 Nov 2026\n\nNight · 00:00 to before 04:00 IST")

        folder=Path(__file__).resolve().parent/'reports'
        for name,title in [('CFO-memo.pdf','CFO memo · PDF'),('Night-Owl-report.pdf','Full report · PDF'),('Zippto-answers.md','12 answers & SQL · MD')]:
            file=folder/name
            if file.exists():
                st.download_button(title,file.read_bytes(),file_name=name,width='stretch')

def draw(fig,height=310):
    fig.update_layout(height=height,margin=dict(l=8,r=12,t=20,b=10),paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)',font=dict(color='#c5d4eb',size=12),
        legend=dict(orientation='h',y=1.04,yanchor='bottom'),hovermode='x unified',bargap=.35)
    fig.update_yaxes(gridcolor='#25354d',zerolinecolor='#7890af',automargin=True)
    fig.update_xaxes(showgrid=False,automargin=True,type='category')
    st.plotly_chart(fig,theme=None,config={'displayModeBar':False},width='stretch')

def bars(frame,mode='group',lines=False):
    fig=go.Figure()
    for i,name in enumerate(frame.columns):
        color={'Day':blue,'Night':mint,'Forecast':gold}.get(name,[blue,mint][i%2])
        args=dict(x=list(frame.index),y=frame[name].tolist(),name=name)
        if lines:
            fig.add_scatter(**args,mode='lines+markers',line_color=color)
        else:
            fig.add_bar(**args,marker_color=color,marker_cornerradius=4)
    fig.update_layout(barmode=mode)
    draw(fig)

def waterfall(row):
    fig=go.Figure(go.Waterfall(x=['Goods margin','Fees','Rider','Packaging','Store','Contribution'],
        measure=['absolute','relative','relative','relative','relative','total'],
        y=[row.goods_margin,row.fees,-row.rider,-row.packaging,-row.store_cost,0],
        text=[f'₹{v:.2f}' for v in [row.goods_margin,row.fees,-row.rider,-row.packaging,-row.store_cost,row.contribution]],
        textposition='outside',connector_line_color='#637997',increasing_marker_color=mint,
        decreasing_marker_color=red,totals_marker_color=blue))
    fig.update_yaxes(range=[min(row.contribution,0)-24,row.revenue+25])
    draw(fig,355)
