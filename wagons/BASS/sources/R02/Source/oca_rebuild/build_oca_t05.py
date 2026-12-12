#!/usr/bin/env python3
"""BR OCA T05 body: drawing datums and photo-led detail on T04 running gear.

Run in FreeCAD's Python console with runpy.run_path(PATH), as a macro, or
with a Python interpreter able to import FreeCAD, Part, Sketcher and MeshPart.
The FCStd document remains parametric without this script installed.
"""
import os, sys, json, math
from pathlib import Path
SCRIPT_ROOT=Path(__file__).resolve().parent if '__file__' in globals() else Path.cwd()
if str(SCRIPT_ROOT) not in sys.path: sys.path.insert(0,str(SCRIPT_ROOT))

for module_path in ['/usr/lib/freecad-python3/lib','/usr/lib/freecad/Mod']:
    if module_path not in sys.path and os.path.isdir(module_path):
        sys.path.append(module_path)
import FreeCAD as App
import Part, Sketcher, MeshPart

OUT = Path(os.environ.get('OCA_OUTPUT_DIR', str(Path(__file__).resolve().parent if '__file__' in globals() else Path.home() / 'OCA_T05')))
OUT.mkdir(parents=True, exist_ok=True)
(OUT/'STL').mkdir(exist_ok=True)
NAME = 'OCA_Wagon_T05'
if NAME in App.listDocuments(): App.closeDocument(NAME)
doc = App.newDocument(NAME)
sheet = doc.addObject('Spreadsheet::Sheet','Parameters')
sheet.Label = 'Parameters — yellow inputs; green derived dimensions'
for cell,txt in [('A1','OCA T05 — all lengths in mm'),('B1','VALUE'),('C1','STATUS / PURPOSE')]: sheet.set(cell,txt)
sheet.setStyle('A1:C1','bold','add')
sheet.setBackground('A1:C1',(0.15,0.23,0.29))
sheet.setForeground('A1:C1',(1.,1.,1.))
sheet.setColumnWidth('A',220); sheet.setColumnWidth('B',125); sheet.setColumnWidth('C',530)
rows={}
legacy_aliases={'HolderCornerRadius','CoverKeyLength','CoverKeyHeight','CoverKeyDepth',
                'CoverKeyClearance','SolebarThickness','SolebarDeepBottom','SolebarRaisedBottom',
                'SolebarReliefLength','SolebarRampLength','SuspensionPlateDepth',
                'SuspensionLinkDepth','AxleboxFaceDepth','BracketClearance'}
def parameter(alias,value,note,formula=False):
    row=len(rows)+2; rows[alias]=row
    sheet.set('A'+str(row),alias)
    sheet.set('B'+str(row),str(value))
    sheet.setAlias('B'+str(row),alias)
    sheet.set('C'+str(row),note)
    sheet.setBackground('B'+str(row),(0.84,0.94,0.88) if formula else (1.0,0.94,0.70))
    if alias in legacy_aliases:
        sheet.set('C'+str(row),'LEGACY — not used by T04; retained for comparison only')
        sheet.setBackground('B'+str(row),(0.86,0.87,0.88))

