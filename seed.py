"""Fictional sample dataset: exactly 20/25 single-resource brands."""
from scheduler import DAYS


def seed():
    names=['Aarav Mehta','Diya Rao','Kabir Shah','Ananya Nair','Ishaan Patel','Meera Joshi','Rohan Das','Sana Khan','Vihaan Iyer','Tara Menon','Aditya Bose','Nisha Kulkarni','Arjun Singh','Riya Verma','Dev Malhotra','Kavya Sethi','Neel Kapoor','Maya Jain','Ayaan Roy','Ira Desai','Reyansh Bhat','Aditi Sen','Samir Gill','Pooja Sharma','Yash Shetty','Sara Ali','Om Prasad','Leena Pillai','Kunal Sinha','Avni Gupta','Dhruv Chawla','Zoya Fernandes']
    brands=['Thread & Tide','PurePetal','GlowNest','Urban Loom','NutriLeaf','Cozy Casa','Mint & Muse','Terra Trail','Bloom Theory','CloudStep','Brewberry','SkinAlchemy','Little Sprout','EverKind','Luna Living','FitForge','CraftCart','SunDew','EcoRoot','Velvet Lane','Nova Essentials','FreshOrbit','PeakWear','Aroma House','Daily Basket']
    s={'employees':[],'brands':[],'pods':[],'processes':[{'id':'CS','name':'Customer Support'},{'id':'ACC','name':'Abandoned Cart Conversions'},{'id':'NDR','name':'Non-Delivery Report'},{'id':'RET','name':'Retention'}],'rules':[],'assignments':[],'events':[],'holidays':{'2026-12-25':'Sample Christmas holiday','2027-01-01':'Sample New Year holiday'},'rosters':{},'published':[]}
    for i in range(4): s['pods'].append({'id':f'P{i+1}','name':['Atlas','Beacon','Cedar','Delta'][i],'lead':f'E{i*8+1:02}'})
    for i,name in enumerate(names): s['employees'].append({'id':f'E{i+1:02}','name':name,'pod':f'P{i//8+1}','blocks':['AM','PM'],'preferred_off':6 if i<20 else i%7,'off_mode':'preferred','holiday_off':i not in (0,20,21,22,29,30,31)})
    def add(b,process,block,policy,minimum,employees,overrides=None):
        rid=f'{b}-{process}-{block}';s['rules'].append({'id':rid,'brand':b,'process':process,'block':block,'policy':policy,'minimum':minimum,'overrides':overrides or {}})
        for eid in employees:s['assignments'].append({'employee':f'E{eid:02}','rule':rid,'date':''})
    for i,name in enumerate(brands):
        b=f'B{i+1:02}';s['brands'].append({'id':b,'name':name})
        if i<20:
            policy='365' if i in (0,7) else 'NO_HOLIDAYS' if i in (4,12) else 'NO_SUN_HOLIDAYS'
            add(b,'CS','AM',policy,1,[i+1]); add(b,['ACC','NDR','RET'][i%3],'PM','NO_SUN_HOLIDAYS',1,[i+1])
    add('B21','CS','AM','365',1,[21,22]);add('B21','NDR','PM','NO_HOLIDAYS',1,[23]);add('B21','ACC','PM','NO_SUN_HOLIDAYS',1,[21])
    add('B22','CS','AM','NO_HOLIDAYS',1,[24]);add('B22','RET','PM','NO_SUN_HOLIDAYS',1,[25])
    add('B23','CS','AM','NO_SUN_HOLIDAYS',1,[26,27]);add('B23','ACC','PM','NO_HOLIDAYS',1,[27]);add('B23','NDR','PM','NO_SUN_HOLIDAYS',1,[26])
    add('B24','CS','AM','NO_SUN_HOLIDAYS',1,[28,29,30],{'0':2,'4':2});add('B24','NDR','PM','NO_SUN_HOLIDAYS',1,[29]);add('B24','RET','PM','NO_HOLIDAYS',1,[30])
    add('B25','CS','AM','365',1,[31,32]);add('B25','ACC','PM','NO_SUN_HOLIDAYS',1,[31,32])
    # Cross-brand assignment only between already multi-resource brands (overlap represented).
    # E21 is already allocated to B21; B25 still has exactly three dedicated/eligible resources.
    s['assignments'].append({'employee':'E21','rule':'B25-CS-AM','date':''})
    s['events']=[{'employee':'E03','date':'2026-12-10','status':'L'},{'employee':'E25','date':'2026-12-16','status':'CO'},{'employee':'E29','date':'2026-12-21','status':'U'}]
    return s
