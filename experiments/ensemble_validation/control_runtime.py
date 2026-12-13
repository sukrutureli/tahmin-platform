"""Resolve experiment-only control runs and prove frozen forecasts were not changed."""
import argparse,hashlib,json,os,re,shutil
from datetime import date,datetime,timezone
from pathlib import Path
from urllib.request import Request,urlopen

BRANCH='experiment/ensemble-market-validation'
PROTECTED=['primary-context-before-results.json','primary-context-features.json','primary-context-ledger.json','priced-complete-before-results.json','competition-before-results.json','score-research-before-results.json','priced-before-results.json','before-results-predictions.json','conditional-before-results.json','mined-before-results.json','learned-before-results.json','selection-before-results.json','match-choice-before-results.json','score-before-results.json','frozen-today-rules.json','outcome-learning.json','score-distribution.json','input-manifest.json']

def api(path):
    req=Request('https://api.github.com/repos/'+os.environ['GITHUB_REPOSITORY']+'/'+path,headers={'Authorization':'Bearer '+os.environ['GH_TOKEN'],'Accept':'application/vnd.github+json'})
    with urlopen(req,timeout=40) as r:return json.load(r)

def select_source(runs,target,artifacts):
    name='ensemble-market-validation-'+target
    for r in runs:
        if not (r.get('head_branch')==BRANCH or (r.get('head_branch')=='main' and r.get('path')=='.github/workflows/ensemble-market-validation.yml')) or r.get('conclusion')!='success' or not (r.get('path')=='.github/workflows/ensemble-market-validation.yml' or (not r.get('path') and r.get('name','').startswith('Ensemble Market Validation'))):continue
        if any(a['name']==name and not a.get('expired') for a in artifacts(r['id'])):return str(r['id']),name
    return None

def configure(c,inputs,source=None):
    c=dict(c);target=inputs.get('target_date') or c['target_date'];date.fromisoformat(target);c['target_date']=target
    mode=inputs.get('mode') or ('control' if c.get('control_target_date')==target else 'daily')
    if mode not in ('daily','control'):raise ValueError('Invalid experiment mode')
    c['run_mode']=mode
    if inputs.get('published_ref'):c['published_ref']=inputs['published_ref']
    if mode=='control':
        if not source:raise ValueError('No successful frozen artifact for '+target+'; run daily predictions first')
        c['previous_run_id'],c['previous_artifact']=source
    if mode=='daily' and source:c['previous_run_id'],c['previous_artifact']=source
    assert re.fullmatch('[0-9a-f]{40}',c['published_ref']) and str(c['previous_run_id']).isdigit()
    assert re.fullmatch('(?:ensemble-market-validation|frozen-forecasts|primary-forecasts)-[0-9-]+',c['previous_artifact'])
    if c['previous_artifact'].startswith('frozen-forecasts-') and (mode!='control' or c['previous_run_id']!='40955966396' or target!='2026-10-30'):raise ValueError('Unverified forecast checkpoint')
    return c

def hashes(root):return {name:hashlib.sha256((root/name).read_bytes()).hexdigest() for name in PROTECTED if (root/name).exists()}

def begin(previous,output,target,source_run):
    for name in ['before-results-predictions.json','learned-before-results.json']:
        path=previous/name
        if not path.exists() or json.loads(path.read_text()).get('targetDate')!=target:raise ValueError('Missing/mismatched frozen forecasts: '+name)
    for name in ['football-replay.json','basketball-replay.json','rule-mining-dataset.json']:
        if not (previous/name).exists():raise ValueError('Incomplete control artifact: '+name)
    shutil.copytree(previous,output,dirs_exist_ok=True)
    lock={'targetDate':target,'sourceRunId':str(source_run),'startedAt':datetime.now(timezone.utc).isoformat(),'hashes':hashes(output)}
    (output/'control-lock.json').write_text(json.dumps(lock,indent=2))

def verify(output):
    lock=json.loads((output/'control-lock.json').read_text());after=hashes(output)
    # Installing the separately versioned priced layer on an older artifact may add it once.
    # Existing priced snapshots remain byte-protected on every subsequent control.
    if 'priced-before-results.json' not in lock['hashes']:after.pop('priced-before-results.json',None)
    if lock.get('sourceRunId')=='40955966396' and lock.get('targetDate')=='2026-10-30' and 'frozen-today-rules.json' not in lock['hashes']:
        after.pop('frozen-today-rules.json',None) # New exploratory report only, never an existing forecast.
    if after!=lock['hashes']:raise ValueError('Control changed frozen forecasts or fitted model files')
    lock.update({'completedAt':datetime.now(timezone.utc).isoformat(),'snapshotHashesUnchanged':True,'controlCodeSha':os.environ.get('GITHUB_SHA'),'mode':'HTTP results and settlement only; no prediction/model refit'})
    (output/'control-provenance.json').write_text(json.dumps(lock,indent=2))


def recovered_source(run,target):
    from private_reports import verify_source,SOURCE
    class Source:
        def call(self,path):return api(path.removeprefix(SOURCE+'/'))
    verify_source(Source(),api('actions/runs/'+run),run,target,True)
    exported=api('actions/runs/40075531544')
    if exported.get('conclusion')!='success' or exported.get('head_sha')!='d4205538faab9c126ccca49c9f9d816a0458094f' or exported.get('path')!='.github/workflows/export-private-experiment-reports.yml':
        raise ValueError('Recovery export not verified')
    artifacts=api('actions/runs/'+run+'/artifacts')['artifacts']
    name='ensemble-market-validation-'+target
    if not any(a['id']==12535836798 and a['name']==name and not a.get('expired') for a in artifacts):
        raise ValueError('Recovered artifact unavailable')
    return run,name