parameter('Scale',76.2,'OO: prototype millimetres / 76.2')
parameter('PrototypeWheelbase','6320 mm','BR OC001A Issue 1, Lot 4014')
parameter('PrototypeFrameLength','10450 mm','BR OC001A: length over headstocks')
parameter('PrototypeBodyWidth','2570 mm','BR OC001A: explicit OVERALL WIDTH, maximum body envelope')
parameter('PrototypeFloorHeight','1298 mm','BR OC001A p17 reread: 1298, correcting inherited 1288 transcription')
parameter('PrototypeBufferHeight','1060 mm','BR OC001A: buffer centre above rail')
parameter('PrototypeBufferSpacing','1714 mm','BR OC001A: buffer centre spacing')
parameter('Wheelbase','=PrototypeWheelbase / Scale','Nominal 83 mm family; diagram yields 82.9396 mm',True)
parameter('FrameLength','=PrototypeFrameLength / Scale','Frame envelope over headstocks',True)
parameter('TestDeckWidth','=PrototypeBodyWidth / Scale','Retained alias: headstock/body maximum width; structural deck is separate',True)
parameter('FloorTop','=PrototypeFloorHeight / Scale','Finished timber floor datum from corrected BR diagram',True)
parameter('BufferHeight','=PrototypeBufferHeight / Scale','Buffer pilot centre, rail-top datum',True)
parameter('BufferSpacing','=PrototypeBufferSpacing / Scale','Buffer pilot spacing',True)
parameter('DeckThickness','1.8 mm','FDM engineering choice')
parameter('DeckUnderside','=FloorTop - DeckThickness','Derived rail-top datum',True)
parameter('WheelDiameter','12 mm','Nominal bought wheel tread, not prototype new-wheel diameter')
parameter('AxleHeight','=WheelDiameter / 2','Nominal tread contact at Z=0',True)
parameter('FlangeDiameter','13.2 mm','PROVISIONAL wheel envelope; measure chosen wheels')
parameter('WheelBackToBack','14.5 mm','Reference envelope only; set bought wheels to applicable track standard')
parameter('WheelWidth','2.5 mm','PROVISIONAL reference envelope, including flange width')
parameter('FlangeWidth','0.6 mm','PROVISIONAL reference envelope')
parameter('AxleLength','26 mm','Alan Gibson manufacturer catalogue nominal pinpoint length')
parameter('AxleDiameter','2 mm','Alan Gibson manufacturer catalogue nominal shaft diameter')
parameter('AxleEndplay','0.2 mm','Initial physical trial target; verify after assembly')
parameter('CupEffectiveDepth','2.1 mm','UNVERIFIED bearing mouth-to-effective-tip depth; adjust to measured bearing')
parameter('BearingMouthSpacing','=AxleLength + AxleEndplay - 2 * CupEffectiveDepth','Does not assume axle tips lie at holder faces',True)
parameter('BearingPocketDiameter','2.15 mm','UNVERIFIED: for trial with nominal 2 mm bearing body; use coupon')
parameter('BearingPocketDepth','2.8 mm','UNVERIFIED socket depth; measure bearing before printing holders')
parameter('BearingFlangePocketDiameter','3.2 mm','UNVERIFIED flange pocket; use coupon')
parameter('BearingFlangePocketDepth','0.4 mm','UNVERIFIED flange recess; mouth assumed flush with holder inner face')
parameter('HolderWidth','3.3 mm','T04 lower bearing core depth; mouth to casting back')
parameter('HolderLength','4.8 mm','T04 bearing anchor length along wagon')
parameter('HolderBottom','3.8 mm','Rail-top datum; model engineering')
parameter('HolderCornerRadius','1.2 mm','Rounded lower casting outline; FDM core adaptation')
parameter('CoverKeyLength','2 mm','Separate cover locator, along wagon')
parameter('CoverKeyHeight','1.5 mm','Separate cover locator height in side elevation')
parameter('CoverKeyDepth','0.8 mm','Half the separate locator depth; enters both cover and core')
parameter('CoverKeyClearance','0.2 mm','Total allowance around cosmetic-cover tongue')
parameter('CarrierBottom','11.4 mm','Rail-top datum; wheel apertures clear flanges')
parameter('CarrierThickness','2 mm','FDM engineering choice')
parameter('CarrierTop','=CarrierBottom + CarrierThickness','Derived',True)
parameter('CarrierLength','16 mm','Along wagon')
parameter('CarrierEdgeMargin','0.5 mm','Material outside the adjustable countersink')
parameter('HolderFixInset','0.35 mm','Inboard offset of upper fixing from lower core midpoint')
parameter('HolderFixY','=BearingMouthSpacing / 2 + HolderWidth / 2 - HolderFixInset','Positive side fastener datum',True)
parameter('HolderScrewDiameter','1.6 mm','M1.6 bought holder fixing; not the fixed-carrier mounting')
parameter('HolderScrewClearance','1.9 mm','M1.6 trial through-hole; hand-finish as needed')
parameter('HolderScrewHeadDiameter','3 mm','Maximum head envelope: DIN 963 / DIN 965 M1.6 countersunk')
parameter('HolderScrewLength','5 mm','T04: one M1.6 x 5 per holder; overall length INCLUDES head')
parameter('CountersinkDiameter','3.2 mm','Trial printed 90-degree countersink mouth')
parameter('CountersinkDepth','=(CountersinkDiameter - HolderScrewClearance) / 2','90-degree countersink: 0.65 mm at defaults',True)
parameter('HolderNutAF','3.3 mm','Trial pocket for M1.6 DIN 934 nut, actual AF 3.2 mm')
parameter('HolderNutDepth','1.5 mm','Trial pocket for M1.6 nut, actual thickness up to 1.3 mm')
parameter('HolderNutBottom','8.6 mm','Raised side-entry nut pocket; permits compact lower axlebox')
parameter('HolderKeyLength','3.8 mm','Anti-rotation locating tongue, along wagon')
parameter('HolderKeyWidth','2.8 mm','Anti-rotation locating tongue, across wagon')
parameter('HolderKeyHeight','0.6 mm','Integral tongue above core top')
parameter('HolderKeyClearance','0.2 mm','Total width/length allowance in carrier recess')
parameter('HolderKeyRecessDepth','0.8 mm','Tongue has 0.2 mm roof clearance at defaults')
parameter('ScrewClearance','2.3 mm','M2 FIXED-CARRIER mounting and future end fixing')
parameter('NutAF','4.2 mm','M2 FIXED-CARRIER nut pocket, across flats')
parameter('NutDepth','1.8 mm','M2 FIXED-CARRIER captive nut pocket depth')
parameter('AdjustmentTravel','0.6 mm','Total transverse travel of right bearing holder')
parameter('CarrierWidth','=2 * (HolderFixY + AdjustmentTravel / 2 + CountersinkDiameter / 2 + CarrierEdgeMargin)','Across wagon; independent of compact core width',True)
parameter('WheelWindowLength','10.4 mm','Along wagon; clearance aperture in each carrier')
parameter('WheelWindowInnerY','6.6 mm','Nearest edge to centreline; reference geometry')
parameter('WheelWindowOuterY','10.7 mm','Farthest edge from centreline; reference geometry')
parameter('PivotHeight','10 mm','Longitudinal rocker axis above rail')
parameter('PivotPinDiameter','2 mm','Bought metal pin; nominal 22 mm cut length')
parameter('PivotFrameHole','2.0 mm','Hand-finish for retaining fit; glue one external end only if needed')
parameter('PivotCarrierHole','2.2 mm','Hand-finish for free rocking; nominal print clearance')
parameter('PivotEarGap','0.3 mm','Clearance each side of carrier, along wagon')
parameter('PivotEarThickness','2 mm','Printed support along wagon')
parameter('RockerKeelWidth','5 mm','Central carrier bearing boss width')
parameter('RockerKeelBottom','8 mm','Keeps 1 mm above 2 mm axle envelope')
parameter('StopY','14 mm','Rocker stop contact datum across wagon')
parameter('StopGap','0.5 mm','Nominal rest clearance; approximately 2 degrees roll')
parameter('StopOffsetX','3.5 mm','Moves stops clear of the new central holder screws and floor access')
parameter('FixedScrewY','3.8 mm','Two fixed-carrier M2 screws across wagon')
parameter('SolebarThickness','0.8 mm','FDM web thickness; NOT an original section dimension')
parameter('SolebarDeepBottom','11.6 mm','INFERRED lower edge from schematic GA; rail-top datum')
parameter('SolebarRaisedBottom','12.9 mm','INFERRED raised lower edge over axle; rail-top datum')
parameter('SolebarReliefLength','23.5 mm','INFERRED length of raised flat, centred on axle')
parameter('SolebarRampLength','2 mm','INFERRED horizontal length of each relief transition')
parameter('BondingLedgeWidth','2.8 mm','FDM assembly flange including web; not prototype section')
parameter('BondingLedgeThickness','0.8 mm','FDM glue ledge below floor')
parameter('HeadstockThickness','1.2 mm','FDM end plate; not verified prototype thickness')
parameter('HeadstockBottom','10.6 mm','INFERRED headstock lower middle from schematic GA')
parameter('HeadstockCorner','2 mm','INFERRED lower corner chamfer in end view')
parameter('FrameJointGap','0.15 mm','Model dry-fit clearance at each solebar/headstock butt joint')
parameter('BufferPilotDiameter','1 mm','Location pilot ONLY; drill to suit chosen buffer later')
parameter('FutureFixingInset','9 mm','M2 future body/coupling provision; no NEM interface claimed')
parameter('HardwareAccessDiameter','3.8 mm','Closed floor apertures for holder screws; not prototype floor detail')
parameter('SpringSpan','18 mm','Source reference leaf span, adapted at end eyes')
parameter('SpringSag','0.55 mm','Source reference leaf end-to-centre drop; editable curved sketch')
parameter('SpringTipRise','4.8 mm','Upper leaf tip above model axle centre; inferred')
parameter('LeafThickness','0.30 mm','Trial leaf band thickness; native curved solid')
parameter('LeafGap','0.22 mm','Visible gap between source-led leaf bands')
parameter('LeafDepth','2.85 mm','Source-led spring depth increased 0.5 mm at front to conceal the hidden nut anchor')
parameter('SuspensionPlateDepth','0.55 mm','FDM backing plates; unmeasured depth')
parameter('SuspensionLinkDepth','0.95 mm','FDM open hanger plate depth')
parameter('AxleboxFaceDepth','1.05 mm','FDM cover casting depth, ahead of core outer face')
parameter('AxleboxCapDiameter','2.2 mm','Circular lid diameter measured from the supplied model')
parameter('BracketClearance','0.4 mm','T04 assembly clearance; fixed brackets have separate geometry')
parameter('HolderAnchorWidth','4.0 mm','T04 upper anchor spans inboard of bearing mouth')
parameter('HolderAnchorBottom','8.3 mm','Raised anchor clears the bought wheel envelope')
parameter('NutEntryWidth','=2 * HolderNutAF / sqrt(3) + 0.1 mm','Entry passes flat-Y orientation of hex nut',True)
parameter('SpringInnerY','11.6 mm','T04 source-led leaf inner face')
parameter('SpringEyeInnerY','12.7 mm','Rolled eyes clear the inboard fixed brackets during disassembly')
parameter('SpringLinkInnerY','13.2 mm','Moving lower links clear fixed inboard brackets')
parameter('SpringLinkThickness','0.45 mm','Each of two transverse cheek plates')
parameter('SpringLinkSpacing','0.8 mm','Rear-face spacing between link cheeks')
parameter('AxleboxLipDepth','0.22 mm','Integral round casting rim projection')
parameter('AxleboxLidDepth','0.23 mm','Integral circular cover projection')
parameter('HornOpening','5.6 mm','Fixed guide opening clears 4.8 mm moving casting')
parameter('HornRearY','10.4 mm','Fixed horn plate behind the leaves; running-clearance adaptation')
parameter('HornPlateDepth','0.6 mm','Trial depth of fixed folded horn plates')
parameter('HornKeeperTop','2.9 mm','Allows rocking clearance below moving casting')
parameter('SideframeMountX','20 mm','Two hidden removable sideframe mounts, either side of centre')
parameter('SideframeMountY','13.1 mm','Positive-side M1.6 fixing centre')
parameter('SideframeMountBottom','12.2 mm','Hidden mounting-boss underside')
parameter('SideframeNutBottom','12.4 mm','Sideframe captive-nut pocket lower datum')
parameter('SideframeNutDepth','1.5 mm','M1.6 nut pocket depth')
from t05_body_module import register_body_parameters, build_body
from t05_floor_module import register_floor_parameters, build_floor
register_body_parameters(globals())
register_floor_parameters(globals())
parameter('StructuralDeckWidth','=BodyInsideWidth + 2 * DoorWallThickness','Deck beneath the door skins; not the maximum rail envelope',True)
parameter('StructuralDeckTop','=FloorTop - FloorInsertThickness','Recessed support below the lift-out timber floor',True)
parameter('FixedMountHeadDiameter','4.0 mm','Provisional maximum M2 countersunk head envelope')
parameter('FixedMountCountersinkDiameter','4.2 mm','Model recess with 0.2 mm diametral head allowance')
parameter('FixedMountCountersinkDepth','=(FixedMountCountersinkDiameter - ScrewClearance) / 2','90-degree countersink depth',True)
parameter('FixedMountScrewLength','6 mm','M2 x 6 countersunk fixing; overall length includes head')
doc.recompute()

