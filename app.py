"""FastAPI web/API layer and SQLite-backed, isolated demo workspaces."""
import csv, io, json, os, re, secrets, sqlite3
from pathlib import Path
from contextlib import contextmanager
from datetime import date
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from scheduler import generate, validate, month_dates, hard_status, DAYS, STATUSES, BLOCKS, POLICIES
from seed import seed

ROOT=Path(__file__).resolve().parent
DB=Path(os.environ.get('ROSTER_DB',str(ROOT/'roster.db')))
app=FastAPI(title='Smart Roster Management')
app.mount('/static',StaticFiles(directory=ROOT/'static'),name='static')


@contextmanager
def connect():
    DB.parent.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(DB,timeout=30)
    try:
        db.execute('CREATE TABLE IF NOT EXISTS workspaces (id TEXT PRIMARY KEY, data TEXT NOT NULL)')
        with db:
            yield db
    finally:
        db.close()


def load(db, key):
    row=db.execute('SELECT data FROM workspaces WHERE id=?',(key,)).fetchone()
    if row:return json.loads(row[0])
    s=seed();db.execute('INSERT INTO workspaces VALUES (?,?)',(key,json.dumps(s)));return s


def save(db,key,s):db.execute('UPDATE workspaces SET data=? WHERE id=?',(json.dumps(s),key))


def workspace(request):
    key=request.cookies.get('roster_workspace','')
    return key if re.fullmatch(r'[0-9a-f]{48}',key) else secrets.token_hex(24)


def response(data,key):
    r=JSONResponse(data);r.set_cookie('roster_workspace',key,httponly=True,samesite='strict',max_age=60*60*24*30);return r


def month_check(m):
    if not isinstance(m,str) or not re.fullmatch(r'20\d\d-(0[1-9]|1[0-2])',m):raise ValueError('Select a valid month (2000–2099).')
    return m


def date_check(d):
    if not isinstance(d,str) or date.fromisoformat(d).isoformat()!=d:raise ValueError('Select a valid date.')
    return d


def name_check(n):
    if not isinstance(n,str) or not n.strip() or len(n)>100:raise ValueError('Enter a name (1–100 characters).')
    return n.strip()


def choice(v,choices):
    if v not in choices:raise ValueError(f'Invalid selection: {v}')
    return v


def get(s,kind,id):
    return next((e for e in s[kind] if e['id']==id),None)


def existing(s,kind,id):
    e=get(s,kind,id)
    if not e:raise ValueError(f'Unknown {kind} selection.')
    return e


def uid(prefix):return prefix+secrets.token_hex(4)


def integer(v,low,high):
    n=int(v)
    if not low<=n<=high:raise ValueError(f'Value must be between {low} and {high}.')
    return n


def snapshot(s,m):
    return {'data':s,'month':m,'result':validate(s,m,s['rosters'][m]) if m in s['rosters'] else None}


def unpublish(s):s['published']=[]


