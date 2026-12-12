"""Generate the native, self-contained FreeCAD master and machine-readable inventory."""
import argparse
import csv
import json
from pathlib import Path

import FreeCAD as App
from native import Builder, hide, note, sheet
from baa_body import building_parameters, build_frame, build_ends, build_deck, build_equipment, build_coupons, build_load, record


BOGIE_PARAMETERS = [
    ('BogieWheelbase', 26.25, 'Provisional FBT6', 'Approximate 2 m axle spacing; BAA-specific works drawing pending'),
    ('WheelDia', 12.50, 'Bought hardware and WOSS', 'Dapol 4A-003-002 tread diameter'),
    ('AxleHeight', '=WheelDia/2', 'Derived', 'Tread tangent height above rail'),
    ('TrackGauge', 16.5, 'OO convention', 'Track gauge, informational for native geometry'),
    ('BackToBack', 14.4, 'Bought hardware', 'Dapol nominal back-to-back'),
    ('BearingY', 11.45, 'Engineering', 'Cup flange datum from bogie centreline'),
    ('SideframeWidth', 31.0, 'Engineering / photo inference', 'Outer sideframe datum width, excludes hub and handwheel'),
    ('BogieBrakeGap', 0.65, 'Engineering', 'Wheel outer face to stationary display disc'),
    ('BogiePivotZ', 13.90, 'Engineering', 'Fixed central body-support height relative to rail'),
    ('PivotPilotDia', 1.7, 'Engineering', 'Pilot for M2 body thread, size to actual fastener after coupon'),
]


def output_component(obj, material):
    names = ('wheelset','handbrake_cross_shaft','_cup','_screw')
    if any(name in obj.lower() for name in names):
        return {'wheelset':'wheel_steel','_cup':'brass','_screw':'bought','handbrake_cross_shaft':'wire'}[
            next(name for name in names if name in obj.lower())]
    if 'handwheel' in obj.lower():
        return 'handwheel'
    return {'FDM':'fdm_black','Resin':'dark_steel','Bought':'bought'}[material]