P=lambda s:'Parameters.'+s
def expr(o,prop,s): o.setExpression(prop,s)
def styled(o,color=(0.18,0.29,0.38)):
    if hasattr(o,'ViewObject'):
        try: o.ViewObject.ShapeColor=color; o.ViewObject.LineColor=(0.08,0.10,0.12)
        except Exception: pass
    return o
def hide(o):
    try: o.Visibility=False
    except Exception: pass
def box(name,l,w,h,x,y,z):
    o=doc.addObject('Part::Box',name)
    for pr,s in [('Length',l),('Width',w),('Height',h),('Placement.Base.x',x),('Placement.Base.y',y),('Placement.Base.z',z)]: expr(o,pr,s)
    hide(o); return o
def cylinder(name,r,h,x,y,z,axis='z'):
    o=doc.addObject('Part::Cylinder',name)
    if axis=='x': o.Placement.Rotation=App.Rotation(App.Vector(0,0,1),App.Vector(1,0,0))
    if axis=='y': o.Placement.Rotation=App.Rotation(App.Vector(0,0,1),App.Vector(0,1,0))
    if axis=='-y': o.Placement.Rotation=App.Rotation(App.Vector(0,0,1),App.Vector(0,-1,0))
    for pr,s in [('Radius',r),('Height',h),('Placement.Base.x',x),('Placement.Base.y',y),('Placement.Base.z',z)]: expr(o,pr,s)
    hide(o); return o
def fuse(name,parts):
    o=doc.addObject('Part::MultiFuse',name); o.Shapes=parts
    # Retain native seam faces on the compact mechanism. OCCT refinement of
    # coincident slot/anchor faces can create an invalid result at these sizes.
    o.Refine=not any(word in name for word in ('Carrier','IntegratedCasting','BearingHolder'))
    for p in parts: hide(p)
    hide(o); return o
def cut(name,base,tools):
    tool=fuse(name+'Tools',tools) if len(tools)>1 else tools[0]
    o=doc.addObject('Part::Cut',name); o.Base=base; o.Tool=tool
    o.Refine=not any(word in name for word in ('Carrier','BearingHolder'))
    hide(base);hide(tool);hide(o); return o
def hexnut(name,x,y,z,depth=None,af=None):
    o=doc.addObject('Part::Prism',name); o.Polygon=6
    expr(o,'Circumradius',(af or P('NutAF'))+' / sqrt(3)')
    expr(o,'Height',depth or P('NutDepth'))
    # Vertex along X gives horizontal Y flats separated by NutAF.
    for pr,s in [('Placement.Base.x',x),('Placement.Base.y',y),('Placement.Base.z',z)]:expr(o,pr,s)
    hide(o);return o
def slot(name,x,y,z,depth,diameter=None):
    diameter=diameter or P('HolderScrewClearance')
    rad='('+diameter+')/2'; travel=P('AdjustmentTravel')
    return fuse(name,[cylinder(name+'A',rad,depth,x,'('+y+') - '+travel+'/2',z),cylinder(name+'B',rad,depth,x,'('+y+') + '+travel+'/2',z),box(name+'Middle',diameter,travel,depth,'('+x+') - '+rad,'('+y+') - '+travel+'/2',z)])

