"""Deterministic, capacity-aware roster planning. No external solver required."""
from calendar import monthrange
from collections import defaultdict
from datetime import date, timedelta

DAYS = ['Mon','Tue','Wed','Thu','Fri','Sat','Sun']
STATUSES = ['W','WO','H','L','CO','U']
BLOCKS = ['AM','PM']
POLICIES = ['365','NO_HOLIDAYS','NO_SUN_HOLIDAYS']


def month_dates(month):
    y,m=map(int, month.split('-'))
    return [date(y,m,i) for i in range(1,monthrange(y,m)[1]+1)]


def required(rule, day, holidays):
    if rule['policy'] != '365' and day.isoformat() in holidays:
        return 0
    if rule['policy']=='NO_SUN_HOLIDAYS' and day.weekday()==6:
        return 0
    return int(rule.get('overrides',{}).get(str(day.weekday()),rule['minimum']))


def hard_status(state, emp, day):
    ds=day.isoformat()
    event=next((e['status'] for e in state['events'] if e['employee']==emp['id'] and e['date']==ds),None)
    if event: return event
    if emp['holiday_off'] and ds in state['holidays']: return 'H'
    if emp['off_mode']=='fixed' and day.weekday()==emp['preferred_off']: return 'WO'
    return None


def day_match(state, day, statuses):
    """Maximum bipartite matching: each demand unit gets a unique employee/block."""
    ds=day.isoformat(); employees={e['id']:e for e in state['employees']}
    rules={r['id']:r for r in state['rules']}
    assigned=defaultdict(set)
    for a in state['assignments']:
        if not a.get('date') or a['date']==ds: assigned[a['rule']].add(a['employee'])
    demand={r['id']:required(r,day,state['holidays']) for r in rules.values()}
    candidates={}
    for rid,r in rules.items():
        candidates[rid]=sorted(eid for eid in assigned[rid] if eid in employees and statuses.get(eid)=='W' and not hard_status(state,employees[eid],day) and r['block'] in employees[eid]['blocks'])
    units=[(rid,i) for rid,n in demand.items() for i in range(n)]
    units.sort(key=lambda u:(len(candidates[u[0]]),u))
    occupied={}
    def augment(unit,seen):
        rid=unit[0]; block=rules[rid]['block']
        for eid in candidates[rid]:
            slot=(eid,block)
            if slot in seen: continue
            seen.add(slot)
            if slot not in occupied or augment(occupied[slot],seen):
                occupied[slot]=unit; return True
        return False
    for unit in units: augment(unit,set())
    staffed=defaultdict(list)
    for (eid,block),unit in occupied.items(): staffed[unit[0]].append(eid)
    return demand,dict(staffed),assigned,candidates,occupied


def week_groups(days):
    groups=defaultdict(list)
    for d in days: groups[d.isocalendar()[:2]].append(d)
    return list(groups.values())


def generate(state, month):
    days=month_dates(month)
    roster={d.isoformat():{e['id']:hard_status(state,e,d) or 'W' for e in state['employees']} for d in days}
    # Each full Monday-Sunday week gets one weekly off. Boundary weeks use
    # a preferred day when present; cross-month fairness is intentionally not inferred.
    for week in week_groups(days):
        for e in state['employees']:
            eid=e['id']
            if e['off_mode']=='fixed' or any(roster[d.isoformat()][eid]=='WO' for d in week): continue
            available=[d for d in week if roster[d.isoformat()][eid]=='W']
            if len(week)<7:
                available=[d for d in available if d.weekday()==e['preferred_off']]
            if not available: continue
            scores=[]
            for d in available:
                s=roster[d.isoformat()]
                before=day_match(state,d,s)
                alt=dict(s); alt[eid]='WO'
                after=day_match(state,d,alt)
                loss=len(before[4])-len(after[4])
                scores.append((loss,d.weekday()!=e['preferred_off'],d))
            chosen=min(scores)[2]; roster[chosen.isoformat()][eid]='WO'
    return roster


def validate(state, month, roster):
    days=month_dates(month); emp={e['id']:e for e in state['employees']}; rules={r['id']:r for r in state['rules']}
    brands={b['id']:b['name'] for b in state['brands']}; processes={p['id']:p['name'] for p in state['processes']}
    coverage=[]; issues=[]; actual={}; total=filled=0
    for d in days:
        ds=d.isoformat(); s={eid:roster.get(ds,{}).get(eid,hard_status(state,e,d) or 'W') for eid,e in emp.items()}
        for eid,e in emp.items():
            h=hard_status(state,e,d)
            if h and s[eid]!=h:
                issues.append({'severity':'mandatory','type':'Availability rule','date':ds,'employee':eid,'message':f"{e['name']} is marked {s[eid]} but must be {h}."})
                s[eid]=h
        actual[ds]=s
        demand,staffed,assigned,candidates,occupied=day_match(state,d,s)
        for rid,n in demand.items():
            r=rules[rid]; staff=sorted(staffed.get(rid,[])); total+=n; filled+=len(staff)
            label=f"{brands[r['brand']]} / {processes[r['process']]} / {r['block']}"
            reasons=[]; backups=[]
            if len(staff)<n:
                for eid in sorted(assigned[rid]):
                    if eid not in emp: continue
                    if s[eid]!='W': reason=s[eid]
                    elif r['block'] not in emp[eid]['blocks']: reason='incompatible block'
                    elif (eid,r['block']) in occupied: reason='already allocated in this block'
                    else: reason='not allocated'
                    if eid not in staff: reasons.append(f"{emp[eid]['name']}: {reason}")
                # Candidate has prior assignment to same process, available block and no current allocation.
                qualified={a['employee'] for a in state['assignments'] if not a.get('date') and a['rule'] in rules and rules[a['rule']]['process']==r['process']}
                for eid in sorted(qualified-assigned[rid]):
                    if eid in emp and s[eid]=='W' and r['block'] in emp[eid]['blocks'] and (eid,r['block']) not in occupied:
                        backups.append({'id':eid,'name':emp[eid]['name']})
                issues.append({'severity':'mandatory','type':'Coverage gap','date':ds,'rule':rid,'message':f'{label}: {len(staff)}/{n} staffed. '+('; '.join(reasons) or 'No eligible assigned employee.'),'backups':backups})
            coverage.append({'date':ds,'rule':rid,'required':n,'staff':staff,'status':'closed' if not n else 'covered' if len(staff)==n else 'gap'})
    for week in week_groups(days):
        if len(week)!=7: continue
        for eid,e in emp.items():
            offs=[d for d in week if actual[d.isoformat()][eid]=='WO']
            if not offs:
                issues.append({'severity':'mandatory','type':'Weekly off missing','date':week[0].isoformat(),'employee':eid,'message':f"{e['name']} has no weekly off in this full week."})
            elif e['off_mode']=='preferred' and not any(d.weekday()==e['preferred_off'] for d in offs):
                issues.append({'severity':'preference','type':'Off preference moved','date':offs[0].isoformat(),'employee':eid,'message':f"{e['name']} prefers {DAYS[e['preferred_off']]} but is off on {DAYS[offs[0].weekday()]} to protect coverage or availability."})
    return {'coverage':coverage,'issues':issues,'actual':actual,'required':total,'filled':filled,'mandatory':sum(x['severity']=='mandatory' for x in issues),'preferences':sum(x['severity']=='preference' for x in issues)}
