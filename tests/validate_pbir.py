"""Validate report metadata against official Microsoft JSON schema URLs.
Network required; no Power BI credentials; does not run/render DAX or Power BI Desktop.
"""
import json, urllib.request, time
from pathlib import Path
from functools import lru_cache
from jsonschema import Draft7Validator
from referencing import Registry, Resource
ROOT=Path(__file__).resolve().parents[1]
cache={}
@lru_cache(maxsize=None)
def retrieve(url):
    if not url.startswith('https://developer.microsoft.com/json-schemas/fabric/'):
        raise ValueError('Unexpected schema reference: '+url)
    # Microsoft's published schema files are mirrored in the official schema repo.
    fallback=url.replace('https://developer.microsoft.com/json-schemas/','https://raw.githubusercontent.com/microsoft/json-schemas/main/')
    err=None
    for u in (url,fallback,url):
        try:
            with urllib.request.urlopen(u,timeout=10) as r: data=json.load(r)
            cache[url]=data
            return Resource.from_contents(data)
        except Exception as e:
            err=e
    raise RuntimeError(f'Unable to retrieve official schema: {url}') from err

def run():
    count=0
    files=sorted([p for p in (ROOT/'powerbi').rglob('*') if p.suffix in ['.json','.pbip','.pbir','.pbism'] and p.is_file()])
    registry=Registry(retrieve=retrieve)
    for p in files:
        obj=json.loads(p.read_text(encoding='utf8'))
        if '$schema' not in obj:continue
        url=obj['$schema'];res=retrieve(url);schema=res.contents
        Draft7Validator(schema,registry=registry.with_resource(url,res)).validate(obj)
        count+=1
    print(f'{count} PBIP/PBIR documents passed official JSON schema validation ({len(cache)} schemas retrieved).')
if __name__=='__main__':run()