def cone(name,r1,r2,h,x,y,z):
    o=doc.addObject('Part::Cone',name)
    for pr,s in [('Radius1',r1),('Radius2',r2),('Height',h),('Placement.Base.x',x),('Placement.Base.y',y),('Placement.Base.z',z)]:expr(o,pr,s)
    hide(o);return o

def profile_pad(name,points,position,rotation,thickness):
    """Native, fully constrained polygon sketch and pad. Points are expressions.

    Each vertex has two driving coordinates and coincident adjacent endpoints.
    No Block constraints, frozen BRep shapes or scripted geometry proxies.
    """
    b=doc.addObject('PartDesign::Body',name+'Body')
    sk=doc.addObject('Sketcher::SketchObject',name+'Outline');b.addObject(sk)
    n=len(points)
    initial=[App.Vector(100+10*math.cos(i*2*math.pi/n),20+5*math.sin(i*2*math.pi/n),0) for i in range(n)]
    for i in range(n):sk.addGeometry(Part.LineSegment(initial[i],initial[(i+1)%n]),False)
    for i in range(n):sk.addConstraint(Sketcher.Constraint('Coincident',i,2,(i+1)%n,1))
    for i,point in enumerate(points):
        for axis,pr,val in [('X','DistanceX',initial[i].x),('Y','DistanceY',initial[i].y)]:
            idx=sk.addConstraint(Sketcher.Constraint(pr,i,1,val))
            alias='V'+str(i)+axis;sk.renameConstraint(idx,alias)
            expr(sk,'Constraints.'+alias,point[0 if axis=='X' else 1])
    sk.Placement.Rotation=rotation
    for pr,s in zip(['Placement.Base.x','Placement.Base.y','Placement.Base.z'],position):expr(sk,pr,s)
    pd=b.newObject('PartDesign::Pad',name+'Pad');pd.Profile=sk;expr(pd,'Length',thickness)
    doc.recompute();hide(sk);hide(b);return b

def traced_pad(name,segments,position,rotation,thickness):
    """Native constrained outline with lines and quadratic/cubic B-splines.

    segments: list of lists of (X-expression,Z-expression) poles; two poles
    make a line, three/four make a Bezier curve. Control circles expose native
    editable spline poles; dimensional expressions drive every coordinate.
    """
    b=doc.addObject('PartDesign::Body',name+'Body')
    sk=doc.addObject('Sketcher::SketchObject',name+'Outline');b.addObject(sk)
    def val(e):
        q=sheet.evalExpression(e);return float(q.Value if hasattr(q,'Value') else q)
    for si,seg in enumerate(segments):
        pts=[App.Vector(val(x),val(z),0) for x,z in seg]
        if len(seg)==2:
            gi=sk.addGeometry(Part.LineSegment(*pts),False)
            for j,(x,z) in enumerate(seg):
                for axis,typ,value,e in [('X','DistanceX',pts[j].x,x),('Y','DistanceY',pts[j].y,z)]:
                    ci=sk.addConstraint(Sketcher.Constraint(typ,gi,j+1,value));alias=f'S{si}P{j}{axis}'
                    sk.renameConstraint(ci,alias);expr(sk,'Constraints.'+alias,e)
        else:
            degree=len(pts)-1
            c=Part.BSplineCurve();c.buildFromPolesMultsKnots(pts,[degree+1,degree+1],[0.,1.],False,degree)
            gi=sk.addGeometry(c,False)
            for j,((x,z),pt) in enumerate(zip(seg,pts)):
                control=sk.addGeometry(Part.Circle(pt,App.Vector(0,0,1),1),True)
                sk.addConstraint(Sketcher.Constraint('InternalAlignment:Sketcher::BSplineControlPoint',control,3,gi,j))
                sk.addConstraint(Sketcher.Constraint('Radius',control,1.0))
                for axis,typ,value,e in [('X','DistanceX',pt.x,x),('Y','DistanceY',pt.y,z)]:
                    ci=sk.addConstraint(Sketcher.Constraint(typ,control,3,value));alias=f'S{si}P{j}{axis}'
                    sk.renameConstraint(ci,alias);expr(sk,'Constraints.'+alias,e)
    sk.Placement.Rotation=rotation
    for pr,s in zip(['Placement.Base.x','Placement.Base.y','Placement.Base.z'],position):expr(sk,pr,s)
    pd=b.newObject('PartDesign::Pad',name+'Pad');pd.Profile=sk;expr(pd,'Length',thickness)
    doc.recompute();hide(sk);hide(b);return b

def countersink(name,x,y,slotted=False):
    z=P('CarrierTop')+' - '+P('CountersinkDepth')
    r1=P('HolderScrewClearance')+'/2';r2=P('CountersinkDiameter')+'/2';h=P('CountersinkDepth')
    if not slotted:return cone(name,r1,r2,h,x,y,z)
    travel=P('AdjustmentTravel')
    ends=[cone(name+'A',r1,r2,h,x,'('+y+') - '+travel+'/2',z),cone(name+'B',r1,r2,h,x,'('+y+') + '+travel+'/2',z)]
    # The trapezium sweeps the bevel continuously between cone ends, along Y.
    points=[('100 mm - '+r1,z),('100 mm + '+r1,z),('100 mm + '+r2,P('CarrierTop')),('100 mm - '+r2,P('CarrierTop'))]
    mid=profile_pad(name+'Sweep',points,['('+x+') - 100 mm','('+y+') + '+travel+'/2','0 mm'],App.Rotation(App.Vector(1,0,0),90),travel)
    return fuse(name,ends+[mid])

