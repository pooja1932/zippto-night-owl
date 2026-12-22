"""Night delivery experiment. One row per randomized customer."""
from math import sqrt, erfc
from pathlib import Path
import runpy
import pandas as pd

def calculate():
    db = runpy.run_path(str(Path(__file__).with_name("analysis.py")))["db"]
    users = pd.read_sql_query("""
    WITH pre AS (
      SELECT customer_id,count(*) AS prior FROM clean WHERE ist<'2026-09-28'
      GROUP BY customer_id
    ), nights AS (
      SELECT customer_id, before_store, gmv,
        CAST((julianday(date(ist))-julianday('2026-09-28'))/7 AS INTEGER) AS wk,
        night_cost/count(*) OVER(PARTITION BY store_id,date(ist)) AS allocated
      FROM launch CROSS JOIN costs WHERE hr<4
    )
    SELECT customer_id,experiment_group,coalesce(prior,0) AS prior,
      count(wk) AS orders,coalesce(sum(gmv),0) AS sales,
      coalesce(sum(before_store),0) AS variable_cm,
      coalesce(sum(before_store-allocated),0) AS full_cm,
      """ + ','.join(f'count(CASE WHEN wk={i} THEN 1 END) AS w{i}' for i in range(8)) +
      """ FROM assignment LEFT JOIN pre USING(customer_id)
      LEFT JOIN nights USING(customer_id) GROUP BY customer_id""",db)
    db.close()
    assert len(users)==42000 and users.orders.sum()==29343
    weeks=[f'w{i}' for i in range(8)]
    assert users[weeks].sum(axis=1).equals(users.orders)
    users['converted']=100.0*(users.orders>0)
    users['change']=users[weeks[4:]].mean(axis=1)-users[weeks[:4]].mean(axis=1)
    arms=[users[users.experiment_group==g] for g in ['control','free_delivery']]
    c,f=map(len,arms)
    srm=erfc(abs(f-c)/sqrt(2*(f+c)))

    def estimate(group,key):
        # Ratio metric uses user-level residuals to account for repeat orders.
        if key=='aov':
            value=group.sales.sum()/group.orders.sum()
            residual=(group.sales-value*group.orders)/group.orders.mean()
        else:
            value=group[key].mean()
            residual=group[key]
        return value,residual.var()/len(group)

    rows=[]
    for key,name in [('prior','Pre-launch orders / user'),('converted','Conversion (%)'),
                     ('orders','Night orders / user'),('aov','AOV (₹)'),
                     ('variable_cm','Before store costs (₹ / user)'),
                     ('full_cm','Allocated margin (₹ / user)'),
                     ('change','Late − early orders / user / week')]+[(w,f'Week {i+1}') for i,w in enumerate(weeks)]:
        (a,v),(b,u)=[estimate(g,key) for g in arms]
        diff=b-a
        se=sqrt(u+v)
        rows.append([name,a,b,diff,diff-1.96*se,diff+1.96*se,erfc(abs(diff)/se/sqrt(2))])
    return c,f,srm,pd.DataFrame(rows,columns=['Measure','Control','Free delivery','Difference','95% low','95% high','p'])

if __name__=='__main__':
    c,f,p,results=calculate()
    print(c,f,p)
    print(results.to_string(index=False))
