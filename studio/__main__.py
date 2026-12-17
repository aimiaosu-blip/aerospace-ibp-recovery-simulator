"""Run manufacturing EPM/IBP: python -m studio --demo."""
import argparse
import csv
import json
from pathlib import Path
from .data import demo, ingest
from .engine import plan, variances
from .diagnostics import diagnose, ollama
from .governance import Versions


def export(path, rows):
    with path.open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def run(source,output,cutoff=3,demand_factor=1.15,price_factor=1.,capacity_factor=1.,selector=None):
    out=Path(output)
    out.mkdir(parents=True,exist_ok=True)
    data,batch=ingest(source,out/'studio.sqlite')
    budget=plan(data,'Budget')
    forecast=plan(data,'Rolling forecast',cutoff,demand_factor,price_factor,capacity_factor)
    variance=variances(budget,forecast)
    insights=diagnose(forecast,variance,selector)
    versions=Versions(out/'studio.sqlite')
    try:
        versions.save(budget,'finance.planner')
        versions.save(forecast,'finance.planner')
    finally:
        versions.close()
    result=dict(batch=batch,budget=budget,forecast=forecast,variance=variance,diagnostics=insights)
    (out/'result.json').write_text(json.dumps(result,indent=2,allow_nan=False))
    export(out/'financial_plan.csv',budget['rows']+forecast['rows'])
    export(out/'capacity.csv',forecast['capacity'])
    export(out/'variance.csv',variance)
    (out/'diagnostics.json').write_text(json.dumps(insights,indent=2))
    template=Path(__file__).with_name('report.html').read_text()
    (out/'index.html').write_text(template.replace('__DATA__',json.dumps(result,allow_nan=False).replace('<','\\u003c')))
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--demo',action='store_true')
    p.add_argument('--source',type=Path,default=Path('studio-input'))
    p.add_argument('--output',type=Path,default=Path('studio-output'))
    p.add_argument('--cutoff',type=int,default=3)
    p.add_argument('--demand-factor',type=float,default=1.15)
    p.add_argument('--price-factor',type=float,default=1.)
    p.add_argument('--capacity-factor',type=float,default=1.)
    p.add_argument('--ollama-model')
    a=p.parse_args()
    if a.demo:
        demo(a.source)
    r=run(a.source,a.output,a.cutoff,a.demand_factor,a.price_factor,a.capacity_factor,ollama(a.ollama_model) if a.ollama_model else None)
    print(json.dumps(dict(run_id=r['forecast']['run_id'],output=str(a.output),mode=r['diagnostics']['mode'],status='passed')))


if __name__=='__main__':
    main()
