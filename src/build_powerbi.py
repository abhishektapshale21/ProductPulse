"""Build a Power BI Project (PBIP) using TMSL model metadata and PBIR report JSON.
Data is embedded as compressed JSON from the generated SQL marts, not fabricated visuals.
The source can be refreshed locally without external paths or credentials.
"""
import base64, hashlib, json, uuid, zlib
from pathlib import Path
import pandas as pd
from etl import ROOT, REPORT

P=ROOT/'powerbi'
REPORT_DIR=P/'ProductPulse.Report'
SEM=P/'ProductPulse.SemanticModel'
DEF=REPORT_DIR/'definition'
BASE='https://developer.microsoft.com/json-schemas/fabric/'
SC=BASE+'item/report/definition/'
CURRENCY='$#,##0.00'
INT='#,##0'
PCT='0.0%'
MEASURES={
 'RevenueMonthly':{
  'MRR':('VAR CurrentMonth = MAX(\'Month\'[month]) RETURN CALCULATE(SUM(RevenueMonthly[mrr]), KEEPFILTERS(\'Month\'[month] = CurrentMonth))',CURRENCY),
  'ARR':('[MRR] * 12',CURRENCY),
  'Active Accounts':('VAR CurrentMonth = MAX(\'Month\'[month]) RETURN CALCULATE(SUM(RevenueMonthly[active_accounts]), KEEPFILTERS(\'Month\'[month] = CurrentMonth))',INT),
  'Beginning Accounts':('VAR CurrentMonth = MAX(\'Month\'[month]) RETURN CALCULATE(SUM(RevenueMonthly[beginning_accounts]), KEEPFILTERS(\'Month\'[month] = CurrentMonth))',INT),
  'New Accounts':('VAR CurrentMonth = MAX(\'Month\'[month]) RETURN CALCULATE(SUM(RevenueMonthly[new_accounts]), KEEPFILTERS(\'Month\'[month] = CurrentMonth))',INT),
  'Churned Accounts':('VAR CurrentMonth = MAX(\'Month\'[month]) RETURN CALCULATE(SUM(RevenueMonthly[churned_accounts]), KEEPFILTERS(\'Month\'[month] = CurrentMonth))',INT),
  'Logo Churn Rate':('DIVIDE([Churned Accounts], [Beginning Accounts])',PCT),
  'Net MRR Change':('VAR CurrentMonth = MAX(\'Month\'[month]) RETURN CALCULATE(SUM(RevenueMonthly[new_mrr])-SUM(RevenueMonthly[churned_mrr]), KEEPFILTERS(\'Month\'[month] = CurrentMonth))',CURRENCY),
  'Invoiced Revenue':('SUM(RevenueMonthly[invoiced_revenue])',CURRENCY),
  'MRR per Account':('DIVIDE([MRR],[Active Accounts])',CURRENCY),
 },
 'FeatureMonthly':{
  'Adoption Rate':('VAR CurrentMonth = MAX(\'Month\'[month]) RETURN CALCULATE(DIVIDE(SUM(FeatureMonthly[adopted_accounts]),SUM(FeatureMonthly[eligible_accounts])),KEEPFILTERS(\'Month\'[month] = CurrentMonth))',PCT),
  'Adopted Accounts':("VAR CurrentMonth = MAX('Month'[month]) RETURN IF(HASONEVALUE(FeatureMonthly[feature]),CALCULATE(SUM(FeatureMonthly[adopted_accounts]),KEEPFILTERS('Month'[month] = CurrentMonth)))",INT),
 },
 'ChurnDrivers':{
  'Driver Churn Rate':('DIVIDE(SUM(ChurnDrivers[churned_accounts]),SUM(ChurnDrivers[at_risk_accounts]))',PCT),
  'Account Month Exposures':('SUM(ChurnDrivers[at_risk_accounts])',INT),
  'Driver Churned Accounts':('SUM(ChurnDrivers[churned_accounts])',INT),
 },
 'CohortRetention':{
  'Retention Rate':('IF(HASONEVALUE(CohortRetention[age_months]),DIVIDE(SUM(CohortRetention[retained_accounts]),SUM(CohortRetention[cohort_size])))',PCT),
  'Month 12 Retention':('CALCULATE(DIVIDE(SUM(CohortRetention[retained_accounts]),SUM(CohortRetention[cohort_size])),CohortRetention[age_months]=12)',PCT),
  'Month 12 Eligible Accounts':('CALCULATE(SUM(CohortRetention[cohort_size]),CohortRetention[age_months]=12)',INT),
 }
}

