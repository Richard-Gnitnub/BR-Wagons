#!/usr/bin/env python3
"""Reproduce BR BBA R01 with stock FreeCAD1.0; no custom saved Python proxies.

Usage: /usr/bin/python3 source/build_bba.py --output /path/to/BR_BBA_R01
Add your FreeCAD library directory to PYTHONPATH if not installed system-wide.
"""
import argparse,csv,json,os,sys,time
from pathlib import Path
try:import FreeCAD as App
except ImportError:
    sys.path.insert(0,'/usr/lib/freecad/lib')
    import FreeCAD as App
from native import Builder,sheet,note,hide
import bba_parameters,bba_frame,bba_ends,bba_deck,bba_equipment,fbt6a,bogie_coupons

def normalise(s):
    s=s.upper()
    if s.startswith('FDM') or s.startswith('BAMBU'):return 'FDM'
    if s.startswith('WIRE'):return 'WIRE'
    if s.startswith('BOUGHT'):return 'BOUGHT'
    if 'RESIN' in s or s.startswith('FORM'):return 'RESIN'
    return s

def build(output):
    root=Path(output).resolve();(root/'records').mkdir(parents=True,exist_ok=True);(root/'artwork').mkdir(parents=True,exist_ok=True)
    d=App.newDocument('BR_BBA_R01');d.Label='BR BBA R01 — detailed engineering candidate'
    rows=bba_parameters.parameter_rows()+bba_deck.parameter_rows()+fbt6a.parameter_rows()+bogie_coupons.parameter_rows()
    p=sheet(d,'Parameters',rows,'Driving dimensions — mm unless shown')
    # Separate actual direct controls, formulae and informational values in the
    # saved native spreadsheet itself, as well as in the dependency inventory.
    informational={'Scale','FasciaMountZ','SideBearerOffset','SideBearerRockGap','StanchionHeight','StanchionWire'}
    for row_index,(key,value,evidence,meaning) in enumerate(rows,2):
        if key in informational:p.setBackground('B'+str(row_index),(0.86,0.88,0.90))
        elif isinstance(value,str) and value.startswith('='):p.setBackground('B'+str(row_index),(0.82,0.91,0.97))
    note(p,'ValueColourKey','Yellow: direct inputs. Blue: formulae, including derived controls and reporting values. Grey: informational/unused fields. records/parameter_usage.csv identifies actual native dependencies.')
    meta=d.addObject('App::DocumentObjectGroup','ProjectRecord');meta.Label='00 Project identity and evidence gates'
    note(meta,'ModelIdentity','BBA 910570 working candidate; 9 September 1980 Ebbw Junction photograph. The 1987–89 condition is unverified. BB001B geometry; BB001F code chronology remains unresolved.')
    note(meta,'Status','Detailed native engineering candidate. Historical completion gate for one documented 1987–89 wagon: FAIL. Requested-period individual-condition audit: NOT RUN. Physical manufacture, fits and running: NOT RUN.')
    note(meta,'Datums','X longitudinal, positive endB; Y transverse; Z above rail plane. Body centre atX0/Y0; bogie pivot sources atX0. Units mm; OO1:76.2.')
    note(meta,'ReferenceStandard','BR_3D_Modelling_Standard_R01 and companion guide; Fine-Detail Railway Models profile.')
    note(meta,'NativeEditing','Edit yellow direct-input cells in Parameters and use ordinary FreeCAD recompute. Blue cells contain formulae; grey cells are informational. Consult the dependency inventory. Source scripts are for regeneration only; no custom Python proxy or mesh-derived source geometry is required.')
    construction=d.addObject('App::DocumentObjectGroup','Construction');construction.Label='02 Native construction — sketches and operations'
    B=Builder(d,construction,p)
    parts=[];timings={}
    for name,fun in [('frame',bba_frame.build_frame),('deck',bba_deck.build_deck),('ends',bba_ends.build_ends),('equipment',bba_equipment.build_equipment),('couplings',bba_equipment.build_couplings),('fasteners',bba_equipment.build_fasteners),('body_coupons',bba_equipment.build_body_coupons),('bogies',fbt6a.build_bogie)]:
        t=time.time();print('Building '+name,flush=True);parts+=fun(B);d.recompute();timings[name]=round(time.time()-t,3);print('Completed '+name+' '+str(timings[name])+'s',flush=True)
    try:
        parts+=bogie_coupons.build_coupons(B)
        d.recompute()
    except ImportError:print('Bogie coupons module unavailable; record as NOT RUN',flush=True)
    # Semantic definition groups retain the complete native operation tree.
    defs=d.addObject('App::DocumentObjectGroup','SourceDefinitions');defs.Label='01 Component source definitions'
    cats={}
    for i,g in enumerate(['Structural underframe','Deck','End structures','Bogies','Brake systems','Buffers and couplings','Small fittings','Verification geometry']):
        grp=d.addObject('App::DocumentObjectGroup','Defs_'+str(i));grp.Label=g;defs.addObject(grp);cats[g]=grp
    assembled=d.addObject('App::DocumentObjectGroup','Assembled');assembled.Label='03 Assembled wagon — linked instances'
    exploded=d.addObject('App::DocumentObjectGroup','Exploded');exploded.Label='04 Exploded presentation — same definitions'
    bex=d.addObject('App::DocumentObjectGroup','BogieExploded');bex.Label='05 Exploded FBT6A — same definitions'
    coupons=d.addObject('App::DocumentObjectGroup','TestCoupons');coupons.Label='06 Fit and fine-section coupons — physical NOT RUN'
    manifest=[]
    def link_to(rec,group,suffix,role,end=None):
        obj=rec['object'];link=d.addObject('App::Link','Inst_'+suffix+'_'+rec['id']);link.setLink(obj);link.LinkTransform=True;group.addObject(link)
        note(link,'SourcePart',rec['id']);note(link,'PresentationRole',role)
        e=rec.get('explode',[0,0,0]);scale='Parameters.ExplodeDistance/18 mm'
        if end is not None:
            tag='A' if end<0 else 'B';angle=('180 deg+' if end<0 else '')+'Parameters.BogieYaw'+tag
            link.LinkPlacement=App.Placement(App.Vector(),App.Rotation(App.Vector(0,0,1),180 if end<0 else 0))
            link.setExpression('LinkPlacement.Rotation.Angle',angle)
            link.setExpression('LinkPlacement.Base.x',str(end)+'*Parameters.BogieCentres/2'+('+'+str(end*e[0])+' mm*('+scale+')' if role=='exploded' else ''))
            if role=='exploded':
                link.setExpression('LinkPlacement.Base.y',str(end*e[1])+' mm*('+scale+')')
                link.setExpression('LinkPlacement.Base.z',str(e[2]-18)+' mm*('+scale+')')
        elif role in ('exploded','bogie_exploded'):
            for ax,value in zip('xyz',e):link.setExpression('LinkPlacement.Base.'+ax,str(value)+' mm*('+scale+')')
            if rec['group']=='Deck':link.setExpression('LinkPlacement.Base.z','Parameters.DeckExplode')
        elif rec.get('yaw_tag'):
            ang='Parameters.CouplingYaw'+rec['yaw_tag'];pivot=rec['pivot_expr'].replace('$','Parameters.')
            link.LinkPlacement=App.Placement(App.Vector(),App.Rotation(App.Vector(0,0,1),0))
            link.setExpression('LinkPlacement.Rotation.Angle',ang)
            link.setExpression('LinkPlacement.Base.x','('+pivot+')*(1-cos('+ang+'))')
            link.setExpression('LinkPlacement.Base.y','-('+pivot+')*sin('+ang+')')
        hide(link)
        return {'name':link.Name,'role':role,'bogie_end':('A' if end<0 else 'B') if end is not None else None}
    for rec in parts:
        rec['process']=normalise(rec['process']);obj=rec['object']
        rec.setdefault('coupon',False);rec.setdefault('reference',False)
        obj.Label=rec['id'].replace('_',' ')+' — '+rec['description'][:75]
        note(obj,'PartIdentifier',rec['id']);note(obj,'ManufacturingProcess',rec['process']);note(obj,'PhysicalStatus','NOT RUN')
        cats.get(rec['group'],cats['Verification geometry']).addObject(obj);hide(obj)
        r={k:v for k,v in rec.items() if k!='object'};r['object_name']=obj.Name;r['instances']=[]
        if rec['coupon']:
            r['instances'].append(link_to(rec,coupons,'Coupon','coupon'))
        elif rec['group']=='Bogies':
            for end in [-1,1]:
                tag='A' if end<0 else 'B'
                r['instances'].append(link_to(rec,assembled,'Asm'+tag,'assembled',end))
                r['instances'].append(link_to(rec,exploded,'Exp'+tag,'exploded',end))
            r['instances'].append(link_to(rec,bex,'BogieExp','bogie_exploded'))
        else:
            r['instances'].append(link_to(rec,assembled,'Asm','assembled'))
            r['instances'].append(link_to(rec,exploded,'Exp','exploded'))
        r['quantity']=sum(i['role']=='assembled' for i in r['instances']) if not rec['coupon'] else 1
        manifest.append(r)
    print('Final recompute',flush=True);d.recompute()
    # Store default visibility as standard App properties where supported; the
    # optional GUI configuration pass writes ordinary GuiDocument view data.
    for group in [defs,construction,exploded,bex,coupons]:hide(group)
    for row in manifest:
        for inst in row['instances']:
            o=d.getObject(inst['name'])
            if hasattr(o,'Visibility'):o.Visibility=inst['role']=='assembled'
    filepath=root/'BR_BBA_R01.FCStd';d.saveAs(str(filepath));print('Saved '+str(filepath),flush=True)
    (root/'records'/'component_manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    with open(root/'records'/'parameter_inventory.csv','w',newline='',encoding='utf-8') as f:
        w=csv.writer(f);w.writerow(['parameter','baseline_input','evidence_category','meaning_and_scope','evaluated_value'])
        for key,value,evidence,meaning in rows:w.writerow([key,value,evidence,meaning,str(getattr(p,key))])
    with open(root/'records'/'component_inventory.csv','w',newline='',encoding='utf-8') as f:
        w=csv.writer(f);w.writerow(['part_id','native_object','quantity','process','reference_only','coupon','group','description'])
        for r in manifest:w.writerow([r['id'],r['object_name'],r['quantity'],r['process'],r['reference'],r['coupon'],r['group'],r['description']])
    (root/'records'/'build_record.json').write_text(json.dumps({'FreeCAD_version':App.Version(),'timings_seconds':timings,'objects':len(d.Objects),'definitions':len(manifest),'assembled_instances':len(assembled.Group),'proxies':[o.Name for o in d.Objects if o.TypeId.endswith('Python')]},indent=2))
    bba_deck.write_mesh_templates(root/'artwork'/'Deck_Mesh_Cut_Templates.svg',B.val('$DeckMeshTileLength'),B.val('$DeckMeshTileWidth'))
    return filepath

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--output',default=str(Path(__file__).resolve().parents[1]));a=ap.parse_args();build(a.output)
