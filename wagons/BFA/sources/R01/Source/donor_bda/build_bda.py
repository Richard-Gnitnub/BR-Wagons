"""Build the self-contained BDA 950423 FreeCAD master and assembly manifest."""
import argparse
import csv
import json
from pathlib import Path
import re

import FreeCAD as App
from native import Builder, hide, note, sheet
from body import PALETTE, PARAMETER_ROWS, body_components, component, mirror

V = App.Vector
ROOT = Path(__file__).resolve().parents[1]


def make_group(doc, name, title):
    group = doc.addObject('App::DocumentObjectGroup',name)
    group.Label = title
    return group


def occurrence_positions(pattern):
    if pattern == 'end':
        return [(end, (0,0,0), angle, 'fixed') for end,angle in [('B',0),('A',180)]]
    if pattern == 'diagonal':
        return [(end, (0,0,0), angle, 'fixed') for end,angle in [('B',0),('A',180)]]
    if pattern == 'buffer':
        return [(end, (0,f'{side}*Parameters.BufferPitch/2',0), angle, 'fixed')
                for end,angle in [('B',0),('A',180)] for side in [-1,1]]
    centres=['-1.5*Parameters.BolsterCentreGap-Parameters.BolsterOuterGap',
             '-1.5*Parameters.BolsterCentreGap','-0.5*Parameters.BolsterCentreGap',
             '0.5*Parameters.BolsterCentreGap','1.5*Parameters.BolsterCentreGap',
             '1.5*Parameters.BolsterCentreGap+Parameters.BolsterOuterGap']
    if pattern == 'bolster':
        return [('',(x,0,'Parameters.DeckTop'),0,'fixed') for x in centres]
    if pattern == 'stake':
        return [('',(x,f'{side}*Parameters.StakePitch/2',
                      'Parameters.DeckTop+Parameters.BolsterRise+0.19 mm'),0,'fixed')
                for x in centres for side in (-1,1)]
    if pattern == 'winch':
        offsets=(3.1,4.1,-4.2,4.4,-4.1,-2.8)
        return [('',(f'{x}+({dx} mm)',f'{side}*Parameters.BodyWidth/2','Parameters.DeckTop-3.40 mm'),
                   0 if side==1 else 180,'fixed')
                for side in (-1,1) for x,dx in zip(centres,offsets)]
    if pattern == 'load':
        return [('',(0,0,'Parameters.DeckTop+Parameters.BolsterRise+0.01 mm'),0,'load')]
    if pattern == 'bogie':
        return [(end,(f'{sign}*Parameters.BogieCentres/2',0,0),angle,'bogie_'+end)
                for end,sign,angle in [('B',1,0),('A',-1,180)]]
    if pattern == 'coupler':
        rows=[]
        for end,sign,angle in [('B',1,0),('A',-1,180)]:
            pivot=f'{sign}*(Parameters.HeadstockLength/2+Parameters.CouplerPivotOffset)'
            yaw=f'Parameters.CouplerYaw{end}'
            rows.append((end,(f'({pivot})*(1-cos({yaw}))',f'-({pivot})*sin({yaw})',0),angle,'coupler_'+end))
        return rows
    return [('',(0,0,0),0,'fixed')]