def checkpoint_source(run,target):
    if run!='40955966396' or target!='2026-10-30':raise ValueError('Unapproved checkpoint')
    r=api('actions/runs/'+run)
    if (r.get('head_branch')!=BRANCH or r.get('head_sha')!='7a9a663940afcd9582d7d410032b9c20cfea5dd8'
        or r.get('path')!='.github/workflows/ensemble-market-validation.yml' or r.get('conclusion')!='failure'
        or r.get('status')!='completed' or r.get('run_attempt')!=1):raise ValueError('Checkpoint source provenance mismatch')
    jobs=api('actions/runs/'+run+'/jobs?per_page=100')
    if jobs.get('total_count')!=1:raise ValueError('Unexpected source jobs')
    steps=jobs['jobs'][0]['steps']
    for name in ['Lock opponent model and freeze stability cohort before results','Freeze choices with available initial prices before results','Freeze separate score research candidates (daily only)','Save immutable forecasts before HTTP settlement','Verify provenance and history boundaries']:
        matched=[s for s in steps if s['name']==name]
        if len(matched)!=1 or matched[0].get('conclusion')!='success':raise ValueError('Incomplete checkpoint')
    if [(s['number'],s['name']) for s in steps if s.get('conclusion')=='failure'] != [(58,'Run ./.github/actions/private-upload'),(60,'Upload failed-run diagnostics')]:raise ValueError('Unexpected failure stage')
    matches=[a for a in api('actions/runs/'+run+'/artifacts')['artifacts'] if a['name']=='frozen-forecasts-'+target]
    if len(matches)!=1 or matches[0]['id']!=12935496972 or matches[0].get('expired') or matches[0].get('digest')!='sha256:5385cacd8118e0f5c579e4486ea3ecaa78b102d876c750eb5619f385183d5a2e':raise ValueError('Checkpoint artifact mismatch')
    return run,'frozen-forecasts-'+target

def main():
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['config','begin','verify']);p.add_argument('--settings',type=Path);p.add_argument('--previous',type=Path);p.add_argument('--output',type=Path);p.add_argument('--target-date');p.add_argument('--source-run');a=p.parse_args()
    if a.mode=='config':
        c=json.loads(a.settings.read_text());inputs={'mode':os.environ.get('INPUT_MODE',''),'target_date':os.environ.get('INPUT_TARGET_DATE',''),'published_ref':os.environ.get('INPUT_PUBLISHED_REF','')};target=inputs['target_date'] or c['target_date'];mode=inputs['mode'] or ('control' if c.get('control_target_date')==target else 'daily');source=None
        if mode=='control':
            run=os.environ.get('INPUT_SOURCE_RUN','') or str(c.get('control_source_run_id',''))
            if run:
                if not run.isdigit():raise ValueError('Invalid source run')
                source=select_source([api('actions/runs/'+run)],target,lambda i:api(f'actions/runs/{i}/artifacts')['artifacts'])
                if source is None and run=='40026399108' and target=='2026-10-24':
                    source=recovered_source(run,target)
                if source is None and run=='40955966396' and target=='2026-10-30':
                    source=checkpoint_source(run,target)
            else:
                for page in range(1,4):
                    runs=api(f'actions/runs?branch=experiment%2Fensemble-market-validation&status=success&per_page=30&page={page}')['workflow_runs']
                    source=select_source(runs,target,lambda i:api(f'actions/runs/{i}/artifacts')['artifacts'])
                    if source:break
        if mode=='daily' and os.environ.get('INPUT_SOURCE_RUN'):
            run=os.environ['INPUT_SOURCE_RUN']
            if not run.isdigit():raise ValueError('Invalid daily source run')
            source_run=api('actions/runs/'+run)
            available=api(f'actions/runs/{run}/artifacts')['artifacts']
            candidates=sorted([x['name'] for x in available if re.fullmatch(r'(?:ensemble-market-validation|primary-forecasts)-\d{4}-\d{2}-\d{2}',x['name']) and (not x['name'].startswith('primary-forecasts-') or source_run.get('head_branch')=='main') and x['name'][-10:]<target and not x.get('expired')],reverse=True)
            if source_run.get('head_branch') not in (BRANCH,'main') or source_run.get('conclusion')!='success' or source_run.get('path')!='.github/workflows/ensemble-market-validation.yml' or not candidates:raise ValueError('No verified earlier-day daily source')
            source=(run,max(candidates,key=lambda n:(n[-10:],n.startswith('primary-forecasts-'))))
        resolved=configure(c,inputs,source)
        resolved['checkpoint_recovery']='true' if resolved['previous_artifact'].startswith('frozen-forecasts-') else 'false'
        resolved['refresh_flag']='--missing-only' if (os.environ.get('INPUT_MISSING_ONLY')=='true' or (not inputs.get('mode') and c.get('refresh_missing_only'))) else ''
        with open(os.environ['GITHUB_OUTPUT'],'a') as f:
            for k in ['target_date','published_ref','previous_run_id','previous_artifact','run_mode','refresh_flag','checkpoint_recovery']:f.write(f'{k}={resolved[k]}\n')
    elif a.mode=='begin':begin(a.previous,a.output,a.target_date,a.source_run)
    else:verify(a.output)
if __name__=='__main__':main()


