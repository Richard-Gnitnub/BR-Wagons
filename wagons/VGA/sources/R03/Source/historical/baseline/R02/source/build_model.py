#!/usr/bin/env python3
"""Build VGA R02. Routine editing of the saved FCStd does not use this script."""
from pathlib import Path
import sys,json,hashlib,time,shutil
from native import App, Part, V, Builder, parameters, note, valid
from body import build_body,printing
from underframe import build_underframe
ROOT=Path(__file__).resolve().parents[1]

def bbox(s):
    b=s.BoundBox;return [[b.XMin,b.YMin,b.ZMin],[b.XMax,b.YMax,b.ZMax]]
def visibility(o,v):
    try:o.Visibility=v
    except Exception:pass
    if getattr(o,'ViewObject',None):o.ViewObject.Visibility=v

def explosion(name):
    if name.startswith('Metal_'):return (24 if '_A_' in name else -24,0,0)
    if name.startswith('Panel_'):return (0,25 if 'Right' in name else -25,8)
    if name=='Fixed_Roof':return (0,0,35)
    if name.startswith('End_'):return (24 if name.endswith('A') else -24,0,0)
    if name.startswith('Buffer_'):return (30 if '_A_' in name else -30,0,-1)
    if name=='chassis':return (0,0,-12)
    if name.startswith('suspension_'):return (0,13 if name.endswith('R') else -13,-23)
    if name.startswith('coupling_'):return (7 if name.endswith('A') else -7,0,-33 if 'retainer' in name else -26)
    if name=='ballast_cover':return (0,0,21)
    if name=='ballast_well':return (0,0,10)
    return (0,0,0)

def make_coupons(doc,construction,parts,body,under):
    b=Builder(doc,construction);coupons={}
    # Three bore choices use the actual receiving diameter/depth controls.
    base=b.box('BoreCouponBase',24,8,5,-12,-4,0);holes=[]
    for i,delta in enumerate([-.10,0,.10]):
        holes.append(b.cyl('BoreCoupon_'+str(i),'(Fit.BearingSeatDiameter + '+str(delta)+' mm)/2',
                           'Fit.BearingSeatDepth+.1 mm',-7+7*i,0,'5 mm-Fit.BearingSeatDepth'))
        # One, two or three shallow notches identify the bore without printed text.
        for j in range(i+1):holes.append(b.box(f'BoreMark_{i}_{j}',.45,1.0,.3,-8+7*i+j*.9,-3.6,4.8))
    c=b.cut('Fit_Bearing_Buffer_Bores',base,b.fuse('BoreCouponCutters',holes));coupons[c.Name]=c
    note(c,'Use','Left to right: bearing-seat nominal-0.10, nominal, nominal+0.10mm;1,2,3 notches. Shared nominal also matches buffer mounting bore. Do not scale wheels to fit a bearing.')
    printing(c,[0,0,0],'Flat base down. Use the actual material/profile; ream and test purchased bearings and buffer shanks.')
    # Actual native coupling definition, cropped to retain only its socket.
    cd=under['references']['coupling_drawbar_definition']
    clip=b.box('SocketCouponCrop','Fit.CouplingLength+UFrame.CouplingWall+.1 mm',12,12,
                'UFrame.DrawbarLength-Fit.CouplingLength-UFrame.CouplingWall-.05 mm',-6,0)
    c=b.common('Fit_NEM_Socket',cd,clip);coupons[c.Name]=c
    printing(c,[180,0,0],'Socket ceiling down; supports may be needed. Test actual clip retention and release before printing both drawbars.')
    # Native mating roof/end-header crops; no duplicate hand-built interface.
    x='D.HeadstockLength/2-4.6 mm'
    roofcut=b.box('RoofCouponCrop',6,6,7,'('+x+')-3 mm',5,'Fit.RoofEdgeZ-3 mm')
    c=b.common('Fit_Roof_Key',parts['Fixed_Roof'],roofcut);coupons[c.Name]=c
    printing(c,[0,-90,0],'End down; same key and camber as final roof.')
    endcut=b.box('HeaderCouponCrop',7,6,4,'D.HeadstockLength/2-7 mm',5,'Fit.RoofEdgeZ-3 mm')
    c=b.common('Fit_Roof_Socket',parts['End_A'],endcut);coupons[c.Name]=c
    printing(c,[0,0,0],'Bottom header face down; test the unglued roof key with0.2mm clearance per face.')
    # Real panel foot/chassis edge sample, separately printable mating halves.
    centre='(-D.HeadstockLength/2+Fit.FitGap+Fit.PanelSplit-Fit.JointGap/2)/2'
    panelcut=b.box('PanelFootCouponCrop',9,7,7,'('+centre+')-4.5 mm','Fit.SideSkinHalf-5 mm','D.FloorZ-1 mm')
    c=b.common('Fit_Panel_Foot',parts['Panel_Right_B'],panelcut);coupons[c.Name]=c
    printing(c,[0,-90,0],'End down; check foot contact and panel-to-deck edge clearance.')
    deckcut=b.box('DeckEdgeCouponCrop',9,7,4,'('+centre+')-4.5 mm','Fit.SideSkinHalf-5 mm','D.FloorZ-3 mm')
    c=b.common('Fit_Deck_Edge',parts['chassis'],deckcut);coupons[c.Name]=c
    printing(c,[180,0,0],'Deck top down. Mating coupon represents a fixed glued joint.')
    # R02 detail-resolution coupon cropped directly from the real panel.
    rib_x='(-D.HeadstockLength/2+Fit.FitGap)+((Fit.PanelSplit-Fit.JointGap/2)-(-D.HeadstockLength/2+Fit.FitGap))/6'
    detailcrop=b.box('R02_RibRunnerCouponCrop',6,6,6,f'({rib_x})-3 mm',
                     'Fit.SideSkinHalf-5 mm','Fit.PanelBottomZ')
    c=b.common('Fit_Rib_Runner_Detail',parts['Panel_Right_B'],detailcrop);coupons[c.Name]=c
    note(c,'Use','Actual R02 rib, paired enlarged fasteners, lower runner edges and internal foot. Print in the same longitudinal-end-down orientation before committing to the full panels. Fine relief may change with flow, material and paint.')
    printing(c,[0,-90,0],'Longitudinal end down, same as the panels. Inspect paired0.30 mm heads,0.12 mm relief and the lower runner gap after painting.')
    doc.recompute();return coupons

