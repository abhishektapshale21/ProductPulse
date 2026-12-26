"""Generate Excel audit workbook, verified metrics and preview charts from SQL marts."""
import json, sqlite3
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter,PercentFormatter
from etl import ROOT, REPORT, clean

BLUE='#1B5FD1'; TEAL='#08A9A2'; DARK='#142840'; MUTED='#60778E'; GRID='#DBE6F1'

def analyze():
    revenue=pd.read_csv(REPORT/'RevenueMonthly.csv')
    feat=pd.read_csv(REPORT/'FeatureMonthly.csv')
    drivers=pd.read_csv(REPORT/'ChurnDrivers.csv')
    ret=pd.read_csv(REPORT/'CohortRetention.csv')
    monthly=revenue.groupby('month',as_index=False).sum(numeric_only=True)
    monthly['churn_rate']=monthly.churned_accounts/monthly.beginning_accounts.replace(0,float('nan'))
    monthly['arr']=monthly.mrr*12
    latest=monthly.iloc[-1]
    adopted=feat[feat.month==latest['month']].groupby('feature',as_index=False).sum(numeric_only=True)
    adopted['adoption_rate']=adopted.adopted_accounts/adopted.eligible_accounts
    signals=drivers.groupby(['engagement','support_bucket'],as_index=False).sum(numeric_only=True)
    signals['churn_rate']=signals.churned_accounts/signals.at_risk_accounts
    age12=ret[ret.age_months==12]
    cohortmat=ret.groupby(['cohort','age_months'],as_index=False)[['retained_accounts','cohort_size']].sum()
    cohortmat['retention']=cohortmat.retained_accounts/cohortmat.cohort_size
    heat=cohortmat.pivot(index='cohort',columns='age_months',values='retention')
    to_records=lambda x:json.loads(x.to_json(orient='records'))
    result={
      'as_of_month':str(latest['month']),
      'mrr':float(latest.mrr),'arr':float(latest.arr),'active_accounts':int(latest.active_accounts),
      'beginning_accounts':int(latest.beginning_accounts),'new_accounts':int(latest.new_accounts),
      'churned_accounts':int(latest.churned_accounts),'logo_churn_rate':float(latest.churn_rate),
      'invoiced_revenue':float(latest.invoiced_revenue),
      'adoption':to_records(adopted),
      'drivers':to_records(signals),
      'retention_age12':float(age12.retained_accounts.sum()/age12.cohort_size.sum()),
      'retention_age12_denominator':int(age12.cohort_size.sum())
    }
    (ROOT/'docs/results.json').write_text(json.dumps(result,indent=2))
    return monthly,adopted,signals,heat,result

def workbook(monthly,adopted,signals,heat,result):
    chartpath=ROOT/'assets/ProductPulse_Analysis.xlsx'
    tables,_=clean()
    with pd.ExcelWriter(chartpath,engine='xlsxwriter') as x:
        w=x.book
        dash=w.add_worksheet('Overview'); x.sheets['Overview']=dash
        dash.set_tab_color(TEAL);dash.hide_gridlines(2);dash.set_column('A:L',13);dash.set_row(0,32)
        h=w.add_format({'bold':True,'font_size':23,'font_color':'white','bg_color':DARK,'valign':'vcenter'})
        hint=w.add_format({'font_color':MUTED,'italic':True})
        lab=w.add_format({'bold':True,'font_color':DARK,'bg_color':'#DCEAF8','align':'center'})
        cur=w.add_format({'bold':True,'font_color':BLUE,'font_size':18,'num_format':'$#,##0.00','align':'center','bg_color':'#F2F7FD'})
        num=w.add_format({'bold':True,'font_color':BLUE,'font_size':18,'num_format':'#,##0','align':'center','bg_color':'#F2F7FD'})
        pct=w.add_format({'bold':True,'font_color':BLUE,'font_size':18,'num_format':'0.0%','align':'center','bg_color':'#F2F7FD'})
        dash.merge_range('A1:L1','PRODUCTPULSE | SaaS intelligence',h)
        dash.merge_range('A2:L2','Synthetic portfolio demonstration • Dec 2025 snapshot • USD',hint)
        # Documented Excel formulas use monthly mart sheet and cache independently verified values.
        last=len(monthly)+1
        colmap={c:chr(65+i) for i,c in enumerate(monthly.columns)}
        snapshots=[('A4:C4','A5:C6','Monthly recurring revenue','mrr',cur),
                   ('D4:F4','D5:F6','Annual recurring revenue','arr',cur),
                   ('G4:I4','G5:I6','Active accounts','active_accounts',num),
                   ('J4:L4','J5:L6','Logo churn rate','churn_rate',pct)]
        for r1,r2,title,col,fmt in snapshots:
            dash.merge_range(r1,title,lab); dash.merge_range(r2,'',fmt)
            val=result.get('logo_churn_rate' if col=='churn_rate' else col)
            dash.write_formula(r2.split(':')[0],f"='Monthly KPIs'!{colmap[col]}{last}",fmt,val)
        dataframes={'Monthly KPIs':monthly,'Feature Adoption':adopted,'Churn Drivers':signals,'Cohort Matrix':heat.reset_index(),
                    **{name.title():df for name,df in tables.items()}}
        for sheet,df in dataframes.items():
            df.to_excel(x,sheet_name=sheet,index=False)
            s=x.sheets[sheet];s.freeze_panes(1,0);s.set_tab_color(BLUE)
            s.autofilter(0,0,len(df),len(df.columns)-1)
            s.set_column(0,len(df.columns)-1,19)
            header=w.add_format({'bold':True,'bg_color':DARK,'font_color':'white','text_wrap':True})
            for i,c in enumerate(df.columns):s.write(0,i,str(c),header)
            for i,c in enumerate(df.columns):
                if 'rate' in str(c):s.set_column(i,i,16,w.add_format({'num_format':'0.0%'}))
                elif c in ('mrr','arr','invoiced_revenue','beginning_mrr','new_mrr','churned_mrr','amount','monthly_price'):s.set_column(i,i,18,w.add_format({'num_format':'$#,##0.00'}))
            if sheet=='Cohort Matrix':
                s.set_column(1,len(df.columns)-1,10,w.add_format({'num_format':'0%'}))
                s.conditional_format(1,1,len(df),len(df.columns)-1,{'type':'3_color_scale','min_color':'#F7C9C7','mid_color':'#F3F6DD','max_color':'#2AC1A7'})
        for col,anchor,title,color in [('mrr','A8','Recurring revenue trend',BLUE),('active_accounts','G8','Active accounts trend',TEAL)]:
            ch=w.add_chart({'type':'line'})
            idx=list(monthly.columns).index(col)
            ch.add_series({'name':title,'categories':['Monthly KPIs',1,0,len(monthly),0],'values':['Monthly KPIs',1,idx,len(monthly),idx],'line':{'color':color,'width':2.5}})
            ch.set_title({'name':title});ch.set_legend({'none':True});ch.set_x_axis({'interval_unit':6,'num_font':{'rotation':-25}});ch.set_y_axis({'major_gridlines':{'visible':True,'line':{'color':GRID}}})
            ch.set_size({'width':500,'height':276});dash.insert_chart(anchor,ch)
        dash.merge_range('A24:L24','Interpretation: see Churn Drivers and Cohort Matrix; sample data illustrates associations, not causality.',hint)