def author_links(doc, B, parts, positioner=occurrence_positions):
    definitions=make_group(doc,'Definitions','02 Component definitions')
    groups={key:make_group(doc,key.capitalize(),label) for key,label in [
        ('assembled','03 Assembled empty wagon'),('loaded','04 Removable load'),
        ('exploded','05 Exploded wagon'),('bogie','06 Exploded Y25C bogie'),
        ('coupons','07 Fit coupons')
    ]}
    occurrences={key:[] for key in groups}

    def add(scene, name, row, index, end, xyz, angle, group, offset):
        obj=row['object']
        link=doc.addObject('App::Link',f'{scene.capitalize()}_{name}_{index}')
        link.setLink(obj)
        link.LinkTransform=True
        link.LinkPlacement=App.Placement(V(),App.Rotation(V(0,0,1),angle))
        suffix=f' · {end}' if end else ''
        link.Label=name.replace('_',' ').capitalize()+suffix
        angle_expression=f'{angle} deg'
        if scene != 'bogie' and group.startswith(('bogie_','coupler_')):
            prefix='BogieYaw' if group.startswith('bogie_') else 'CouplerYaw'
            angle_expression+=f'+Parameters.{prefix}{end}'
        coordinates=[]
        for position,delta in zip(xyz,offset):
            value=position if isinstance(position,str) else f'{position} mm'
            coordinates.append(f'({value})+({delta} mm)*(Parameters.Explode/1 mm)')
        translation='vector('+';'.join(coordinates)+')'
        link.setExpression('LinkPlacement',
                           f'placement({translation};rotation(vector(0;0;1);{angle_expression}))')
        if App.GuiUp:
            link.Visibility=scene=='assembled'
        groups[scene].addObject(link)
        occurrences[scene].append(dict(id=name,name=link.Name,group=group,end=end))

    records=[]
    for key,row in parts.items():
        obj=row['object']
        obj.Label=key.replace('_',' ').capitalize()
        note(obj,'ComponentID',key)
        note(obj,'PrintProcess',row['process'])
        note(obj,'Evidence',row.get('evidence','BDA 950423 evidence register and model allowances'))
        definitions.addObject(obj)
        hide(obj)
        if App.GuiUp:
            vo=obj.ViewObject
            vo.ShapeColor=PALETTE[row['colour']]
            vo.LineColor=(.12,.12,.12)
            vo.Deviation=.01
            vo.AngularDeflection=5.
        pattern=row.get('pattern','one')
        pos=positioner(pattern)
        if pattern=='coupon':
            add('coupons',key,row,1,'',(0,0,0),0,'coupon',(31*len(occurrences['coupons']),0,0))
        elif pattern=='load':
            add('loaded',key,row,1,*pos[0],(0,0,0))
        elif pattern!='print_only':
            for i,(end,xyz,angle,group) in enumerate(pos,1):
                add('assembled',key,row,i,end,xyz,angle,group,(0,0,0))
                x,y,z=row.get('explode',(0,0,0))
                if angle:
                    x,y=-x,-y
                if pattern=='buffer' and i%2:
                    y=-y
                if pattern=='bogie':
                    x += (3 if end=='B' else -3)
                    z -= 16
                add('exploded',key,row,i,end,xyz,angle,group,(x,y,z))
            if pattern=='bogie':
                add('bogie',key,row,1,'',(0,0,0),0,'detail',row.get('explode',(0,0,0)))
        records.append({k:v for k,v in row.items() if k!='object'} |
                       dict(id=key,name=obj.Name,quantity=len(pos),label=obj.Label))
    definitions.Visibility=False
    for key,group in groups.items():
        group.Visibility=key=='assembled'
    occurrences['loaded']=occurrences['assembled']+occurrences['loaded']
    occurrences['side']=occurrences['assembled']
    occurrences['underside']=occurrences['assembled']
    return records,occurrences


