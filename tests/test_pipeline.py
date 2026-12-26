"""Independent reconciliation and native-project integrity checks (unittest)."""
import base64, json, re, sqlite3, sys, unittest, zlib
from pathlib import Path
import pandas as pd
from pandas.testing import assert_frame_equal

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from etl import clean,check,REPORT

class QualityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tables,_=clean()
        cls.revenue=pd.read_csv(REPORT/'RevenueMonthly.csv')
        cls.features=pd.read_csv(REPORT/'FeatureMonthly.csv')
        cls.drivers=pd.read_csv(REPORT/'ChurnDrivers.csv')
        cls.cohort=pd.read_csv(REPORT/'CohortRetention.csv')

    def test_data_quality_and_sql_views(self):
        with sqlite3.connect(REPORT/'productpulse.sqlite') as c:
            self.assertEqual(sum(check(c).values()),0)
            self.assertEqual(c.execute('select count(*) from customers').fetchone()[0],1200)
            self.assertEqual(c.execute('select count(*) from month_spine').fetchone()[0],36)

    def test_all_36_month_snapshots_independently(self):
        subs=self.tables['subscriptions']
        start=pd.to_datetime(subs.start_date)
        end=pd.to_datetime(subs.cancel_date)
        for m in pd.period_range('2023-01','2025-12',freq='M'):
            first,last=m.start_time,m.end_time.normalize()
            eop=(start<=last)&(end.isna()|(end>last))
            bop=(start<first)&(end.isna()|(end>=first))
            churn=end.between(first,last)
            new=start.between(first,last)
            sql=self.revenue[self.revenue.month==str(m)].sum(numeric_only=True)
            self.assertEqual(int(sql.active_accounts),int(eop.sum()),str(m))
            self.assertEqual(int(sql.beginning_accounts),int(bop.sum()),str(m))
            self.assertEqual(int(sql.churned_accounts),int(churn.sum()),str(m))
            self.assertEqual(int(sql.new_accounts),int(new.sum()),str(m))
            self.assertAlmostEqual(sql.mrr,subs.loc[eop,'monthly_price'].sum(),places=2)
            self.assertAlmostEqual(sql.invoiced_revenue,self.tables['invoices'].loc[self.tables['invoices'].service_month==str(m),'amount'].sum(),places=2)
            self.assertEqual(sql.beginning_accounts+sql.new_accounts-sql.churned_accounts,sql.active_accounts)
    
    def test_latest_adoption_independent(self):
        s=self.tables['subscriptions']
        end=pd.to_datetime(s.cancel_date);start=pd.to_datetime(s.start_date)
        active=s.loc[(start<=pd.Timestamp('2025-12-31'))&(end.isna()|(end>pd.Timestamp('2025-12-31'))),'subscription_id']
        u=self.tables['usage']
        u=u[u.subscription_id.isin(active)&u.observed_date.str.startswith('2025-12')]
        self.assertEqual(len(u),len(active))
        for f in ['analytics','automation','collaboration','integrations']:
            observed=self.features[(self.features.feature==f.title())&(self.features.month=='2025-12')].sum(numeric_only=True)
            self.assertEqual(observed.adopted_accounts,(u[f]>0).sum())
            self.assertEqual(observed.eligible_accounts,len(active))

    def test_driver_totals_and_age12(self):
        s=self.tables['subscriptions']
        expected_churn=s.cancel_date.notna().sum()
        self.assertEqual(self.drivers.churned_accounts.sum(), expected_churn)
        self.assertEqual(self.drivers.at_risk_accounts.sum(),self.revenue.beginning_accounts.sum())
        periods=pd.to_datetime(s.start_date).dt.to_period('M')
        elig=periods<=pd.Period('2024-12',freq='M')
        due=(periods[elig]+12).dt.to_timestamp('M')
        cancel=pd.to_datetime(s.loc[elig,'cancel_date'])
        retained=(cancel.isna()|(cancel>due)).sum()
        act=self.cohort[self.cohort.age_months==12].sum(numeric_only=True)
        self.assertEqual(act.cohort_size,elig.sum())
        self.assertEqual(act.retained_accounts,retained)

    def test_powerbi_embedded_data_and_references(self):
        p=ROOT/'powerbi'; model=json.loads((p/'ProductPulse.SemanticModel/model.bim').read_text())['model']
        tf={t['name']:t for t in model['tables']}
        for name,t in tf.items():
            exp='\n'.join(t['partitions'][0]['source']['expression'])
            encoded=re.search(r'Binary.FromText\("([^"]+)"',exp).group(1)
            rows=json.loads(zlib.decompress(base64.b64decode(encoded),-15))
            df=pd.read_csv(REPORT/f'{name}.csv')
            assert_frame_equal(pd.DataFrame(rows,columns=df.columns),df,check_dtype=False)
        for rel in model['relationships']:
            f,t=rel['fromTable'],rel['toTable']
            fs=pd.read_csv(REPORT/f'{f}.csv')[rel['fromColumn']]
            ts=pd.read_csv(REPORT/f'{t}.csv')[rel['toColumn']]
            self.assertTrue(ts.is_unique)
            self.assertTrue(set(fs).issubset(set(ts)))
        for vp in (p/'ProductPulse.Report/definition').rglob('visual.json'):
            v=json.loads(vp.read_text())
            for state in v['visual']['query']['queryState'].values():
                for proj in state['projections']:
                    kind,obj=next(iter(proj['field'].items()))
                    tab=obj['Expression']['SourceRef']['Entity'];field=obj['Property']
                    key='columns' if kind=='Column' else 'measures'
                    self.assertIn(field,{x['name'] for x in tf[tab][key]},f'{vp}: {tab}.{field}')

if __name__=='__main__':
    unittest.main(verbosity=2)
