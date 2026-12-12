"""Reopen, validate and exercise the BR BAA R01 native model without writing it."""
import argparse
import hashlib
import itertools
import json
import math
from pathlib import Path
import xml.etree.ElementTree as ET
import zipfile

import FreeCAD as App


def digest(path):
    with path.open('rb') as file:
        return hashlib.file_digest(file,'sha256').hexdigest()


def shape_signature(shape):
    box = shape.optimalBoundingBox(False,False)
    return [len(shape.Solids),len(shape.Faces),shape.Volume,
            box.XMin,box.YMin,box.ZMin,box.XMax,box.YMax,box.ZMax]


def equal(a,b,tol=1.e-6):
    return len(a)==len(b) and all(math.isclose(x,y,rel_tol=0,abs_tol=tol) for x,y in zip(a,b))


def result(results,name,passed,details):
    status = passed if isinstance(passed,str) else 'PASS' if passed else 'FAIL'
    results.append({'name':name,'status':status,'details':details})


def parameter_cell(sheet,name):
    return sheet.getCellFromAlias(name)


def width(d,name):
    box = d.getObject(name).Shape.optimalBoundingBox(False,False)
    return box.XLength


def verify(master,manifest,report,regenerated=None):
    data=json.loads(manifest.read_text())
    prior=digest(master)
    d=App.openDocument(str(master))
    d.recompute()
    p=d.getObject('Parameters')
    tests=[]
    o_by_id={row['id']:row['object'] for row in data['components']}
    problems=[]
    model_sig={}
    for row in data['components']:
        o=d.getObject(row['object'])
        s=o.Shape
        if s.isNull() or len(s.Solids)!=1 or not s.isValid() or s.Volume<=0:
            problems.append({'object':o.Name,'state':list(o.State),'solids':0 if s.isNull() else len(s.Solids)})
        else:
            model_sig[row['id']]=shape_signature(s)
    result(tests,'Native source definitions',not problems,{'valid_single_solids':len(model_sig),'invalid':problems})
    proxies=[o.Name for o in d.Objects if o.TypeId.endswith('Python')]
    sketches=[o for o in d.Objects if o.TypeId=='Sketcher::SketchObject']
    invalid=[o.Name for o in d.Objects if any('Invalid' in s or 'Error' in s for s in o.State)]
    loose=[o.Name for o in sketches if not o.FullyConstrained]
    result(tests,'Self-contained feature history',not(proxies or invalid or loose),{'objects':len(d.Objects),'proxies':proxies,'invalid':invalid,'sketches':len(sketches),'unconstrained_sketches':loose})
    links={key:{(row['id'],row['index']):d.getObject(row['object']) for row in rows}
           for key,rows in data['arrangements'].items()}
    link_issues=[obj.Name for role,group in links.items() for (part,_),obj in group.items()
                 if obj.LinkedObject.Name!=o_by_id[part] or obj.Shape.isNull()]
    result(tests,'Native links share component definitions',not link_issues,{'arrangement_links':{key:len(group) for key,group in links.items()},'issues':link_issues})

    assembled=links['assembled']
    headstock_A=assembled['headstock_a',1].Shape.optimalBoundingBox(False,False)
    headstock_B=assembled['headstock_b',1].Shape.optimalBoundingBox(False,False)
    ba=assembled['buffer_aleft',1].Shape.optimalBoundingBox(False,False)
    bb=assembled['buffer_bleft',1].Shape.optimalBoundingBox(False,False)
    butt=assembled['fbt6_bolster',1].Shape.optimalBoundingBox(False,False)
    tip=assembled['fbt6_bolster',2].Shape.optimalBoundingBox(False,False)
    deck=assembled['deck_rib',23].Shape.optimalBoundingBox(False,False)
    wcA=assembled['fbt6_inner_dapol_wheelset',2].Shape.optimalBoundingBox(False,False)
    wcB=assembled['fbt6_outer_dapol_wheelset',2].Shape.optimalBoundingBox(False,False)
    br=assembled['buffer_bright',1].Shape.optimalBoundingBox(False,False)
    dims={
        'Headstocks outside to outside':(headstock_B.XMax-headstock_A.XMin,160),
        'Buffer face outside to outside':(bb.XMax-ba.XMin,13233/76.2),
        'Bogie pivot centres':(tip.Center.x-butt.Center.x,8000/76.2),
        'Wheelbase, model':(wcB.Center.x-wcA.Center.x,26.25),
        'Rail to deck crown, model':(deck.ZMax,17.8),
        'Buffer centres':(bb.Center.y-br.Center.y,1727/76.2),
        'Buffer centre above rail':(bb.Center.z,1054/76.2),
        'Buffer head diameter':(bb.ZLength,6.0),
    }
    for key,(actual,expected) in dims.items():
        result(tests,key,abs(actual-expected)<2e-5,{'actual_mm':actual,'expected_mm':expected})

    baseline={key:shape_signature(d.getObject(o_by_id[key]).Shape) for key in model_sig}
    scenarios=[('FrameLength','161 mm','solebar_left',1,1.0),('MeshSideGap','0.20 mm','etched_deck_mesh',22,-.10)]
    for alias,value,slug,index,delta in scenarios:
        cell=parameter_cell(p,alias)
        original=p.getContents(cell)
        source=d.getObject(o_by_id[slug])
        objects=[source,assembled[slug,index],links['exploded'][slug,index]]
        before=[width(d,o.Name) for o in objects]
        p.set(cell,value);d.recompute()
        after=[width(d,o.Name) for o in objects]
        p.set(cell,original);d.recompute()
        restored=[width(d,o.Name) for o in objects]
        expected=[x+delta for x in before]
        result(tests,f'{alias}: edit, linked response and restore',equal(after,expected,1e-5) and equal(before,restored,1e-5),
               {'object_order':[o.Name for o in objects],'before_mm':before,'after_mm':after,'expected_mm':expected,'restored_mm':restored})
    changed=[key for key,base in baseline.items() if not equal(base,shape_signature(d.getObject(o_by_id[key]).Shape))]
    result(tests,'Baseline signatures restored',not changed,{'checked_definitions':len(baseline),'changed':changed})

    # Threads deliberately engage the pilot at nominal dimensions. This is an
    # interface envelope, with stock tapped clearance left to the fit coupon.
    intentional=[('ladder_core',f'pivot_screw_{side}') for side in ('a','b')]
    by_key=[(key,o.Shape,o.Shape.BoundBox) for key,o in assembled.items()]
    faults=[]
    thread_overlaps=[]
    broad_count=0
    for ((name1,index1),s1,bb1),((name2,index2),s2,bb2) in itertools.combinations(by_key,2):
        if not bb1.intersect(bb2):
            continue
        broad_count+=1
        v=s1.common(s2).Volume
        if v>1.e-6:
            row={'components':[f'{name1}:{index1}',f'{name2}:{index2}'],'volume_mm3':v}
            target = thread_overlaps if (name1,name2) in intentional or (name2,name1) in intentional else faults
            target.append(row)
    result(tests,'Static assembled part interference',not faults,{
        'pairs_screened':math.comb(len(by_key),2),'exact_booleans':broad_count,'unintended':faults,'intentional_pilot_thread_overlap':thread_overlaps})
    loads=links.get('loads',{})
    load_faults=[]
    for (key,obj),((part,index),shape,bounds) in itertools.product(loads.items(),by_key):
        if not obj.Shape.BoundBox.intersect(bounds):
            continue
        v=obj.Shape.common(shape).Volume
        if v>1.e-6:
            load_faults.append({'load':key,'part':[part,index],'volume_mm3':v})
    result(tests,'Optional removable loads clear assembled model',len(loads)==3 and not load_faults,
           {'load_instances':len(loads),'unintended':load_faults})
    App.closeDocument(d.Name)
    result(tests,'Saved native master reopened without modification',digest(master)==prior,{'sha256':prior,'runtime':App.Version()})

    with zipfile.ZipFile(master) as z:
        display={}
        if 'GuiDocument.xml' in z.namelist():
            root=ET.fromstring(z.read('GuiDocument.xml'))
            wanted=set(o_by_id.values())
            for node in root.findall('.//ViewProvider'):
                if node.get('name') in wanted:
                    data={q.get('name'):float(q[0].get('value')) for q in node.findall('./Properties/Property')
                          if q.get('name') in ('Deviation','AngularDeflection') and len(q)}
                    display[node.get('name')]=data
        passed=len(display)==len(o_by_id) and all(equal([v.get('Deviation',0),v.get('AngularDeflection',0)],[.01,5.0]) for v in display.values())
    result(tests,'Saved native display tessellation',passed,{'providers':len(display),'requested_percent':.01,'angular_degrees':5.0})

    if regenerated:
        other=App.openDocument(str(regenerated));other.recompute()
        diff=[slug for slug,signature in baseline.items()
              if other.getObject(o_by_id[slug]) is None or not equal(signature,shape_signature(other.getObject(o_by_id[slug]).Shape))]
        result(tests,'Independent regeneration',not diff,{'matched':len(baseline)-len(diff),'different':diff,'independent_sha256':digest(regenerated)})
        App.closeDocument(other.Name)
    else:
        result(tests,'Independent regeneration','NOT RUN',{'reason':'No second generated master provided to this invocation'})
    result(tests,'Physical print, assembly and running','NOT RUN',{'reason':'No physical wagon or printed coupons exercised'})
    report.write_text(json.dumps({'master_sha256':prior,'status':'FAIL' if any(row['status']=='FAIL' for row in tests) else 'PASS','tests':tests},indent=2)+'\n')
    print('Native verification',[(row['name'],row['status']) for row in tests],flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    root=Path(__file__).resolve().parents[1]
    parser.add_argument('--master',type=Path,default=root/'native'/'BR_BAA_R01.FCStd')
    parser.add_argument('--manifest',type=Path,default=root/'records'/'native_manifest.json')
    parser.add_argument('--report',type=Path,default=root/'records'/'native_verification.json')
    parser.add_argument('--regenerated',type=Path)
    opts=parser.parse_args()
    verify(opts.master,opts.manifest,opts.report,opts.regenerated)