def preview(monthly,adopted,signals,heat,r):
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,
                        'text.color':DARK,'axes.labelcolor':DARK,'xtick.color':MUTED,'ytick.color':MUTED,'axes.titlecolor':DARK})
    fig=plt.figure(figsize=(15,9),facecolor='#F2F6FA')
    g=fig.add_gridspec(3,4,height_ratios=[.8,2,2],hspace=.5,wspace=.38,left=.105,right=.97,bottom=.085,top=.82)
    fig.text(.055,.945,'PRODUCTPULSE',fontsize=28,fontweight='bold',color=DARK)
    fig.text(.055,.9,'SaaS product & revenue intelligence  |  Synthetic data • Dec 2025',fontsize=13,color=MUTED)
    for i,(label,val) in enumerate([('MRR',f"${r['mrr']:,.0f}"),('ARR',f"${r['arr']:,.0f}"),('Active accounts',f"{r['active_accounts']:,}"),('Logo churn',f"{r['logo_churn_rate']:.1%}")]):
        ax=fig.add_subplot(g[0,i]);ax.set_facecolor('white');ax.set_xticks([]);ax.set_yticks([]);ax.set_frame_on(False)
        ax.text(.04,.72,label,transform=ax.transAxes,fontsize=11,color=MUTED);ax.text(.04,.22,val,transform=ax.transAxes,fontsize=25,color=BLUE,fontweight='bold')
    ax=fig.add_subplot(g[1,:2]);ax.plot(monthly.month,monthly.mrr,color=BLUE,lw=2.4);ax.fill_between(range(len(monthly)),monthly.mrr,alpha=.12,color=BLUE)
    ax.set_xticks(range(0,len(monthly),6),monthly.month.iloc[::6],rotation=25);ax.yaxis.set_major_formatter(FuncFormatter(lambda x,p:f'${x/1000:,.0f}k'));ax.set_title('Recurring revenue over time',loc='left',fontweight='bold');ax.grid(axis='y',alpha=.25)
    ax=fig.add_subplot(g[1,2:]);a=adopted.sort_values('adoption_rate');ax.barh(a.feature,a.adoption_rate,color=TEAL);ax.xaxis.set_major_formatter(PercentFormatter(1));ax.set_xlim(0,1);ax.set_title('Feature adoption (Dec 2025)',loc='left',fontweight='bold')
    for i,v in enumerate(a.adoption_rate):ax.text(min(v+.02,.93),i,f'{v:.0%}',va='center',fontsize=10)
    ax=fig.add_subplot(g[2,:2]);s=signals.sort_values('churn_rate');labels=s.engagement.map({'Low (<9)':'<9 sessions','9+ sessions':'9+ sessions'})+' / '+s.support_bucket.map({'Slow (>24h)':'slow','No slow ticket':'no slow'})
    ax.barh(labels,s.churn_rate,color=[TEAL,BLUE,BLUE,'#F2A65A']);ax.xaxis.set_major_formatter(PercentFormatter(1));ax.tick_params(axis='y',labelsize=8);ax.set_title('Next-month churn by prior signals',loc='left',fontweight='bold')
    for i,v in enumerate(s.churn_rate):ax.text(v+.001,i,f'{v:.1%}',va='center')
    ax=fig.add_subplot(g[2,2:]);h=heat.iloc[::3,:13];im=ax.imshow(h,aspect='auto',vmin=0,vmax=1,cmap='GnBu')
    ax.set_xticks([0,3,6,9,12]);ax.set_yticks(range(len(h)),h.index,fontsize=7);ax.set_xlabel('Months since acquisition');ax.set_title('Cohort retention (quarterly cohort samples)',loc='left',fontweight='bold');fig.colorbar(im,ax=ax,pad=.02,format=PercentFormatter(1))
    fig.text(.055,.02,'Preview generated from tested SQL reporting views (not a screenshot of Power BI).',color=MUTED,fontsize=9)
    fig.savefig(ROOT/'assets/analytics_preview.png',dpi=150);plt.close(fig)
if __name__=='__main__':
    vals=analyze();workbook(*vals);preview(*vals)
    print(json.dumps(vals[-1],indent=2))