def save(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
def stable(s):return str(uuid.uuid5(uuid.NAMESPACE_DNS,'productpulse.'+s))
def ident(s):return hashlib.sha1(s.encode()).hexdigest()[:20]
def prop(table,col,kind='Column'):
    return {kind:{'Expression':{'SourceRef':{'Entity':table}},'Property':col}}
def projection(table,col,kind='Column'):
    return {'field':prop(table,col,kind),'queryRef':table+'.'+col,'nativeQueryRef':col,'active':True}
def m_source(df):
    # .NET-compatible raw DEFLATE (not zlib envelope).
    payload=json.dumps(df.values.tolist(),ensure_ascii=False,separators=(',',':')).encode()
    comp=zlib.compressobj(9,zlib.DEFLATED,-15)
    packed=base64.b64encode(comp.compress(payload)+comp.flush()).decode()
    names='{'+','.join('"'+c+'"' for c in df.columns)+'}'
    changes='{'+','.join('{"'+c+'",'+('Int64.Type' if pd.api.types.is_integer_dtype(df[c]) else 'type number' if pd.api.types.is_numeric_dtype(df[c]) else 'type text')+'}' for c in df.columns)+'}'
    return ['let',f'    Source = Table.FromRows(Json.Document(Binary.Decompress(Binary.FromText("{packed}", BinaryEncoding.Base64), Compression.Deflate)), {names}),',f'    Typed = Table.TransformColumnTypes(Source, {changes}, "en-US")','in','    Typed']
def build_model():
    frames={n:pd.read_csv(REPORT/f'{n}.csv') for n in ['Month','Segment','Plan','RevenueMonthly','FeatureMonthly','ChurnDrivers','CohortRetention']}
    tables=[]
    for name,df in frames.items():
        cols=[]
        for c in df.columns:
            dtype='int64' if pd.api.types.is_integer_dtype(df[c]) else 'double' if pd.api.types.is_numeric_dtype(df[c]) else 'string'
            col={'name':c,'dataType':dtype,'sourceColumn':c,'summarizeBy':'none','lineageTag':stable(name+'.'+c)}
            # hide facts' dimension keys except cohort display/age/feature/signal categories.
            if name in MEASURES and c in ('segment','plan','month'):col['isHidden']=True
            if dtype=='double' and name=='RevenueMonthly':col['formatString']=CURRENCY
            elif dtype=='int64':col['formatString']='0'
            cols.append(col)
        tab={'name':name,'columns':cols,'lineageTag':stable(name),'partitions':[{'name':name,'mode':'import','source':{'type':'m','expression':m_source(df)}}]}
        if name in MEASURES:
            tab['measures']=[{'name':n,'expression':expr,'formatString':fmt,'lineageTag':stable(name+'.measure.'+n)} for n,(expr,fmt) in MEASURES[name].items()]
        tables.append(tab)
    rel=[]
    for fact in MEASURES:
        for dim,field in [('Segment','segment'),('Plan','plan')]+([('Month','month')] if fact!='CohortRetention' else []):
            rel.append({'name':stable(fact+'-'+dim),'fromTable':fact,'fromColumn':field,'fromCardinality':'many','toTable':dim,'toColumn':field,'toCardinality':'one','crossFilteringBehavior':'oneDirection','isActive':True})
    model={'name':'ProductPulse','compatibilityLevel':1600,'model':{'culture':'en-US','sourceQueryCulture':'en-US','defaultPowerBIDataSourceVersion':'powerBI_V3','discourageImplicitMeasures':True,'dataAccessOptions':{'legacyRedirects':True,'returnErrorValuesAsNull':True},'tables':tables,'relationships':rel,'annotations':[{'name':'PBI_QueryOrder','value':json.dumps(list(frames))},{'name':'__PBI_TimeIntelligenceEnabled','value':'0'}]}}
    save(SEM/'model.bim',model)
    save(SEM/'definition.pbism',{'$schema':BASE+'item/semanticModel/definitionProperties/1.0.0/schema.json','version':'4.0','settings':{'qnaEnabled':False}})
    return frames,model

def build_report():
    save(P/'ProductPulse.pbip',{'$schema':BASE+'pbip/pbipProperties/1.0.0/schema.json','version':'1.0','artifacts':[{'report':{'path':'ProductPulse.Report'}}],'settings':{'enableAutoRecovery':True}})
    save(REPORT_DIR/'definition.pbir',{'$schema':BASE+'item/report/definitionProperties/2.0.0/schema.json','version':'4.0','datasetReference':{'byPath':{'path':'../ProductPulse.SemanticModel'}}})
    save(DEF/'version.json',{'$schema':SC+'versionMetadata/1.0.0/schema.json','version':'2.0.0'})
    # Standard desktop built-in theme. Custom theme also provided as standalone import.
    theme='CY25SU12'
    save(DEF/'report.json',{'$schema':SC+'report/3.1.0/schema.json','themeCollection':{'baseTheme':{'name':theme,'reportVersionAtImport':{'visual':'2.5.0','report':'3.1.0','page':'2.0.0'},'type':'SharedResources'}},'resourcePackages':[{'name':'SharedResources','type':'SharedResources','items':[{'name':theme,'path':f'BaseThemes/{theme}.json','type':'BaseTheme'}]}],'settings':{'defaultFilterActionIsDataFilter':True,'defaultDrillFilterOtherVisuals':True}})
    save(P/'ProductPulse.theme.json',{'name':'ProductPulse','dataColors':['#1B5FD1','#08A9A2','#F2A65A','#62798C','#724DC5','#E1695C'],'background':'#F2F6FA','foreground':'#142840','tableAccent':'#1B5FD1'})
    ids=[]
    def page(label):
        pid=ident(label);ids.append(pid); path=DEF/'pages'/pid
        save(path/'page.json',{'$schema':SC+'page/2.0.0/schema.json','name':pid,'displayName':label,'displayOption':'FitToPage','height':720,'width':1280})
        return path
    def visual(path, name, typ, xywh, roles, order, sort=None):
        vid=ident(path.name+'-'+name);x,y,w,h=xywh
        q={'queryState':{role:{'projections':[projection(*p) for p in fields]} for role,fields in roles.items()}}
        if sort:
            t,c,k,d=sort;q['sortDefinition']={'sort':[{'field':prop(t,c,k),'direction':d}]}
        v={'$schema':SC+'visualContainer/2.0.0/schema.json','name':vid,'position':{'x':x,'y':y,'z':order*1000,'width':w,'height':h,'tabOrder':order*1000},'visual':{'visualType':typ,'query':q,'drillFilterOtherVisuals':True,
           'visualContainerObjects':{'title':[{'properties':{'show':{'expr':{'Literal':{'Value':'true'}}},'text':{'expr':{'Literal':{'Value':"'"+name.replace("'","''")+"'"}}}}}]}}}
        save(path/'visuals'/vid/'visual.json',v)
    C=lambda t,c:(t,c,'Column'); M=lambda t,c:(t,c,'Measure')
    def slicers(path,month=True):
        if month:visual(path,'Reporting month','slicer',(18,16,372,66),{'Values':[C('Month','month')]},1)
        else:visual(path,'Cohort','slicer',(18,16,372,66),{'Values':[C('CohortRetention','cohort')]},1)
        visual(path,'Segment','slicer',(410,16,420,66),{'Values':[C('Segment','segment')]},2)
        visual(path,'Plan','slicer',(850,16,412,66),{'Values':[C('Plan','plan')]},3)
    p=page('01 • Revenue & retention');slicers(p)
    for i,n in enumerate(['MRR','ARR','Active Accounts','Logo Churn Rate']):
        visual(p,n,'card',(18+i*314,99,296,122),{'Values':[M('RevenueMonthly',n)]},4+i)
    visual(p,'MRR by month','lineChart',(18,240,620,222),{'Category':[C('Month','month')],'Y':[M('RevenueMonthly','MRR')]},8,('Month','month','Column','Ascending'))
    visual(p,'Accounts by month','lineChart',(650,240,612,222),{'Category':[C('Month','month')],'Y':[M('RevenueMonthly','Active Accounts')]},9,('Month','month','Column','Ascending'))
    visual(p,'New and churned accounts by month','clusteredColumnChart',(18,478,620,224),{'Category':[C('Month','month')],'Y':[M('RevenueMonthly','New Accounts'),M('RevenueMonthly','Churned Accounts')]},10,('Month','month','Column','Ascending'))
    visual(p,'MRR by plan','clusteredBarChart',(650,478,612,224),{'Category':[C('Plan','plan')],'Y':[M('RevenueMonthly','MRR')]},11,('RevenueMonthly','MRR','Measure','Descending'))
    p=page('02 • Feature adoption');slicers(p)
    visual(p,'Latest selected month feature adoption','clusteredBarChart',(18,99,614,280),{'Category':[C('FeatureMonthly','feature')],'Y':[M('FeatureMonthly','Adoption Rate')]},4,('FeatureMonthly','Adoption Rate','Measure','Descending'))
    visual(p,'Adoption by segment','clusteredColumnChart',(650,99,612,280),{'Category':[C('Segment','segment')],'Series':[C('FeatureMonthly','feature')],'Y':[M('FeatureMonthly','Adoption Rate')]},5)
    visual(p,'Adoption trend by feature','lineChart',(18,396,1244,306),{'Category':[C('Month','month')],'Series':[C('FeatureMonthly','feature')],'Y':[M('FeatureMonthly','Adoption Rate')]},6,('Month','month','Column','Ascending'))
    p=page('03 • Churn driver analysis');slicers(p)
    visual(p,'Account-month exposures','card',(18,100,400,120),{'Values':[M('ChurnDrivers','Account Month Exposures')]},4)
    visual(p,'Observed churn events','card',(435,100,400,120),{'Values':[M('ChurnDrivers','Driver Churned Accounts')]},5)
    visual(p,'Observed transition churn rate','card',(850,100,412,120),{'Values':[M('ChurnDrivers','Driver Churn Rate')]},6)
    visual(p,'Churn by prior engagement and slow ticket','clusteredColumnChart',(18,238,615,232),{'Category':[C('ChurnDrivers','engagement')],'Series':[C('ChurnDrivers','support_bucket')],'Y':[M('ChurnDrivers','Driver Churn Rate')]},7)
    visual(p,'Account-month exposure by prior support','clusteredBarChart',(650,238,612,232),{'Category':[C('ChurnDrivers','support_bucket')],'Y':[M('ChurnDrivers','Account Month Exposures')]},8)
    visual(p,'Churn timeline by engagement','lineChart',(18,484,1244,218),{'Category':[C('Month','month')],'Series':[C('ChurnDrivers','engagement')],'Y':[M('ChurnDrivers','Driver Churn Rate')]},9,('Month','month','Column','Ascending'))
    p=page('04 • Cohort retention');slicers(p,False)
    visual(p,'Month 12 retention','card',(18,100,610,120),{'Values':[M('CohortRetention','Month 12 Retention')]},4)
    visual(p,'Month 12 eligible accounts','card',(650,100,612,120),{'Values':[M('CohortRetention','Month 12 Eligible Accounts')]},5)
    visual(p,'Cohort retention by age','pivotTable',(18,236,1244,466),{'Rows':[C('CohortRetention','cohort')],'Columns':[C('CohortRetention','age_months')],'Values':[M('CohortRetention','Retention Rate')]},6)
    save(DEF/'pages'/'pages.json',{'$schema':SC+'pagesMetadata/1.0.0/schema.json','pageOrder':ids,'activePageName':ids[0]})

def main():
    frames,model=build_model();build_report()
    with (P/'measures.dax').open('w') as f:
        f.write('// Create each named measure separately in Power BI. Table in comment.\n')
        for table, measures in MEASURES.items():
            f.write('\n// '+table+'\n')
            for name,(expression,fmt) in measures.items():f.write(f'{name} = {expression}\n// Format: {fmt}\n')
    print(f"Built model: {len(model['model']['tables'])} tables, {len(model['model']['relationships'])} relationships, {sum(map(len,MEASURES.values()))} DAX measures")
    print(f"Built {len(list(DEF.rglob('page.json')))} pages and {len(list(DEF.rglob('visual.json')))} visuals")
if __name__=='__main__':main()