# The deck begins with a fully constrained sketch and a native Pad.
body=doc.addObject('PartDesign::Body','DeckBody')
sketch=doc.addObject('Sketcher::SketchObject','DeckOutline'); body.addObject(sketch)
sketch.addGeometry(Part.LineSegment(App.Vector(0,0,0),App.Vector(137,0,0)),False)
sketch.addGeometry(Part.LineSegment(App.Vector(137,0,0),App.Vector(137,34,0)),False)
sketch.addGeometry(Part.LineSegment(App.Vector(137,34,0),App.Vector(0,34,0)),False)
sketch.addGeometry(Part.LineSegment(App.Vector(0,34,0),App.Vector(0,0,0)),False)
for i in range(4): sketch.addConstraint(Sketcher.Constraint('Coincident',i,2,(i+1)%4,1))
for i in [0,2]:sketch.addConstraint(Sketcher.Constraint('Horizontal',i))
for i in [1,3]:sketch.addConstraint(Sketcher.Constraint('Vertical',i))
sketch.addConstraint(Sketcher.Constraint('Coincident',0,1,-1,1))
idx=sketch.addConstraint(Sketcher.Constraint('Distance',0,137));sketch.renameConstraint(idx,'FrameLength');expr(sketch,'Constraints.FrameLength',P('FrameLength'))
idx=sketch.addConstraint(Sketcher.Constraint('Distance',1,34));sketch.renameConstraint(idx,'DeckWidth');expr(sketch,'Constraints.DeckWidth',P('StructuralDeckWidth'))
for pr,s in [('Placement.Base.x','-'+P('FrameLength')+'/2'),('Placement.Base.y','-'+P('StructuralDeckWidth')+'/2'),('Placement.Base.z',P('DeckUnderside'))]:expr(sketch,pr,s)
pad=body.newObject('PartDesign::Pad','StructuralDeckPad');pad.Profile=sketch;expr(pad,'Length',P('StructuralDeckTop')+' - '+P('DeckUnderside'));doc.recompute();hide(sketch)
extras=[]; frameholes=[]
# Fixed axle at -WB/2; two positive clamping pads.
for s in [-1,1]:
    y=str(s)+' * '+P('FixedScrewY')
    extras.append(box('FixedMountPad'+str(s).replace('-','M'),'6 mm','5.2 mm',P('DeckUnderside')+' - '+P('CarrierTop'),'-'+P('Wheelbase')+'/2 - 3 mm','('+y+') - 2.6 mm',P('CarrierTop')))
    frameholes.append(cylinder('FixedMountDrill'+str(s).replace('-','M'),P('ScrewClearance')+'/2','10 mm','-'+P('Wheelbase')+'/2',y,P('CarrierBottom')))
    frameholes.append(cone('FixedMountCountersink'+str(s).replace('-','M'),P('ScrewClearance')+'/2',P('FixedMountCountersinkDiameter')+'/2',P('FixedMountCountersinkDepth'),'-'+P('Wheelbase')+'/2',y,P('StructuralDeckTop')+' - '+P('FixedMountCountersinkDepth')))
# Rocker ears are beyond cassette ends and avoid the complete wheel envelope.
for s in [-1,1]:
    ex=P('Wheelbase')+'/2 '+ ('+ '+P('CarrierLength')+'/2 + '+P('PivotEarGap') if s>0 else '- '+P('CarrierLength')+'/2 - '+P('PivotEarGap')+' - '+P('PivotEarThickness'))
    extras.append(box('RockerEar'+str(s).replace('-','M'),P('PivotEarThickness'),'6 mm',P('DeckUnderside')+' - '+P('RockerKeelBottom'),ex,'-3 mm',P('RockerKeelBottom')))
    frameholes.append(cylinder('PivotEarDrill'+str(s).replace('-','M'),P('PivotFrameHole')+'/2',P('PivotEarThickness')+' + 0.4 mm','('+ex+') - 0.2 mm','0 mm',P('PivotHeight'),'x'))
    sy=str(s)+' * '+P('StopY')
    extras.append(box('RockerStop'+str(s).replace('-','M'),'2 mm','2 mm',P('DeckUnderside')+' - '+P('CarrierTop')+' - '+P('StopGap'),P('Wheelbase')+'/2 + '+P('StopOffsetX')+' - 1 mm','('+sy+') - 1 mm',P('CarrierTop')+' + '+P('StopGap')))
# End provision for a future removable body/coupling plate. No coupling standard assumed.
for s in [-1,1]:
    frameholes.append(cylinder('FutureEndFixing'+str(s).replace('-','M'),P('ScrewClearance')+'/2','10 mm',str(s)+' * ('+P('FrameLength')+'/2 - '+P('FutureFixingInset')+')','0 mm',P('DeckUnderside')+' - 1 mm'))
for axle in [-1,1]:
    for side in [-1,1]:
        for along in [0]:
            hx=str(axle)+' * '+P('Wheelbase')+'/2'
            hy=str(side)+' * '+P('HolderFixY')
            name='HardwareAccess'+str(axle).replace('-','M')+str(side).replace('-','M')+str(along).replace('-','M')
            if side>0:frameholes.append(slot(name,hx,hy,P('DeckUnderside')+' - 0.1 mm',P('DeckThickness')+' + 0.2 mm',P('HardwareAccessDiameter')))
            else:frameholes.append(cylinder(name,P('HardwareAccessDiameter')+'/2',P('DeckThickness')+' + 0.2 mm',hx,hy,P('DeckUnderside')+' - 0.1 mm'))
# The sideframes are removable so their fixed guides can sit behind the leaves.
for along in [-1,1]:
    for side in [-1,1]:
        tag=('A' if along<0 else 'B')+('L' if side<0 else 'R')
        sx=str(along)+' * '+P('SideframeMountX')
        sy=str(side)+' * '+P('SideframeMountY')
        frameholes.append(cylinder('SideframeMountBore'+tag,P('HolderScrewClearance')+'/2',P('DeckThickness')+' + 0.2 mm',sx,sy,P('DeckUnderside')+' - 0.1 mm'))
        frameholes.append(cone('SideframeMountCountersink'+tag,P('HolderScrewClearance')+'/2',P('CountersinkDiameter')+'/2',P('CountersinkDepth'),sx,sy,P('StructuralDeckTop')+' - '+P('CountersinkDepth')))
main=cut('MainFrame',fuse('FrameBlank',[body]+extras),frameholes)
main.Label='01 Main frame — recessed structural deck and T04 running-gear mounts'

# T04 fixed structural parts, rebuilt from supplied reference.
from t04_frame_module import build_frame_details
solebar_left, solebar_right = build_frame_details(globals())
hp=[('100 mm - '+P('TestDeckWidth')+'/2',P('DeckUnderside')),
    ('100 mm + '+P('TestDeckWidth')+'/2',P('DeckUnderside')),
    ('100 mm + '+P('TestDeckWidth')+'/2',P('HeadstockBottom')+' + '+P('HeadstockCorner')),
    ('100 mm + '+P('TestDeckWidth')+'/2 - '+P('HeadstockCorner'),P('HeadstockBottom')),
    ('100 mm - '+P('TestDeckWidth')+'/2 + '+P('HeadstockCorner'),P('HeadstockBottom')),
    ('100 mm - '+P('TestDeckWidth')+'/2',P('HeadstockBottom')+' + '+P('HeadstockCorner'))]
