"""Stock App::Link presentation configurations, without custom proxies.

Raised inner posts and a static loading pose are alternatives to the normal
assembly. The loading door is a native cut of the normal definition with its
concealed locating tongues removed. Neither arrangement is a working mechanism.
"""
import FreeCAD as App
from native import note


def parameter_rows():
    return [
        ('RaisedPostExtension',4.0,'CONFIGURATION','Additional vertical extension in RaisedStanchions only; static pose, physical locking NOT RUN.'),
        ('LoadingDoorAngle','95 deg','CONFIGURATION','StaticLoading door L2 outward rotation about its hinge line. Display study; support jig and physical attachment NOT RUN.'),
    ]


def build_options(B,parts):
    source=next(r['object'] for r in parts if r['id']=='Door_L2')
    tools=[]
    for sign in (-1,1):
        x='-.5*$DoorPitch+('+str(sign)+')*$DoorPanelWidth*.22'
        # The normal locating tongues lie inboard of the timber back. These
        # cuts retain the two external hinge barrels and all visible fittings.
        tools.append(B.box('LoadingDoorTongueRemoval'+str(sign),1.20,.72,2.21,
            '('+x+')-.60 mm','-$BodyWidth/2+$DoorThickness-.06 mm','$DeckHeight+$JointClearance-2.11 mm'))
    o=B.cut('StaticLoadingDoorL2',source,B.fuse('LoadingDoorTongueRemovalTools',tools))
    note(o,'Variant','Alternative to Door_L2 only; do not fit both. Omit concealed locating tongues for a supported static loading scene. Hinges are non-functional.')
    return [dict(id='Optional_Door_L2_Loading',object=o,process='resin',
        description='Alternative L2 door without concealed closed-door tongues; supported static loading display only',
        explode=[0,-35,10],color=[.49,.51,.50],optional=True,master=source.Name,paint='top_two_planks_red')]


def make_presentations(doc,parts):
    p=doc.getObject('Parameters')
    normal=[r for r in parts if not r.get('coupon') and not r.get('optional') and not r.get('option')]
    alternate=next((r for r in parts if r['id']=='Optional_Door_L2_Loading'),None)
    configs=[]
    for name,prefix,label in [
        ('RaisedStanchions','R_','07 Raised stanchions | static linked configuration'),
        ('StaticLoading','L_','08 Loading study | tongue-free L2 door, static support required')]:
        group=doc.addObject('App::DocumentObjectGroup',name);group.Label=label
        note(group,'Use','Hide Assembled and Exploded before showing this group. All placements use source definitions and ordinary expressions. Physical operation NOT RUN.')
        rows=[]
        for original in normal:
            item=alternate if name=='StaticLoading' and original['id']=='Door_L2' and alternate else original
            q=doc.addObject('App::Link',prefix+original['id']);q.setLink(item['object']);q.LinkTransform=True;group.addObject(q)
            if name=='RaisedStanchions' and original['id'].startswith(('Post_Inner_','Wire_Lifting_Loop_')):
                q.setExpression('LinkPlacement.Base.z','Parameters.RaisedPostExtension')
            if name=='StaticLoading' and original['id']=='Door_L2':
                q.LinkPlacement=App.Placement(App.Vector(),App.Rotation(App.Vector(1,0,0),95))
                q.setExpression('LinkPlacement.Rotation.Angle','Parameters.LoadingDoorAngle')
                hy='(-Parameters.BodyWidth/2-.03 mm)'
                hz='(Parameters.DeckHeight+Parameters.JointClearance+.12 mm)'
                angle='Parameters.LoadingDoorAngle'
                q.setExpression('LinkPlacement.Base.y',hy+'*(1-cos('+angle+'))+'+hz+'*sin('+angle+')')
                q.setExpression('LinkPlacement.Base.z',hz+'*(1-cos('+angle+'))-'+hy+'*sin('+angle+')')
            note(q,'SourcePart',item['id'])
            rows.append({'id':original['id'],'source_id':item['id'],'link':q.Name})
        configs.append({'name':name,'group':group.Name,'prefix':prefix,'items':rows,
            'acceptance':'Native static presentation. Historical heights/pose inferred; moving mechanisms and physical retention NOT RUN.'})
    doc.recompute()
    for config in configs:
        for row in config['items']:
            m=doc.getObject(row['link']).LinkPlacement.toMatrix()
            row['matrix_row_major']=[getattr(m,'A'+str(i)+str(j)) for i in range(1,5) for j in range(1,5)]
    return configs
