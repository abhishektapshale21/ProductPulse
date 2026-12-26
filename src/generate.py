"""Reproducible synthetic data generator. No external/customer data."""
from pathlib import Path
import calendar
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw"
MONTHS = pd.period_range("2023-01", "2025-12", freq="M")
FEATURES = ["analytics", "automation", "collaboration", "integrations"]
PLAN = {"Starter": 49, "Growth": 149, "Scale": 399}
SEED = 4217
N = 1200

def generate():
    RAW.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED)
    accounts, subs, usage, tickets, invoices = [], [], [], [], []
    for i in range(1, N+1):
        cid, sid = f"C{i:05}", f"S{i:05}"
        p = int(rng.choice(len(MONTHS), p=np.linspace(1,1.6,len(MONTHS))/np.linspace(1,1.6,len(MONTHS)).sum()))
        month = MONTHS[p]
        start = month.start_time + pd.Timedelta(days=int(rng.integers(0, 21)))
        seg = str(rng.choice(["Small business","Mid-market","Enterprise"], p=[.60,.30,.10]))
        plan = str(rng.choice(list(PLAN), p={"Small business":[.75,.23,.02],"Mid-market":[.12,.72,.16],"Enterprise":[.03,.22,.75]}[seg]))
        region = str(rng.choice(["APAC","EMEA","North America"], p=[.40,.27,.33]))
        channel = str(rng.choice(["Organic","Referral","Paid search","Partner"],p=[.39,.20,.29,.12]))
        accounts.append([cid, start.date(), seg, region, channel])
        base_sessions = int(rng.choice([4,11,24,42], p=[.18,.32,.34,.16]))
        end = None
        prev_sessions, prev_slow = 20, False
        for j in range(p,len(MONTHS)):
            m=MONTHS[j]
            first, last=m.start_time,m.end_time.normalize()
            lo=max(first,start)
            # Cancellation is decided on prior-month signals, never on future data.
            risk=(.012+(.048 if prev_sessions<9 else .0)+(.043 if prev_slow else .0)
                  +(.008 if seg=="Small business" else 0))
            if j>p and rng.random()<risk:
                end=first+pd.Timedelta(days=int(rng.integers(1,min(21,calendar.monthrange(first.year,first.month)[1]))))
            hi=min(last,end-pd.Timedelta(days=1)) if end is not None else last
            days=(hi-lo).days+1
            if days<1:
                break
            sessions=max(0,int(rng.poisson(base_sessions * days/calendar.monthrange(first.year,first.month)[1])))
            weights=np.array([.45,.19,.23,.13])
            if plan=="Starter": weights=np.array([.63,.09,.24,.04])
            elif plan=="Scale": weights=np.array([.31,.26,.21,.22])
            # Separate feature sessions, sum equals sessions, even when zero.
            counts=rng.multinomial(sessions,weights).tolist()
            day=lo+pd.Timedelta(days=int(rng.integers(days)))
            usage.append([f"U{len(usage)+1:07}",sid,day.date(),sessions,*counts])
            slow=False
            for k in range(int(rng.poisson(.25+(.4 if base_sessions<10 else 0)))):
                created=lo+pd.Timedelta(days=int(rng.integers(days)))
                resolution=round(float(np.clip(rng.lognormal(2.3,1.0),1,120)),1)
                slow |= resolution>24
                subject=str(rng.choice(["Billing","Bug","How-to","Performance"],p=[.21,.29,.32,.18]))
                tickets.append([f"T{len(tickets)+1:07}",sid,created.date(),subject,resolution])
            days_in_month=calendar.monthrange(first.year,first.month)[1]
            charge=round(PLAN[plan]*days/days_in_month,2)
            invoices.append([f"I{len(invoices)+1:07}",sid,str(m),lo.date(),charge,"USD"])
            prev_sessions,prev_slow=sessions,slow
            if end is not None: break
        subs.append([sid,cid,start.date(),end.date() if end is not None else None,plan,PLAN[plan],"USD"])
    tables = {
        "customers": pd.DataFrame(accounts,columns=["customer_id","signup_date","segment","region","acquisition_channel"]),
        "subscriptions": pd.DataFrame(subs,columns=["subscription_id","customer_id","start_date","cancel_date","plan","monthly_price","currency"]),
        "usage": pd.DataFrame(usage,columns=["usage_id","subscription_id","observed_date","sessions",*FEATURES]),
        "support": pd.DataFrame(tickets,columns=["ticket_id","subscription_id","created_date","category","resolution_hours"]),
        "invoices": pd.DataFrame(invoices,columns=["invoice_id","subscription_id","service_month","invoice_date","amount","currency"]),
    }
    # Deliberately add exact duplicate rows and stray whitespace in text fields.
    # Never manufacture broken dates or keys; cleaning is verifiable.
    for name,frame in tables.items():
        duplicate=frame.sample(n=max(1,len(frame)//1000), random_state=SEED)
        dirty=pd.concat([frame,duplicate],ignore_index=True).sample(frac=1,random_state=SEED).reset_index(drop=True)
        text={"customers":"segment","subscriptions":"plan","usage":None,"support":"category","invoices":"currency"}[name]
        if text:
            dirty.loc[dirty.index[::137],text]=dirty.loc[dirty.index[::137],text].astype(str).map(lambda x:" "+x+" ")
        dirty.to_csv(RAW/f"{name}.csv",index=False)
    print("Synthetic raw data:",{k:len(v) for k,v in tables.items()})

if __name__=="__main__":
    generate()