def build(root, body_only=False):
    if body_only:
        bogie_rows=[('BogieSupportHeight',12.25,'Engineering','Top of bogie bearing plane')]
    else:
        from bogie import PARAMETER_ROWS as bogie_rows, build_native, coupon_shapes
    rows=PARAMETER_ROWS+list(bogie_rows)
    d=App.newDocument('BR_BDA_R01')
    d.Label='BR BDA R01 · 950423 · Kensington Olympia · 2 May 1987'
    info=make_group(d,'ProjectRecord','00 Identity, datums and editing')
    note(info,'Prototype','950423, Shildon lot 3925, BD006C. Weathered maroon-brown lever-brake vehicle photographed by Tom Young on 2 May 1987.')
    note(info,'Datums','OO 1:76.2. Millimetres. X longitudinal. Y transverse. Z above rail top. X=0 at wagon midpoint. +X is End B with handbrake levers.')
    note(info,'Editing','Edit yellow spreadsheet values then recompute. Exploded views are placements of the same components. Hide Assembled before showing Exploded or Fit coupons.')
    note(info,'PhysicalTrials','NOT RUN. See verification and the engineering guide before committing running hardware.')
    p=sheet(d,'Parameters',rows,'01 Prototype dimensions and fit allowances')
    construction=make_group(d,'Construction','08 Native feature history')
    B=Builder(d,construction,p)
    print('Constructing body',flush=True)
    parts=body_components(B)
    if not body_only:
        print('Constructing Y25C bogies',flush=True)
        add_bogies(B,parts,build_native,coupon_shapes)
    print('Creating linked views',flush=True)
    records, scenes=author_links(d,B,parts)
    print('Recomputing',flush=True)
    d.recompute()
    for obj in construction.Group:
        hide(obj)
    for row in records:
        hide(d.getObject(row['name']))
    for scene in ('exploded','bogie','coupons'):
        for occurrence in scenes[scene]:
            hide(d.getObject(occurrence['name']))
    if App.GuiUp:
        import FreeCADGui as Gui
        view=Gui.activeDocument().activeView()
        if view is not None:
            view.viewAxonometric()
            view.fitAll()
    root.mkdir(parents=True,exist_ok=True)
    (root/'native').mkdir(exist_ok=True)
    (root/'records').mkdir(exist_ok=True)
    d.saveAs(str(root/'native'/'BR_BDA_R01.FCStd'))
    (root/'records'/'native-manifest.json').write_text(json.dumps(
        dict(components=records,arrangements=scenes),indent=2)+'\n')
    with (root/'records'/'dimensions-parameters.csv').open('w',newline='') as handle:
        writer=csv.writer(handle)
        writer.writerow(['parameter','nominal_setting','evidence','function','evaluated'])
        writer.writerows([*r,str(getattr(p,r[0]))] for r in rows)
    failures=[]
    for record in records:
        obj=d.getObject(record['name'])
        shape=obj.Shape
        status='empty' if shape.isNull() else f'{len(shape.Solids)} solids, {shape.Volume:.3f} mm³'
        print(record['id'], status, flush=True)
        if shape.isNull() or not shape.Solids or not shape.isValid():
            failures.append(record['id'])
    print(f'{len(d.Objects)} objects, {len(records)} definitions. Invalid: {failures}',flush=True)
    return not failures


def add_bogies(B, parts, build_native, coupon_shapes):
    from bogie import PARTS
    for raw, obj in build_native(B).items():
        key=re.sub(r'(?<=[a-z0-9])(?=[A-Z])','_',raw).lower()
        lower=key.lower()
        label,process,role,count=PARTS[raw]
        colour={'BOUGHT':'running','BRASS':'brass','FDM':'truss','RESIN':'cast'}[process]
        side=-1 if raw.endswith('R') else 1 if raw.endswith('L') else 0
        offset=(0,side*15, -9 if colour=='running' else -5 if side else -2)
        parts['y25_'+key]=component(obj,colour,process,pattern='bogie',explode=offset,evidence=label)
    for raw,shape in coupon_shapes().items():
        key=re.sub(r'(?<=[a-z0-9])(?=[A-Z])','_',raw).lower()
        obj=B.add('Part::Feature','Bogie'+raw)
        obj.Shape=shape
        parts['y25_'+key]=component(obj,'cast','FDM',pattern='coupon')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=ROOT/'release')
    parser.add_argument('--gui',action='store_true')
    parser.add_argument('--body-only',action='store_true')
    options=parser.parse_args()
    if options.gui and not App.GuiUp:
        import FreeCADGui
        FreeCADGui.showMainWindow()
    if not build(options.output.resolve(),options.body_only):
        raise SystemExit(1)