def build():
    t=time.monotonic();doc=App.newDocument('VGA_Native_R02')
    doc.Label='BR VGA VG001C | OO native R02'
    info=doc.addObject('App::DocumentObjectGroup','ReadFirst');info.Label='00 READ FIRST - identity, datums and limits'
    for k,v in {
      'Revision':'R02 fine-detail development of accepted R01, using the original mesh, calibrated broadside photographs and BR end-elevation tracing. Original and R01 preserved. Unnumbered production VG001C VGA.',
      'Datums':'OO1:76.2; millimetres. X wagon longitudinal centre, Y track centre, Z railhead. Positive X=endA. All principal dimensions independently sourced from BR VG001C Issue2.',
      'Editing':'Edit D, Fit, BodyDetails, UFrame or AssemblyControls in the Property editor and pressF5. Standard FreeCAD features/expressions regenerate every printable part without project scripts.',
      'Views':'PrintedComponents, BoughtInReferences and MetalDetails make the assembled view. ExplodedParts links to the same definitions. Hide those three groups when showing ExplodedParts. AssemblyControls.Explode=0 reunites linked instances. Print exports use printable definitions only.',
      'Limits':'No specific number or livery recovered. R02 keeps accepted principal geometry, with documented drawing/photo detail estimates and FDM-enlarged fasteners. Closed panels are fixed; suspension is cosmetic/rigid. MetalDetails contains separate wire representations, excluded from print exports.',
      'Interfaces':'Alan Gibson4009 OO nominal12mm plain discs,26mm axles; bearing4M63F outer dimensions and coupling clip need physical measurement. Source nominal2.2x2.6mm bores retained. Optional BP08 metal buffers require shank/projection checks.',
      'PhysicalTesting':'Digital CAD and diagnostic slicing only. Print, fit, load retention, rolling and coupling reliability require physical trials.',
    }.items():note(info,k,v,'Read before use')
    parameters(doc)
    construction=doc.addObject('App::DocumentObjectGroup','Construction');construction.Label='90 Native construction features - normally hidden'
    print('Building body',flush=True);body=build_body(doc,construction)
    print('Building underframe',flush=True);under=build_underframe(doc,construction)
    parts={**body['parts'],**under['parts']}
    # Explicit practical orientations for the underframe components.
    for n,o in under['parts'].items():
        if n=='chassis':printing(o,[180,0,0],'Flat deck top down, no integral ballast projection. Visible underframe equipment faces upwards; local supports where the slicer requests them.')
        elif n.startswith('suspension_'):
            printing(o,[-90 if n.endswith('R') else 90,0,0],'Outer axlebox face down; inboard bearing seats face upwards and bores are vertical. Use a5-mm brim; keep supports clear of the seats and drill mounting holes after printing.')
        elif 'drawbar' in n:printing(o,[180,0,0],'Socket ceiling down; inspect support inside socket and clean before clip fit trial.')
        elif n=='ballast_well':printing(o,[0,0,0],'Open well bottom on bed, matching flat deck contact plane; five-millimetre brim.')
        elif n=='ballast_cover':printing(o,[180,0,0],'Flat lid top down; locating rim upwards.')
        else:printing(o,[0,0,0],'Flat retainer face down; verify M2 clearance after printing.')
    print('Building fit coupons',flush=True);coupons=make_coupons(doc,construction,parts,body,under)
    assembled=doc.addObject('App::DocumentObjectGroup','PrintedComponents');assembled.Label='10 ASSEMBLED - printable component definitions'
    exploded=doc.addObject('App::DocumentObjectGroup','ExplodedParts');exploded.Label='20 EXPLODED - linked instances of the same components'
    bought=doc.addObject('App::DocumentObjectGroup','BoughtInReferences');bought.Label='30 BOUGHT WHEELSETS - clearance representations only'
    metals=doc.addObject('App::DocumentObjectGroup','MetalDetails');metals.Label='35 METAL DETAILS - wire references, not print parts'
    cgroup=doc.addObject('App::DocumentObjectGroup','FitCoupons');cgroup.Label='40 FIT COUPONS - print these first'
    refs=doc.addObject('App::DocumentObjectGroup','SourceReferences');refs.Label='95 ORIGINAL MESH - aligned, hidden, unchanged'
    for name,o in parts.items():
        for parent in list(o.InList):
            if parent.TypeId=='App::DocumentObjectGroup' and o in parent.Group:parent.removeObject(o)
        assembled.addObject(o);o.Label=name.replace('_',' ')
        note(o,'PrintPartID',name,'Printing')
        link=doc.addObject('App::Link','Exploded_'+name);link.setLink(o);link.LinkTransform=True
        link.LinkPlacement=App.Placement();exploded.addObject(link)
        dx,dy,dz=explosion(name)
        for axis,dist in zip('xyz',[dx,dy,dz]):link.setExpression('LinkPlacement.Base.'+axis,f'{dist} mm*AssemblyControls.Explode')
        note(link,'Definition','Same native object as '+o.Name+'; display arrangement only.')
    for name,o in coupons.items():
        for parent in list(o.InList):
            if parent.TypeId=='App::DocumentObjectGroup' and o in parent.Group:parent.removeObject(o)
        cgroup.addObject(o);note(o,'PrintPartID',name,'Printing')
    for name,o in under['references'].items():
        if name.startswith('wheelset_'):
            construction.removeObject(o);bought.addObject(o)
            e=doc.addObject('App::Link','Exploded_'+name);e.setLink(o);e.LinkTransform=True;exploded.addObject(e)
            e.setExpression('LinkPlacement.Base.z','-23 mm*AssemblyControls.Explode')
    for name,o in body['metal_references'].items():
        construction.removeObject(o);metals.addObject(o)
        e=doc.addObject('App::Link','Exploded_'+name);e.setLink(o);e.LinkTransform=True;exploded.addObject(e)
        dx,dy,dz=explosion(name)
        for axis,dist in zip('xyz',[dx,dy,dz]):e.setExpression('LinkPlacement.Base.'+axis,f'{dist} mm*AssemblyControls.Explode')
        note(e,'Definition','Same native wire reference as '+o.Name+'; non-printable metal detail.')
    source=ROOT/'originals/VGA_Wagon_v0_1.stl'
    if source.exists():
        import Mesh
        mesh=doc.addObject('Mesh::Feature','Original_VGA_v01');refs.addObject(mesh)
        mesh.Mesh=Mesh.Mesh(str(source));mesh.Placement.Base=V(-66.997,-70.3995,-20.2638)
        note(mesh,'Registration','Rigid translation only: X bearing midpoint66.997; Y70.3995; inferred source rail Z20.2638 with12mm wheels. Source shape not rescaled. Original STL bytes preserved.')
    doc.recompute()
    records=[]
    for n,o in {**parts,**coupons}.items():
        sh=Part.getShape(o,transform=True)
        records.append({'name':n,'object_name':o.Name,'valid':valid(o),'solids':len(sh.Solids),'volume_mm3':sh.Volume,'bounds_mm':bbox(sh)})
    errors=[{'name':o.Name,'state':list(o.State)} for o in doc.Objects if any(s in ['Invalid','Error'] for s in o.State)]
    for o in doc.Objects:visibility(o,False)
    for o in [info,doc.D,doc.Fit,doc.AssemblyControls,doc.BodyDetails,doc.UFrame,assembled,bought,metals]+list(parts.values()):visibility(o,True)
    for o in bought.Group:visibility(o,True)
    for o in metals.Group:visibility(o,True)
    out=ROOT/'CAD/VGA_Native_R02.FCStd';doc.recompute();doc.saveAs(str(out))
    mapping={'parts':{n:o.Name for n,o in parts.items()},'coupons':{n:o.Name for n,o in coupons.items()},
             'bought_references':{n:o.Name for n,o in under['references'].items() if n.startswith('wheelset_')},
             'metal_references':{n:o.Name for n,o in body['metal_references'].items()}}
    (ROOT/'source/component_map.json').write_text(json.dumps(mapping,indent=2))
    report={'freecad_version':App.Version(),'objects':len(doc.Objects),'expressions':sum(len(o.ExpressionEngine) for o in doc.Objects),
            'native_feature_python_count':sum('FeaturePython' in o.TypeId for o in doc.Objects),'profile_fully_constrained':body['profile'].FullyConstrained,
            'parts':records,'document_errors':errors,'elapsed_seconds':time.monotonic()-t,
            'all_solids_valid':all(r['valid'] for r in records)}
    (ROOT/'validation/build_report.json').write_text(json.dumps(report,indent=2))
    print(json.dumps({k:v for k,v in report.items() if k!='parts'},indent=2),flush=True)
    if errors or not report['all_solids_valid']:raise RuntimeError('Invalid native component; inspect build_report.json')
    return doc,parts,coupons

if __name__=='__main__':build()
