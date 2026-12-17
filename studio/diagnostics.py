"""Evidence-bound diagnostics. Optional LLM can prioritize valid candidates only."""
import copy
import json
from .engine import digest


def diagnose(run, variance, selector=None):
    sources, candidates = {}, []
    def add(kind, row, text):
        identity = ':'.join(str(row[k]) for k in ('plant','product','month'))
        sid = kind+':'+identity
        sources[sid] = copy.deepcopy(row)
        candidates.append(dict(id=sid, kind=kind, interpretation=text, evidence_ids=[sid]))
    for row in variance:
        if abs(row['revenue_variance']) > 1e-8:
            add('variance', row, 'Revenue differs from budget. Inspect the reconciled price and volume effects; this is not a causal attribution to external events.')
    for row in run['rows']:
        if row['backlog'] > 0:
            add('service_risk', row, 'Demand remains unserved under the modeled material and shared capacity limits.')
        if row['cash_flow'] < 0:
            add('cash_risk', row, 'Net operating cash outflow requires liquidity review; profit is not cash.')
    mode, reason, selected = 'deterministic', 'No model requested', candidates
    if selector and candidates:
        try:
            result = selector(copy.deepcopy(candidates))
            ids = result['selected_ids']
            known = {c['id']:c for c in candidates}
            if set(result) != {'selected_ids'} or not isinstance(ids,list) or not ids or len(ids)!=len(set(ids)) or any(i not in known for i in ids):
                raise ValueError('Invalid candidate selection')
            selected = [known[i] for i in ids]
            if {c['kind'] for c in selected} != {c['kind'] for c in candidates}:
                raise ValueError('Model omitted a risk category')
            mode, reason = 'local_llm_prioritization', None
        except Exception as e:
            reason = 'Selector rejected or unavailable: '+type(e).__name__
    return dict(run_id=run['run_id'], mode=mode, fallback_reason=reason, evidence_hash=digest(sources), sources=sources, insights=selected)


def ollama(model):
    import urllib.request
    def select(candidates):
        # Bounded sample retains each category, with complete evidence kept locally.
        sample=[]
        for kind in sorted({c['kind'] for c in candidates}):
            sample.extend([c for c in candidates if c['kind']==kind][:3])
        payload=dict(model=model, stream=False, format='json', prompt='Select known candidate IDs covering every kind. Return only {"selected_ids": [ids]}. Do not calculate or invent facts. Candidates: '+json.dumps(sample))
        request=urllib.request.Request('http://127.0.0.1:11434/api/generate', data=json.dumps(payload).encode(), headers={'Content-Type':'application/json'})
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=30) as response:
            return json.loads(json.load(response)['response'])
    return select
