"""Clean with pandas, validate invariants, materialize reusable SQLite reporting views."""
from pathlib import Path
import json, sqlite3, shutil
import pandas as pd
from generate import ROOT, RAW, FEATURES, MONTHS

REPORT=ROOT/'data/reporting'
NAMES=['customers','subscriptions','usage','support','invoices']
KEYS=dict(zip(NAMES,['customer_id','subscription_id','usage_id','ticket_id','invoice_id']))
STRINGS={
 'customers':['customer_id','signup_date','segment','region','acquisition_channel'],
 'subscriptions':['subscription_id','customer_id','start_date','cancel_date','plan','currency'],
 'usage':['usage_id','subscription_id','observed_date'],
 'support':['ticket_id','subscription_id','created_date','category'],
 'invoices':['invoice_id','subscription_id','service_month','invoice_date','currency']
}
VIEWS={'RevenueMonthly':'v_revenue_monthly','FeatureMonthly':'v_feature_monthly','ChurnDrivers':'v_churn_drivers','CohortRetention':'v_cohort_retention'}

def clean():
    tables,stats={},{}
    for n in NAMES:
        t=pd.read_csv(RAW/f'{n}.csv')
        raw_rows=len(t)
        for col in STRINGS[n]:
            t[col]=t[col].astype('string').str.strip()
        t=t.drop_duplicates()
        if t[KEYS[n]].isna().any() or t[KEYS[n]].duplicated().any():
            raise ValueError(f'{n}: missing or conflicting business key')
        for col in [c for c in STRINGS[n] if c.endswith('_date')]:
            v=pd.to_datetime(t[col],errors='raise',format='%Y-%m-%d')
            if col!='cancel_date' and v.isna().any(): raise ValueError(f'{n}.{col}: missing date')
            t[col]=v.dt.strftime('%Y-%m-%d')
        t=t.sort_values(KEYS[n]).reset_index(drop=True)
        tables[n]=t
        stats[n]={'raw_rows':raw_rows,'clean_rows':len(t),'duplicates_removed':raw_rows-len(t)}
    return tables, stats

def check(conn):
    checks={
      'fk_integrity':"SELECT COUNT(*) FROM pragma_foreign_key_check",
      'signup_matches_start':"SELECT COUNT(*) FROM subscriptions s JOIN customers c USING(customer_id) WHERE c.signup_date<>s.start_date",
      'usage_temporal':"SELECT COUNT(*) FROM usage u JOIN subscriptions s USING(subscription_id) WHERE observed_date<start_date OR (cancel_date IS NOT NULL AND observed_date>=cancel_date)",
      'ticket_temporal':"SELECT COUNT(*) FROM support t JOIN subscriptions s USING(subscription_id) WHERE created_date<start_date OR (cancel_date IS NOT NULL AND created_date>=cancel_date)",
      'invoice_temporal':"SELECT COUNT(*) FROM invoices i JOIN subscriptions s USING(subscription_id) WHERE invoice_date<start_date OR (cancel_date IS NOT NULL AND invoice_date>=cancel_date) OR service_month<>substr(invoice_date,1,7)",
      'invoice_proration':"""SELECT COUNT(*) FROM invoices i JOIN subscriptions s USING(subscription_id)
          WHERE abs(i.amount-round(s.monthly_price*(julianday(min(date(i.service_month||'-01','+1 month'),coalesce(s.cancel_date,'9999-12-31')))-julianday(max(i.service_month||'-01',s.start_date)))/(julianday(date(i.service_month||'-01','+1 month'))-julianday(i.service_month||'-01')),2))>0.011""",
      'revenue_bridge':"SELECT COUNT(*) FROM v_revenue_monthly WHERE abs(beginning_mrr+new_mrr-churned_mrr-mrr)>0.005 OR beginning_accounts+new_accounts-churned_accounts<>active_accounts",
      'eligible_bounds':"SELECT COUNT(*) FROM v_feature_monthly WHERE adopted_accounts>eligible_accounts",
      'cohort_bounds':"SELECT COUNT(*) FROM v_cohort_retention WHERE retained_accounts>cohort_size OR retained_accounts<0 OR (age_months=0 AND retained_accounts<>cohort_size)",
      'driver_timing':"SELECT COUNT(*) FROM v_churn_drivers WHERE churned_accounts>at_risk_accounts",
      'snapshot_invoice_coverage':"SELECT COUNT(*) FROM v_account_month a LEFT JOIN invoices i ON i.subscription_id=a.subscription_id AND i.service_month=a.month WHERE i.invoice_id IS NULL",
    }
    out={k:conn.execute(q).fetchone()[0] for k,q in checks.items()}
    if any(out.values()): raise AssertionError(out)
    return out

def run():
    REPORT.mkdir(parents=True,exist_ok=True)
    tables,stats=clean()
    # Rebuild in memory; existing database remains intact if validation fails.
    db=REPORT/'productpulse.sqlite'
    with sqlite3.connect(':memory:') as c:
        c.executescript((ROOT/'sql/schema.sql').read_text())
        for n in NAMES:
            tables[n].to_sql(n,c,if_exists='append',index=False)
        c.executescript((ROOT/'sql/views.sql').read_text())
        checks=check(c)
        marts={n:pd.read_sql_query(f'SELECT * FROM {v}',c) for n,v in VIEWS.items()}
        dims={
            'Month':pd.read_sql_query('SELECT month,month_start,month_end FROM month_spine',c),
            'Segment':pd.DataFrame({'segment':sorted(tables['customers'].segment.unique())}),
            'Plan':pd.DataFrame({'plan':sorted(tables['subscriptions'].plan.unique())}),
        }
        for n,t in (marts|dims).items():
            t.to_csv(REPORT/f'{n}.csv',index=False)
        with sqlite3.connect(db) as disk:
            c.backup(disk)
    qa={'source_tables':stats,'failed_checks':checks,'reporting_rows':{k:len(v) for k,v in marts.items()},'data_origin':'Deterministic synthetic demonstration, seed 4217; dates Jan 2023–Dec 2025'}
    (REPORT/'quality_report.json').write_text(json.dumps(qa,indent=2))
    print(json.dumps(qa,indent=2))
    return tables,marts,dims

if __name__=='__main__':
    run()
