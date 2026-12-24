"""Free-delivery A/B experiment analysis at the randomized customer level.

All metrics use one row per assigned customer (including customers who placed
zero night orders) so treatment effects are estimated on the true intent-to-treat
population. Confidence intervals and two-sided normal significance tests quantify
sampling uncertainty so stakeholders can distinguish real fee-waiver effects from
random noise. All intermediate quantities remain unrounded until presentation.
"""
from math import sqrt, erfc
from pathlib import Path
import runpy
import pandas as pd


def calculate():
    """Compute assignment checks, treatment effects, 95% CIs, and p-values.

    Evaluates control vs ``free_delivery`` across all 42,000 randomized users
    for pre-launch balance, night conversion, order frequency, AOV, pre-store
    contribution, allocated contribution, late-vs-early trend, and weekly order
    rates. Pre-store contribution isolates the incremental pricing impact when
    stores stay open, whereas allocated margin depends on shared store-night
    volume.

    Returns
    -------
    tuple
        ``(control_n, free_n, srm_p, results_df)`` where ``srm_p`` is the
        two-sided binomial normal-approximation p-value for a 50/50 split and
        ``results_df`` contains unrounded group means, differences, 95% CIs,
        and p-values.
    """
    db = runpy.run_path(str(Path(__file__).with_name("analysis.py")))["db"]
    # LEFT JOIN from `assignment` keeps every assigned customer—including those
    # with zero night orders—in the denominator. Dropping non-ordering users
    # would bias conversion and orders-per-user upward and break randomization.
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
    # Within-user difference between weeks 5–8 and weeks 1–4 tests whether the
    # initial waiver lift faded over time (e.g., novelty effect).
    users['change']=users[weeks[4:]].mean(axis=1)-users[weeks[:4]].mean(axis=1)
    arms=[users[users.experiment_group==g] for g in ['control','free_delivery']]
    c,f=map(len,arms)
    # Sample-ratio mismatch (SRM) check tests whether the split is consistent with 50/50.
    srm=erfc(abs(f-c)/sqrt(2*(f+c)))

    def estimate(group,key):
        """Return ``(mean_or_ratio, variance_of_mean)`` for one experiment arm."""
        # AOV is a ratio of two customer sums (total GMV / total orders). Using
        # delta-method user-level residuals accounts for repeat orders from the
        # same customer instead of treating orders as independent draws.
        if key=='aov':
            value=group.sales.sum()/group.orders.sum()
            residual=(group.sales-value*group.orders)/group.orders.mean()
        else:
            value=group[key].mean()
            residual=group[key]
        return value,residual.var()/len(group)

    # Keep full precision for differences, 95% confidence intervals (mean ± 1.96*SE),
    # and two-sided normal p-values to avoid compounding rounding error.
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
