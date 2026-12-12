"""Audit native geometric dependencies and distinguish information from controls."""
import sys,csv,json,re,hashlib
from pathlib import Path
sys.path.insert(0,'/usr/lib/freecad/lib');import FreeCAD as A
root=Path(__file__).resolve().parents[1];d=A.openDocument(str(root/'BR_BBA_R01.FCStd'))
rows=list(csv.DictReader(open(root/'records/parameter_inventory.csv')));names={r['parameter'] for r in rows};uses={n:[] for n in names}
for o in d.Objects:
 for prop,expr in getattr(o,'ExpressionEngine',[]):
  for n in set(re.findall(r'Parameters\.([A-Za-z0-9_]+)',expr))&names:uses[n].append(o.Name+'.'+prop)
# Spreadsheet derived expressions propagate dependencies; retain direct count.
deps={r['parameter']:set(re.findall(r'[A-Za-z_][A-Za-z0-9_]*',r['baseline_input']))&names for r in rows if r['baseline_input'].startswith('=')}
used={n for n,v in uses.items() if v}
for _ in range(len(rows)):
 new=used|set().union(*(deps.get(n,set()) for n in used))
 if new==used:break
 used=new
out=[]
for r in rows:
 n=r['parameter'];state=('DERIVED DRIVING' if r['baseline_input'].startswith('=') else 'DRIVING') if n in used else ('DERIVED REPORTING' if r['baseline_input'].startswith('=') else 'INFORMATIONAL / UNUSED BY CURRENT GEOMETRY')
 out.append({'parameter':n,'native_usage':state,'direct_expression_count':len(uses[n]),'examples':'; '.join(uses[n][:8]),'baseline_input':r['baseline_input']})
with open(root/'records/parameter_usage.csv','w',newline='') as f:w=csv.DictWriter(f,fieldnames=list(out[0]));w.writeheader();w.writerows(out)
unused=[r['parameter'] for r in out if r['native_usage'].startswith('INFORMATIONAL')]
reporting=[r['parameter'] for r in out if r['native_usage']=='DERIVED REPORTING']
(root/'records/parameter_usage_audit.json').write_text(json.dumps({'status':'PASS','source_sha256':hashlib.sha256((root/'BR_BBA_R01.FCStd').read_bytes()).hexdigest(),'method':'Native ExpressionEngine references plus recursive spreadsheet formula dependencies','parameters':len(rows),'derived_reporting_aliases':reporting,'informational_or_unused_aliases':unused,'non_driving_aliases':reporting+unused,'note':'Derived reporting values describe geometry driven elsewhere. Informational aliases are metadata/future candidates. Neither group is an independent geometry control. Use parameter_usage.csv when choosing edit controls.'},indent=2)+'\n')
print({'reporting':reporting,'informational':unused})