def mutate(s,m,p):
    action=p['action'];eid=p.get('employee');rid=p.get('rule')
    if action=='reset':return seed()
    if action=='generate':s['rosters'][m]=generate(s,m);s['published']=[x for x in s['published'] if x!=m];return s
    if action=='publish':
        if m not in s['rosters'] or validate(s,m,s['rosters'][m])['mandatory']:raise ValueError('Resolve mandatory issues before publishing.')
        if m not in s['published']:s['published'].append(m)
        return s
    if action=='edit_day':
        existing(s,'employees',eid);d=date_check(p['date']);status=choice(p['status'],STATUSES)
        if m not in s['rosters'] or not d.startswith(m+'-'):raise ValueError('Generate the selected month first.')
        s['rosters'][m][d][eid]=status
    elif action in ('event','remove_event'):
        emp=existing(s,'employees',eid);d=date_check(p['date']);s['events']=[e for e in s['events'] if (e['employee'],e['date'])!=(eid,d)]
        if action=='event':s['events'].append({'employee':eid,'date':d,'status':choice(p['status'],['L','CO','U'])})
        if d[:7] in s['rosters']:
            s['rosters'][d[:7]][d][eid]=hard_status(s,emp,date.fromisoformat(d)) or 'W'
    elif action in ('holiday','remove_holiday'):
        d=date_check(p['date'])
        if action=='holiday':s['holidays'][d]=name_check(p['name'])
        else:s['holidays'].pop(d,None)
        # Reconcile just affected day, preserving manual offs where possible.
        if d[:7] in s['rosters']:
            for e in s['employees']:
                row=s['rosters'][d[:7]][d];h=hard_status(s,e,date.fromisoformat(d))
                if h or row.get(e['id'])=='H':row[e['id']]=h or 'W'
    elif action in ('assignment','remove_assignment','backup'):
        existing(s,'employees',eid);existing(s,'rules',rid);d=p.get('date') or ''
        if d:date_check(d)
        a={'employee':eid,'rule':rid,'date':d}
        if action=='remove_assignment':s['assignments']=[x for x in s['assignments'] if x!=a]
        else:
            if action=='backup':
                if m not in s['rosters'] or not d.startswith(m+'-'):raise ValueError('Generate roster first.')
                issues=validate(s,m,s['rosters'][m])['issues']
                if not any(x.get('rule')==rid and x['date']==d and eid in [b['id'] for b in x.get('backups',[])] for x in issues):raise ValueError('Backup is no longer available. Refresh validation.')
            if a not in s['assignments']:s['assignments'].append(a)
    elif action=='employee':
        pod=existing(s,'pods',p['pod']);blocks=p['blocks']
        if not isinstance(blocks,list) or not blocks or any(b not in BLOCKS for b in blocks):raise ValueError('Choose at least one valid block.')
        e={'id':p.get('id') or uid('E'),'name':name_check(p['name']),'pod':pod['id'],'blocks':sorted(set(blocks)),'preferred_off':integer(p['preferred_off'],0,6),'off_mode':choice(p['off_mode'],['fixed','preferred']),'holiday_off':bool(p['holiday_off'])}
        old=get(s,'employees',e['id'])
        if old:old.update(e)
        else:
            s['employees'].append(e)
            for roster in s['rosters'].values():
                for d,row in roster.items():row[e['id']]=hard_status(s,e,date.fromisoformat(d)) or 'W'
    elif action in ('brand','process','pod'):
        kind={'brand':'brands','process':'processes','pod':'pods'}[action];e={'id':p.get('id') or uid(action[0].upper()),'name':name_check(p['name'])}
        if action=='pod':
            e['lead']=p.get('lead') or ''
            if e['lead']:
                lead=existing(s,'employees',e['lead'])
                if lead['pod']!=e['id']:raise ValueError('Pod lead must belong to this pod. Create the pod first, then move/add an employee and edit the pod.')
        old=get(s,kind,e['id']);old.update(e) if old else s[kind].append(e)
    elif action=='rule':
        brand=existing(s,'brands',p['brand']);process=existing(s,'processes',p['process']);block=choice(p['block'],BLOCKS)
        r={'id':p.get('id') or uid('R'),'brand':brand['id'],'process':process['id'],'block':block,'policy':choice(p['policy'],POLICIES),'minimum':integer(p['minimum'],0,30),'overrides':{str(integer(k,0,6)):integer(v,0,30) for k,v in p.get('overrides',{}).items()}}
        if any(x['id']!=r['id'] and (x['brand'],x['process'],x['block'])==(r['brand'],r['process'],r['block']) for x in s['rules']):raise ValueError('A rule already exists for that brand/process/block.')
        old=get(s,'rules',r['id']);old.update(r) if old else s['rules'].append(r)
    else:raise ValueError('Unknown action.')
    unpublish(s);return s


@app.get('/')
def index():return FileResponse(ROOT/'static'/'index.html')

@app.get('/api/state')
def state(request:Request,month:str='2026-12'):
    key=workspace(request)
    try:
        month_check(month)
        with connect() as db:s=load(db,key)
        return response(snapshot(s,month),key)
    except ValueError as exc:raise HTTPException(400,str(exc))

@app.post('/api/action')
async def action(request:Request):
    key=workspace(request)
    try:
        p=await request.json();m=month_check(p['month'])
        with connect() as db:
            db.execute('BEGIN IMMEDIATE');s=load(db,key);s=mutate(s,m,p);save(db,key,s)
        return response(snapshot(s,m),key)
    except (ValueError,KeyError,TypeError,AttributeError) as exc:raise HTTPException(400,str(exc))

@app.get('/api/export')
def export(request:Request,month:str='2026-12'):
    try:month_check(month)
    except ValueError as exc:raise HTTPException(400,str(exc))
    key=workspace(request)
    with connect() as db:s=load(db,key)
    if month not in s['rosters']:raise HTTPException(400,'Generate a roster first.')
    data=validate(s,month,s['rosters'][month]);out=io.StringIO();w=csv.writer(out)
    def safe(v):return "'"+v if v and v[0] in '=+-@\t\r' else v
    ds=[d.isoformat() for d in month_dates(month)];w.writerow(['Employee','Pod']+ds)
    for e in s['employees']:w.writerow([safe(e['name']),safe(e['pod'])]+[data['actual'][d][e['id']] for d in ds])
    return Response(out.getvalue(),media_type='text/csv',headers={'Content-Disposition':f'attachment; filename="roster-{month}.csv"'})

@app.get('/health')
def health():return {'status':'ok'}

if __name__=='__main__':
    import uvicorn
    uvicorn.run(app,host='0.0.0.0',port=int(os.environ.get('PORT',8000)))