def build(root, include_bogie=True):
    d = App.newDocument('BR_BAA_R01')
    d.Label = 'BR BAA R01 · 900276 · Ashford BA002A'
    rows = building_parameters()+BOGIE_PARAMETERS
    p = sheet(d,'Parameters',rows,'01 Dimensions, fit and articulation')
    for index,(name,value,*_) in enumerate(rows,2):
        if isinstance(value,str) and value.startswith('='):
            p.setBackground(f'B{index}',(.82,.92,.99))
    meta = d.addObject('App::DocumentObjectGroup','ProjectRecord')
    meta.Label = '00 Wagon identity and editing notes'
    note(meta,'Identity','BAA-M 900276, BA002A. BR Ashford lot 3860, 1976. Loaded at Llanwern exchange sidings on 2 November 1988. Optional removable load matches the three principal visible silhouettes.')
    note(meta,'Evidence','The dark weathered finish, differing visible handwheels, load and markings follow the dated image within the recorded bounds. Inspect the historical and physical checks before committing finish or buying hardware.')
    note(meta,'Datums','X longitudinal, Y transverse, Z above rail top, dimensions in model mm. Origin at centre of wagon on rail top. +X is end B.')
    note(meta,'Editing','Values in the Parameters sheet and native feature controls drive the geometry. The script is for regeneration. Assembled and exploded appearances share native components.')
    construction = d.addObject('App::DocumentObjectGroup','Construction')
    construction.Label = '07 Native sketches and feature history'
    B = Builder(d,construction,p)
    parts = {}
    for section in (build_frame,build_ends,build_deck,build_equipment,build_coupons,build_load):
        print(section.__name__,flush=True)
        parts.update(section(B))
    bogie_names = set()
    if include_bogie:
        from baa_bogie import build_bogie, build_bogie_coupons, build_spoked_handwheel
        for name,(feature,material) in build_bogie_coupons(B).items():
            record(parts,name.lower(),feature,output_component(name,material),coupon=True)
        print('build_bogie',flush=True)
        for name,(feature,material) in build_bogie(B).items():
            slug = name.lower()
            bogie_names.add(slug)
            colour = output_component(name,material)
            prov = 'Reused unchanged bought part and nominal CAD envelope from BBA' if 'wheelset' in slug or 'mu23' in slug else 'New BAA component'
            if 'carrier' in slug or 'bolster' in slug or 'disc_and_caliper' in slug:
                prov = 'Modified BBA engineering interface, new native geometry'
            record(parts,slug,feature,colour,provenance=prov)
        slug = 'fbt6_l_three_spoke_handwheel'
        bogie_names.add(slug)
        record(parts,slug,build_spoked_handwheel(B,-1),'handwheel',provenance='New three-spoke handwheel visible at right of dated 900276 side photograph')
    groups = {}
    for key,title in [('definitions','02 Component definitions'),('assembled','03 Assembled wagon'),
                      ('exploded','04 Exploded wagon'),('bogie_exploded','05 Exploded FBT6 bogie B'),('coupons','06 Fit coupons'),('loads','08 Optional three-coil load')]:
        groups[key] = d.addObject('App::DocumentObjectGroup',key.title().replace('_',''))
        groups[key].Label = title
    arrangements = {key:[] for key in ('assembled','exploded','bogie_exploded','coupons','loads')}
    manifest = []
    scale = 'Parameters.Explode/18 mm'

    def link_to(key,slug,obj,index,position,e=(0,0,0),rotation=0,yaw=None,bogie=False):
        link = d.addObject('App::Link',f'{key.title().replace("_","")}_{slug}_{index}')
        link.setLink(obj)
        link.LinkTransform = True
        link.LinkPlacement = App.Placement(App.Vector(),App.Rotation(App.Vector(0,0,1),rotation))
        label = slug.replace('_',' ').title()
        link.Label = f'{label} · {index}' if index > 1 else label
        note(link,'Presentation',key)
        groups[key].addObject(link)
        if yaw:
            prefix = 'BogieYaw' if bogie else 'CouplerYaw'
            angle = f'Parameters.{prefix}{yaw}'
            link.setExpression('LinkPlacement.Rotation.Angle',f'{rotation} deg+{angle}')
            if not bogie:
                sign = 1 if yaw == 'B' else -1
                px = f'{sign}*Parameters.CouplerPivot'
                position = (f'{px}*(1-cos({angle}))',f'-({px})*sin({angle})',0)
        for axis,pos,offset in zip('xyz',position,e):
            link.setExpression('LinkPlacement.Base.'+axis,'('+B.expr(pos)+f')+({offset} mm)*({scale})')
        hide(link)
        arrangements[key].append({'id':slug,'object':link.Name,'index':index,'end':yaw,'bogie':bogie})

    for slug,r in parts.items():
        obj,material = r['object'],r['material']
        obj.Label = slug.replace('_',' ').title()
        note(obj,'ComponentId',slug)
        note(obj,'Provenance',r['provenance'])
        note(obj,'PhysicalValidation','NOT RUN')
        groups['definitions'].addObject(obj)
        hide(obj)
        bought = material in ('wheel_steel','brass','bought','mesh','wire')
        export = not bought
        process = 'FDM' if material == 'fdm_black' else 'RESIN' if export else 'BOUGHT OR FABRICATED'
        if r['coupon']:
            link_to('coupons',slug,obj,1,(0,0,0),e=(len(arrangements['coupons'])*29,0,0))
            qty = 1
        elif material == 'steel_coil':
            for i,loc in enumerate(r['copies'],1):
                link_to('loads',slug,obj,i,loc)
            qty = len(r['copies'])
        elif slug in bogie_names:
            side = -1 if '_l_' in slug else 1 if '_r_' in slug else 0
            plane = (0,side*9,-4)
            if 'sideframe' in slug or 'handwheel' in slug:
                plane = (0,side*15,1)
            if 'wheelset' in slug:
                plane = (0,0,-7)
            if 'screw' in slug:
                plane = (0,side*10,-12)
            units = [(1,-1,'A'),(2,1,'B')]
            if slug == 'fbt6_l_three_spoke_handwheel':
                units = [(2,1,'B')]
            elif slug == 'fbt6_l_handwheel':
                units = [(1,-1,'A')]
            for i,sign,tag in units:
                x = f'{sign}*$BogieCentres/2'
                link_to('assembled',slug,obj,i,(x,0,0),rotation=180 if sign < 0 else 0,yaw=tag,bogie=True)
                link_to('exploded',slug,obj,i,(x,0,0),e=(sign*4,0,-20),rotation=180 if sign < 0 else 0,yaw=tag,bogie=True)
            if slug != 'fbt6_l_handwheel':
                link_to('bogie_exploded',slug,obj,1,(0,0,0),e=plane)
            qty = len(units)
        else:
            for i,loc in enumerate(r['copies'],1):
                link_to('assembled',slug,obj,i,loc,yaw=r.get('yaw'))
                link_to('exploded',slug,obj,i,loc,e=r['explode'])
            qty = len(r['copies'])
        manifest.append({'id':slug,'object':obj.Name,'material':material,'export':export,
                         'process':process,'quantity':qty,'label':obj.Label,'coupon':r['coupon'],
                         'provenance':r['provenance'],
                         **({'print_rotations':[[1,0,0,90 if '_l_' in slug else -90]]}
                            if 'bearing_carrier' in slug else {})})
    arrangements['loaded'] = arrangements['assembled'] + arrangements['loads']
    print('Recompute',flush=True)
    d.recompute()
    for name,group in groups.items():
        if name != 'assembled':
            hide(group)
    for a in arrangements['assembled']:
        d.getObject(a['object']).Visibility = True
    if App.GuiUp:
        colours = {'red_end':(.27,.13,.12),'frame_black':(.12,.13,.14),'fdm_black':(.15,.16,.16),
                   'deck_steel':(.24,.24,.22),'mesh':(.24,.23,.19),'dark_steel':(.16,.16,.16),
                   'wheel_steel':(.48,.51,.52),'buffer_steel':(.22,.22,.23),'brass':(.58,.44,.25),
                   'bought':(.35,.35,.34),'handwheel':(.70,.67,.57),'wire':(.31,.24,.15),
                   'rubber':(.1,.1,.1),'etch_detail':(.21,.20,.19),'steel_coil':(.18,.24,.31)}
        for row in manifest:
            view=d.getObject(row['object']).ViewObject
            view.ShapeColor = colours[row['material']]
            view.Deviation = .01
            view.AngularDeflection = 5.
        from FreeCADGui import activeDocument
        view = activeDocument().activeView()
        if view is not None:
            view.viewAxonometric()
            view.fitAll()
    print('Save',flush=True)
    d.recompute()
    d.saveAs(str(root/'native'/'BR_BAA_R01.FCStd'))
    (root/'records'/'native_manifest.json').write_text(json.dumps({'components':manifest,'arrangements':arrangements},indent=2)+'\n')
    with (root/'records'/'dimensions_parameters.csv').open('w',newline='') as f:
        csvfile=csv.writer(f)
        csvfile.writerow(['alias','baseline_input','evidence','scope','evaluated_value'])
        csvfile.writerows([list(row)+[str(getattr(p,row[0]))] for row in rows])
    print(f'Saved {len(d.Objects)} native objects / {len(manifest)} component definitions',flush=True)
    return d


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=Path(__file__).resolve().parents[1])
    parser.add_argument('--body-only',action='store_true',help='Development diagnostic only')
    parser.add_argument('--gui',action='store_true',help='Also save native viewport colours and tessellation')
    args=parser.parse_args()
    if args.gui and not App.GuiUp:
        import FreeCADGui
        FreeCADGui.showMainWindow()
    for subdir in ('native','records'):
        (args.output/subdir).mkdir(parents=True,exist_ok=True)
    build(args.output,not args.body_only)