headstock_web=profile_pad('Headstock',hp,[P('FrameLength')+'/2 - '+P('HeadstockThickness'),'-100 mm','0 mm'],App.Rotation(App.Vector(0,1,0),App.Vector(0,0,1),App.Vector(1,0,0),'ZXY'),P('HeadstockThickness'))
head_ledge=box('HeadstockBondingLedge',P('BondingLedgeWidth'),P('TestDeckWidth')+' - 2 * '+P('BondingLedgeWidth')+' - 2 * '+P('FrameJointGap'),P('BondingLedgeThickness'),P('FrameLength')+'/2 - '+P('BondingLedgeWidth'),'-'+P('TestDeckWidth')+'/2 + '+P('BondingLedgeWidth')+' + '+P('FrameJointGap'),P('DeckUnderside')+' - '+P('BondingLedgeThickness'))
pilots=[cylinder('BufferPilot'+str(s).replace('-','M'),P('BufferPilotDiameter')+'/2',P('BondingLedgeWidth')+' + 0.4 mm',P('FrameLength')+'/2 - '+P('BondingLedgeWidth')+' - 0.2 mm',str(s)+' * '+P('BufferSpacing')+'/2',P('BufferHeight'),'x') for s in [-1,1]]
headstock_b=cut('HeadstockB',fuse('HeadstockBlank',[headstock_web,head_ledge]),pilots);headstock_b.Label='06 Headstock — end B; buffer location pilots'
headstock_a=doc.addObject('Part::Mirroring','HeadstockA');headstock_a.Source=headstock_b;headstock_a.Normal=App.Vector(1,0,0);headstock_a.Base=App.Vector(0,0,0);headstock_a.Label='06 Headstock — end A; mirrored print'
frameparts=[solebar_left,solebar_right,headstock_a,headstock_b]
doc.recompute()
print('T05_FIXED_FRAME_BUILT',flush=True)


def carrier(which):
    xx=('-' if which=='Fixed' else '')+P('Wheelbase')+'/2'
    plate=box(which+'CarrierPlate',P('CarrierLength'),P('CarrierWidth'),P('CarrierThickness'),'('+xx+') - '+P('CarrierLength')+'/2','-'+P('CarrierWidth')+'/2',P('CarrierBottom'))
    adds=[plate]; holes=[]
    for side in [-1,1]:
        yy=('-'+P('WheelWindowOuterY')) if side<0 else P('WheelWindowInnerY')
        holes.append(box(which+'WheelWindow'+str(side).replace('-','M'),P('WheelWindowLength'),P('WheelWindowOuterY')+' - '+P('WheelWindowInnerY'),'8 mm','('+xx+') - '+P('WheelWindowLength')+'/2',yy,P('CarrierBottom')+' - 1 mm'))
        for ss in [0]:
            hx=xx
            hy=str(side)+' * '+P('HolderFixY')
            if side>0: holes.append(slot(which+'AdjustSlot'+str(ss).replace('-','M'),hx,hy,P('CarrierBottom')+' - 0.2 mm','3 mm'))
            else: holes.append(cylinder(which+'DatumDrill'+str(ss).replace('-','M'),P('HolderScrewClearance')+'/2','3 mm',hx,hy,P('CarrierBottom')+' - 0.2 mm'))
            holes.append(countersink(which+'Countersink'+str(side).replace('-','M')+str(ss).replace('-','M'),hx,hy,side>0))
            kw=P('HolderKeyWidth')+' + '+P('HolderKeyClearance')+(' + '+P('AdjustmentTravel') if side>0 else '')
            holes.append(box(which+'HolderKeyRecess'+str(side).replace('-','M'),P('HolderKeyLength')+' + '+P('HolderKeyClearance'),kw,P('HolderKeyRecessDepth')+' + 0.02 mm','('+xx+') - ('+P('HolderKeyLength')+' + '+P('HolderKeyClearance')+')/2','('+hy+') - ('+kw+')/2',P('CarrierBottom')+' - 0.02 mm'))
    if which=='Fixed':
        for s in [-1,1]:
            yy=str(s)+' * '+P('FixedScrewY')
            adds.append(box('FixedNutBoss'+str(s).replace('-','M'),'5.2 mm','5.2 mm',P('NutDepth'),'('+xx+') - 2.6 mm','('+yy+') - 2.6 mm',P('CarrierBottom')+' - '+P('NutDepth')))
            holes.append(hexnut('FixedNutPocket'+str(s).replace('-','M'),xx,yy,P('CarrierBottom')+' - '+P('NutDepth')+' - 0.01 mm',P('NutDepth')+' + 0.01 mm'))
            holes.append(cylinder('FixedCarrierBoltHole'+str(s).replace('-','M'),P('ScrewClearance')+'/2','8 mm',xx,yy,P('CarrierBottom')+' - 3 mm'))
    else:
        adds.append(box('RockerKeel',P('CarrierLength'),P('RockerKeelWidth'),P('CarrierBottom')+' - '+P('RockerKeelBottom'),'('+xx+') - '+P('CarrierLength')+'/2','-'+P('RockerKeelWidth')+'/2',P('RockerKeelBottom')))
        holes.append(cylinder('RockerPivotDrill',P('PivotCarrierHole')+'/2',P('CarrierLength')+' + 1 mm','('+xx+') - '+P('CarrierLength')+'/2 - 0.5 mm','0 mm',P('PivotHeight'),'x'))
    o=cut(which+'Carrier',fuse(which+'CarrierBlank',adds) if len(adds)>1 else plate,holes)
    o.Label=('02 Fixed' if which=='Fixed' else '03 Rocking')+' axle carrier'
    return o
fixed=carrier('Fixed'); rocker=carrier('Rocking')

from t04_suspension_module import build_suspension
holders = build_suspension(globals())
detailparts=[]
keyparts=[]
printparts=[main,fixed,rocker]+holders+frameparts
printed=doc.addObject('App::DocumentObjectGroup','PrintedParts'); printed.Label='PRINTED — eleven assembled components'
printed.addObjects(printparts)
for o in printparts: styled(o,(0.20,0.31,0.40) if o==main else ((0.18,0.23,0.25) if o in frameparts else ((0.78,0.38,0.12) if o in [fixed,rocker] else (0.65,0.68,0.70))))

# Bought hardware: schematic wheel envelopes are expressly non-printable.
refs=doc.addObject('App::DocumentObjectGroup','BoughtReference'); refs.Label='REFERENCE ONLY — bought wheel envelopes and rocker pin'
refparts=[]
for a in [-1,1]:
    xx=str(a)+' * '+P('Wheelbase')+'/2';tag='A' if a<0 else 'B'
    shaft=cylinder('AxleEnvelope'+tag,P('AxleDiameter')+'/2',P('AxleLength'),xx,'-'+P('AxleLength')+'/2',P('AxleHeight'),'y')
    pieces=[shaft]
    for s in [-1,1]:
        yy='-'+P('WheelBackToBack')+'/2 - '+P('WheelWidth') if s<0 else P('WheelBackToBack')+'/2'
        fy='-'+P('WheelBackToBack')+'/2 - '+P('FlangeWidth') if s<0 else P('WheelBackToBack')+'/2'
        pieces.extend([cylinder('Wheel'+tag+str(s).replace('-','M'),P('WheelDiameter')+'/2',P('WheelWidth'),xx,yy,P('AxleHeight'),'y'),cylinder('Flange'+tag+str(s).replace('-','M'),P('FlangeDiameter')+'/2',P('FlangeWidth'),xx,fy,P('AxleHeight'),'y')])
    o=fuse('WheelsetReference'+tag,pieces);o.Label='REFERENCE — 12 mm wheels / 26 mm axle '+tag;styled(o,(0.34,0.36,0.39));refparts.append(o)
pin=cylinder('RockerPinReference',P('PivotPinDiameter')+'/2','22 mm',P('Wheelbase')+'/2 - 11 mm','0 mm',P('PivotHeight'),'x');pin.Label='REFERENCE — 2 mm metal pin, cut 22 mm';styled(pin,(0.65,0.67,0.70));refparts.append(pin)
for a in [-1,1]:
    for side in [-1,1]:
        for along in [0]:
            tag=('A' if a<0 else 'B')+('L' if side<0 else 'R')+'1'
            hx=str(a)+' * '+P('Wheelbase')+'/2'
            hy=str(side)+' * '+P('HolderFixY')
            # Flush 90-degree maximum head envelope; threads and drive omitted.
            hd='('+P('HolderScrewHeadDiameter')+' - '+P('HolderScrewDiameter')+')/2'
            pieces=[cylinder('HolderBoltShaft'+tag,P('HolderScrewDiameter')+'/2',P('HolderScrewLength')+' - ('+hd+')',hx,hy,P('CarrierTop')+' - '+P('HolderScrewLength')),
                    cone('HolderBoltHead'+tag,P('HolderScrewDiameter')+'/2',P('HolderScrewHeadDiameter')+'/2',hd,hx,hy,P('CarrierTop')+' - ('+hd+')')]
            bolt=fuse('HolderBoltReference'+tag,pieces);bolt.Label='REFERENCE — M1.6x5 countersunk, no washer '+tag;styled(bolt,(0.32,0.34,0.36));refparts.append(bolt)
            nblank=hexnut('HolderNutBlank'+tag,hx,hy,P('HolderNutBottom')+' + '+P('HolderNutDepth')+' - 1.3 mm','1.3 mm','3.2 mm');nblank.Placement.Rotation=App.Rotation(App.Vector(0,0,1),0)
            n=cut('HolderNutReference'+tag,nblank,[cylinder('HolderNutBore'+tag,'0.8 mm','2 mm',hx,hy,P('HolderNutBottom')+' - 0.1 mm')]);n.Label='REFERENCE — M1.6 captive nut '+tag;styled(n,(0.32,0.34,0.36));refparts.append(n)
for side in [-1,1]:
    hx='-'+P('Wheelbase')+'/2';hy=str(side)+' * '+P('FixedScrewY');tag='L' if side<0 else 'R'
    head_height='('+P('FixedMountHeadDiameter')+' - 2 mm) / 2'
    pieces=[cylinder('FixedBoltShaft'+tag,'1 mm',P('FixedMountScrewLength')+' - ('+head_height+')',hx,hy,P('StructuralDeckTop')+' - '+P('FixedMountScrewLength')),
            cone('FixedBoltHead'+tag,'1 mm',P('FixedMountHeadDiameter')+'/2',head_height,hx,hy,P('StructuralDeckTop')+' - ('+head_height+')')]
    bolt=fuse('FixedBoltReference'+tag,pieces);bolt.Label='REFERENCE — M2x6 countersunk, flush below removable floor '+tag;styled(bolt,(0.32,0.34,0.36));refparts.append(bolt)
for along in [-1,1]:
    for side in [-1,1]:
        tag=('A' if along<0 else 'B')+('L' if side<0 else 'R')
        sx=str(along)+' * '+P('SideframeMountX')
        sy=str(side)+' * '+P('SideframeMountY')
        hd='('+P('HolderScrewHeadDiameter')+' - '+P('HolderScrewDiameter')+')/2'
        bolt=fuse('SideframeBoltReference'+tag,[
            cylinder('SideframeBoltShaft'+tag,P('HolderScrewDiameter')+'/2',P('HolderScrewLength')+' - ('+hd+')',sx,sy,P('StructuralDeckTop')+' - '+P('HolderScrewLength')),
            cone('SideframeBoltHead'+tag,P('HolderScrewDiameter')+'/2',P('HolderScrewHeadDiameter')+'/2',hd,sx,sy,P('StructuralDeckTop')+' - ('+hd+')')])
        bolt.Label='REFERENCE — M1.6x5 removable sideframe fixing '+tag
        styled(bolt,(0.32,0.34,0.36));refparts.append(bolt)
        blank=hexnut('SideframeNutBlank'+tag,sx,sy,P('SideframeNutBottom')+' + '+P('SideframeNutDepth')+' - 1.3 mm','1.3 mm','3.2 mm')
        nut=cut('SideframeNutReference'+tag,blank,[cylinder('SideframeNutBore'+tag,'0.8 mm','2 mm',sx,sy,P('SideframeNutBottom')+' - 0.1 mm')])
        nut.Label='REFERENCE — M1.6 captive sideframe nut '+tag
        styled(nut,(0.32,0.34,0.36));refparts.append(nut)
refs.addObjects(refparts)
print('T05_RUNNING_GEAR_BUILT',flush=True)

# Bearing fit coupon, deliberately separate from the vehicle. Seven stepped sockets.
couponparts=[]
cb=box('CouponBlank','58 mm','12 mm','4 mm','-29 mm','28 mm','0 mm')
ch=[]
for i,diam in enumerate([1.95,2.00,2.05,2.10,2.15,2.20,2.25]):
    x=-24+i*8
    ch.append(cylinder('CouponBore'+str(i),str(diam/2)+' mm','2.8 mm',str(x)+' mm','34 mm','1.2 mm'))
    ch.append(cylinder('CouponFlange'+str(i),P('BearingFlangePocketDiameter')+'/2',P('BearingFlangePocketDepth'),str(x)+' mm','34 mm','4 mm - '+P('BearingFlangePocketDepth')))
    # Index notches identify left-to-right direction: one V-free square notch at 1.95 end.
ch.append(box('CouponIndexNotch','2 mm','2 mm','5 mm','-29 mm','28 mm','-0.5 mm'))
coupon=cut('BearingFitCoupon',cb,ch);coupon.Label='LEGACY FIT COUPON — retained from T04; excluded from T05 body exports';styled(coupon,(0.76,0.58,0.22))
coupon_group=doc.addObject('App::DocumentObjectGroup','Calibration');coupon_group.Label='LEGACY T04 — optional bearing coupon reference';coupon_group.addObject(coupon)

# T05 body: diagram envelope, source-led sections and photographic detail.
floor_insert=build_floor(globals())
print('T05_TIMBER_FLOOR_BUILT',flush=True)
body_result=build_body(globals())
print('T05_BODY_BUILT',flush=True)
bodyparts=list(body_result['parts'])+[floor_insert]
frameparts=[solebar_left,solebar_right]+list(body_result['ends'])
printparts=[main,fixed,rocker]+holders+[solebar_left,solebar_right]+bodyparts
printed.Group=printparts
printed.Label='ASSEMBLY — frame, six doors, four posts, two ends and floor'
for o in body_result['doors']+body_result['stanchions']+body_result['ends']:
    styled(o,(0.40,0.15,0.10))
styled(floor_insert,(0.43,0.36,0.26))
notes=doc.addObject('App::FeaturePython','ReadMe')
notes.Label='READ ME — T05 OCA body and photographic detail'
notes.addProperty('App::PropertyString','Status').Status='Native CAD body study; printed fit and running remain untested.'
notes.addProperty('App::PropertyString','Source').Source='BR OC001A Issue 1 Lot 4014 p17 defines body envelope/apertures. Supplied PJD1974 model supplies shape references (Cults private use). Martyn Read photographs, Didcot owner description and RAIB Bulletin05/2009 establish visible features.'
notes.addProperty('App::PropertyString','Scope').Scope='Six closed drop doors, four separate stanchions, two framed ends integrated with headstocks, lift-out timber floor, channel ribs, rails, lower hinges and upper pin details. T04 running gear retained. Full brake gear, buffers and couplings remain later stages.'
notes.addProperty('App::PropertyString','DatumCorrection').DatumCorrection='Original diagram reread gives floor1298mm, correcting earlier1288mm by +0.131234mm at OO. 2570 overall,2435 between doors,2339 between stanchions,10438 inside length,2203 overall height,3595/2718/3595 door apertures.'
notes.addProperty('App::PropertyString','ModelAdaptations').ModelAdaptations='Wall and relief sizes are model choices, not measured steel sections. Floor plank direction/spacing follow supplied model and remain unconfirmed. The inherited wide sideframes remain engineering adaptations. Doors are separate closed display components, not tested working hinges.'
notes.addProperty('App::PropertyString','FloorAccess').FloorAccess='Lift out floor insert to expose fixings. T05 uses two M2x6 countersunk fixed-carrier screws and lowers four M1.6 sideframe heads to the recessed support surface. Bearings and cassettes are unchanged. Do not mix T04 MainFrame/Headstocks with the T05 body.'
notes.addProperty('App::PropertyString','Edit').Edit='Change yellow Parameters cells and recompute. Green cells derive from them. All geometry uses native FreeCAD features; no external proxy is required.'
notes.addProperty('App::PropertyString','Provenance').Provenance='Private reference study derived in part from supplied PJD1974 shapes. No redistribution licence for those source shapes is asserted.'

doc.recompute()
for o in doc.Objects:
    if o not in printparts+refparts+[coupon]:hide(o)
for o in printparts+refparts:
    try:o.Visibility=True
    except Exception:pass
hide(coupon)

def export_stl(shape,path,rot=None):
    sh=shape.copy()
    if rot:sh.rotate(App.Vector(0,0,0),App.Vector(*rot[0]),rot[1])
    bb=sh.BoundBox;sh.translate(App.Vector(-bb.XMin,-bb.YMin,-bb.ZMin))
    mesh=MeshPart.meshFromShape(Shape=sh,LinearDeflection=0.012,AngularDeflection=0.20,Relative=False)
    mesh.write(str(path))
    return {'file':path.name,'triangles':mesh.CountFacets,'bounds_mm':[round(sh.BoundBox.XLength,4),round(sh.BoundBox.YLength,4),round(sh.BoundBox.ZLength,4)]}

# Individual parts in initial fabrication orientations, one solid per file.
doc.recompute()
doc.saveAs(str(OUT/(NAME+'.FCStd')))
for obj in printparts:
    print('T05_PART',obj.Name,obj.Shape.ShapeType,len(obj.Shape.Solids),obj.Shape.isValid(),round(obj.Shape.Volume,6),flush=True)
exports=[]
for index,o in enumerate(printparts,1):
    rot=None
    if o.Name in ('MainFrame','FixedCarrier','RockingCarrier'):
        rot=((1,0,0),180)
    elif 'BearingHolder' in o.Name:
        rot=((1,0,0),90 if 'Left' in o.Name else -90)
    elif o.Name.startswith('Solebar'):
        rot=((1,0,0),90 if 'Left' in o.Name else -90)
    elif o in body_result['doors']+body_result['stanchions']:
        rot=((1,0,0),90 if o.Shape.BoundBox.Center.y>0 else -90)
    elif o in body_result['ends']:
        rot=((0,1,0),-90 if o.Shape.BoundBox.Center.x>0 else 90)
    exports.append(export_stl(o.Shape,OUT/('STL/%02d_%s.stl'%(index,o.Name)),rot))
Part.export(printparts,str(OUT/(NAME+'.step')))
doc.recompute()
doc.saveAs(str(OUT/(NAME+'.FCStd')))
manifest={'document':NAME,'freecad_version':App.Version(),'stl_exports':exports,'printed_parts':[o.Name for o in printparts],'reference_parts':[o.Name for o in refparts],'frame_parts':[o.Name for o in frameparts],'body_parts':[o.Name for o in bodyparts],'door_parts':[o.Name for o in body_result['doors']],'stanchion_parts':[o.Name for o in body_result['stanchions']],'end_parts':[o.Name for o in body_result['ends']],'floor_part':floor_insert.Name,'parameter_rows':rows,'scope':'OO OCA body: six drop doors, four removable posts, two integrated ends and timber floor on T04 running gear','physical_tested':False}
manifest['mesh_settings']={'linear_deflection_mm':0.012,'angular_deflection_rad':0.20,'relative':False}
(OUT/'build_manifest.json').write_text(json.dumps(manifest,indent=2))
print('OCA_T05_BUILD_COMPLETE '+str(OUT))
