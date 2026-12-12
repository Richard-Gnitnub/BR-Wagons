"""Build BR Ferry Van R01 using stock FreeCAD features.

Tested invocation is recorded after execution. Ordinary editing needs only
FreeCAD: there is no custom proxy, macro or external source dependency.
"""
import os,sys,math,json,time,hashlib,argparse
from pathlib import Path
for p in ('/usr/lib/freecad/lib','/usr/lib/freecad-python3/lib'):
    if Path(p).exists():sys.path.insert(0,p)
import FreeCAD as App
for sub in ('Ext','Mod/Part','Mod/MeshPart'):
    sys.path.append(str(Path(App.getResourceDir())/sub))
import Part,Mesh,MeshPart
from native import Builder,sheet,note,hide
from geometry import xz,yz,strip_xz,oval,hex_prism
V=App.Vector
ROOT=Path(__file__).resolve().parents[1]

ROWS=[
 ('Scale','76.2','JOB','OO; model units mm. Scale metadata; geometry uses converted dimensions below.'),
 ('FrameLength',12776/76.2,'PUBLISHED VJ002A','Outside headstock faces; geometric control, useful 165–170mm.'),
 ('BodyLength','=FrameLength','INFERRED','Outer end plane aligned to headstock faces. 12738mm drawing dimension is INSIDE, not exterior.'),
 ('InsideLengthPrototype',12738/76.2,'PUBLISHED INFORMATION','Informational original interior; thick model end walls deliberately reduce model interior.'),
 ('Wheelbase',8000/76.2,'PUBLISHED VJ002A','Axle centres. Original1/227=8001mm; later metric sheet adopted; edit103–107mm.'),
 ('OverallWidth',2667/76.2,'PUBLISHED ENVELOPE','Extreme width including projections; not an instruction to make the side panel this wide.'),
 ('BodyWidth',31.8,'INFERRED','Exterior plywood plane; schematic/photographic inference ±1mm OO. Edit31–32.2mm.'),
 ('RoofWidth',32.4,'INFERRED','Roof outer chord; family end photos and diagram proportions. Edit32–33mm.'),
 ('RoofCrown',3786/76.2,'PUBLISHED VJ002A','Rail to roof outer crown; original imperial height agrees within metric rounding.'),
 ('RoofRise',4.2,'INFERRED','Circular crown-to-eave rise; later sheet trace3.7–4.2mm; earlier sheet4.6–5.0mm.'),
 ('RoofEave','=RoofCrown-RoofRise','DERIVED','Outer circular segment clipping datum.'),
 ('RoofRadius','=(RoofWidth*RoofWidth/4+RoofRise*RoofRise)/(2*RoofRise)','DERIVED','Exact analytic circular roof radius, not display tessellation.'),
 ('RoofCentreZ','=RoofCrown-RoofRadius','DERIVED','Roof arc centre above rail.'),
 ('FloorHeight',1243/76.2,'PUBLISHED VJ002A','Top floor datum above rail.'),
 ('BufferHeight',1048/76.2,'PUBLISHED VJ002A','Buffer axis above rail; independent of wheel diameter.'),
 ('BufferSpacing',1740/76.2,'PUBLISHED VJ002A','Transverse centres.'),
 ('BufferProjection',620/76.2,'PUBLISHED VJ002A','Headstock face to buffer front; overall14016mm.'),
 ('BufferHeadWidth',610/76.2,'PUBLISHED VJ002A','Horizontal oval; original24in.'),
 ('BufferHeadHeight',356/76.2,'PUBLISHED VJ002A','Vertical oval; original14in.'),
 ('BufferFaceRadius',25.0,'INFERRED SURFACE','Slightly convex spherical contact face; radius not published. Editable20–40mm model.'),
 ('DoorOpening',4115/76.2,'PUBLISHED VJ002A','Later doorway adopted; original1/227/E468=3962mm conflict retained in records.'),
 ('DoorHeight',2019/76.2,'PUBLISHED VJ002A','Clear opening above floor.'),
 ('DoorOverlap',1.15,'INFERRED / MANUFACTURING','Overlap each side of opening; closed leaves only; no working door claim.'),
 ('Wall',1.0,'MANUFACTURING TRIAL','Resin structural panels, inward. Trial range0.9–1.2mm.'),
 ('RoofThickness',0.85,'MANUFACTURING TRIAL','Radial shell thickness; trial0.8–1.1mm.'),
 ('DoorThickness',0.65,'MANUFACTURING TRIAL','Backed resin leaf with perimeter rails; independent of main wall; thin-feature coupon required.'),
 ('FloorThickness',1.6,'MANUFACTURING TRIAL','Hidden FDM floor; edit1.4–1.9mm.'),
 ('JointClearance',0.15,'MANUFACTURING TRIAL','PER SIDE linear allowance, radial for round locator pins; edit0.10–0.25mm.'),
 ('DoorFaceGap',0.55,'MANUFACTURING TRIAL','Total plywood-to-leaf offset; clears0.50mm projecting body framing by0.05mm.'),
 ('RibWidth',0.65,'PHOTO / TRIAL','Supported side frame width; exact steel section unmeasured.'),
 ('RibRelief',0.50,'PHOTO / TRIAL','Outside panel relief; no claim of original steel thickness.'),
 ('FastenerDiameter',0.26,'MANUFACTURING TRIAL','Supported bolt/rivet head representation; exact fastener type/count unresolved.'),
 ('FastenerRelief',0.12,'MANUFACTURING TRIAL','Projection on structural rib; coupon provides alternatives.'),
 ('VentWidth',12.8,'PHOTO INFERENCE','Four closed covers each side. Target photo positions; reverse condition inferred.'),
 ('VentHeight',6.4,'PHOTO INFERENCE','Closed X-stiffened flaps; dimensions ±0.6mm OO.'),
 ('VentTopGap',1.1,'PHOTO INFERENCE','Below roof eave; header rail sits above.'),
 ('RailfreightBandBottom',35.665,'PHOTO INFERENCE','Observed-side red/grey boundary; ±0.6mm. Rendering/paint only.'),
 ('WheelDiameter',13.1,'HARDWARE CANDIDATE','1000mm prototype=13.1234mm OO. 13.1mm nominal model envelope; supplier/hardware not yet measured.'),
 ('AxleLength',26.0,'HARDWARE CANDIDATE','Nominal pinpoint tip-to-tip; selected bought part must be measured.'),
 ('AxleDiameter',2.0,'HARDWARE CANDIDATE','Shaft envelope; actual cone not specified.'),
 ('BackToBack',14.5,'TRIAL ENVELOPE','OO wheel envelope assumption, not a wheel standard certification.'),
 ('WheelWidth',2.5,'TRIAL ENVELOPE','Includes useful tread envelope; actual profile unmeasured.'),
 ('FlangeDepth',0.6,'TRIAL ENVELOPE','Radial allowance below tread; actual profile unmeasured.'),
 ('BearingMouthSpacing',22.0,'TRIAL INTERFACE','Distance between inward-facing bearing mouths; 26mm axle trial only.'),
 ('BearingDiameter',2.15,'TRIAL INTERFACE','Bearing body bore; supplier not confirmed. Coupon2.05/2.15/2.25mm.'),
 ('BearingDepth',2.8,'TRIAL INTERFACE','Blind seat length; effective pinpoint cone depth/endplay not established.'),
 ('BearingFlangeDia',3.2,'TRIAL INTERFACE','Flange recess nominal; confirm bought bearings.'),
 ('BearingFlangeDepth',0.4,'TRIAL INTERFACE','Flange depth; total axial, not radial.'),
 ('BearingBackWall',0.65,'MANUFACTURING','FDM material outside blind cup.'),
 ('MountX','=BodyLength/2-11 mm','DERIVED','Four M1.6 body/floor fixing stations.'),
 ('MountY',12.0,'MANUFACTURING','Four body/floor fixings transverse stations.'),
 ('ScrewClearance',1.8,'TRIAL HARDWARE','M1.6 through-hole nominal.'),
 ('ScrewPilot',1.25,'TRIAL HARDWARE','M1.6 hand-tap pilot in FDM; pilot is not a printed thread.'),
 ('NutAcrossFlats',3.2,'NOMINAL HARDWARE','M1.6 hex nut AF; pocket adds2xJointClearance.'),
 ('MagnetDiameter',3.0,'NOMINAL HARDWARE','Four3x1mm magnets for removable roof, two opposing pairs.'),
 ('MagnetThickness',1.0,'NOMINAL HARDWARE','Nominal axial thickness; recess adds0.10mm total depth.'),
 ('SolebarDepth',2.0,'PHOTO INFERENCE','Visible main channel below floor; revised from target photo, ±0.7mm including parallax/datum uncertainty.'),
 ('FerryEyeHeight',12.9,'PHOTO INFERENCE','Observed yellow eye centres12.83–12.97mm, uncertainty±0.7mm; opposite-side heights inferred.'),
 ('SolebarWeb',0.55,'MANUFACTURING','Resin web, supported0.3mm channel flanges.'),
 ('HeadstockThickness',1.2,'MANUFACTURING','Inboard thickening of end beam.'),
 ('SpringSpan',22.0,'FAMILY PHOTO INFERENCE','Original laminated leaf/double-link form; individual1986 suspension obscured.'),
 ('SpringSag',0.5,'FAMILY PHOTO INFERENCE','Smooth circular leaf camber approximation.'),
 ('SpringMidHeight',10.1,'FAMILY PHOTO INFERENCE','Top spring centre above rail, ±0.8mm.'),
 ('SpringLeafThickness',0.18,'MANUFACTURING','Seven supported leaf bands; exact leaf count unresolved.'),
 ('SpringLeafGap',0.07,'MANUFACTURING','Relief separation, not a validated printed gap.'),
 ('AirPipeDiameter',0.45,'METAL CANDIDATE','Formed brass wire; working air equipment supported byVJ002A, detailed route inferred.'),
 ('VacuumPipeDiameter',0.65,'METAL CANDIDATE','Formed brass wire; working vacuum equipment supported byVJ002A, not mere through pipe.'),
 ('WireDiameter',0.35,'METAL CANDIDATE','Handles/handrails; thin operating cables0.25mm.'),
 ('Explode','1','PRESENTATION','Only link placement offsets change; dimensionless0–1.5.'),
]

def main(output=None,native_only=False):
    global ROOT
    if output:ROOT=Path(output).resolve()
    for d in ('records','exports/resin','exports/fdm','exports/assembly','exports/3mf','views'): (ROOT/d).mkdir(parents=True,exist_ok=True)
    t=time.time();print('BUILD_START',flush=True)
    doc=App.newDocument('BR_Ferry_Van_R01')
    P=sheet(doc,'Parameters',ROWS,'Parameters | controls and evidence')
    history=doc.addObject('App::DocumentObjectGroup','Construction');history.Label='01 Native feature history'
    B=Builder(doc,history,P);parts=[];refs=[]
    def part(ident,obj,process,desc,off,provenance='new',basis='Ferry-specific geometry; VBA native authoring/assembly method only.',coupon=False):
        note(obj,'PartID',ident);note(obj,'Process',process);note(obj,'Provenance',provenance);note(obj,'Evidence',basis)
        obj.Label=ident+' | '+desc
        parts.append(dict(id=ident,object=obj,process=process,description=desc,explode=list(off),provenance=provenance,basis=basis,coupon=coupon))
        return obj
    def reference(ident,obj,desc):
        note(obj,'PartID',ident);note(obj,'Process','bought-reference');note(obj,'Evidence',desc)
        obj.Label=ident+' | REFERENCE only'
        refs.append(dict(id=ident,object=obj,description=desc,process='bought-reference',explode=[0,0,0]))
        return obj
    def cut(name,base,tools):return B.cut(name,base,B.fuse(name+'Tools',tools)) if tools else base
    def s_y(inner,depth,side):return inner if side>0 else '-('+B.expr(inner)+')-('+B.expr(depth)+')'
    def cy(name,r,dep,x,inner,z,side):return B.cyl(name,r,dep,x,str(side)+'*('+B.expr(inner)+')',z,(0,side,0))
    floorbot='$FloorHeight-$FloorThickness'
    bodytop='$RoofEave-$JointClearance'
    bodybits=[];bodyholes=[]
    print('BODY',flush=True)
    for side in [-1,1]:
        tag='L' if side<0 else 'R';outer='$BodyWidth/2';inner='$BodyWidth/2-$Wall'
        panel=B.box('SidePlywood'+tag,'$BodyLength','$Wall',bodytop+'-$FloorHeight','-$BodyLength/2',s_y(inner,'$Wall',side),'$FloorHeight')
        aperture=B.box('Doorway'+tag,'$DoorOpening','$Wall+2 mm','$DoorHeight+.01 mm','-$DoorOpening/2',s_y(inner+'-1 mm','$Wall+2 mm',side),'$FloorHeight-0.01 mm')
        bodybits.append(B.cut('SideWithOpening'+tag,panel,aperture))
        # Framing stations measured as proportions of the observed body span.
        stations=[-.497,-.432,-.350,-.282,-.207,.208,.282,.350,.432,.497]
        for i,f in enumerate(stations):
            xx=str(f)+'*$BodyLength'
            bodybits.append(B.box('SidePost'+tag+str(i),'$RibWidth','$RibRelief+0.04 mm',bodytop+'-$FloorHeight',xx+'-$RibWidth/2',s_y(outer+'-0.04 mm','$RibRelief+0.04 mm',side),'$FloorHeight'))
            # Sparse supported fixings represent observed fastening rows, not an asserted count.
            for j in range(9):
                zz='$FloorHeight+1.4 mm+'+str(j)+'*('+bodytop+'-$FloorHeight-2.8 mm)/8'
                bodybits.append(cy('PostFixing'+tag+str(i)+'_'+str(j),'$FastenerDiameter/2','$FastenerRelief+0.03 mm',xx,outer+'+$RibRelief-0.03 mm',zz,side))
        yout=str(side)+'*($BodyWidth/2+$RibRelief)'
        # Leaning braces are independently dimensioned native profiles.
        for j,(lo,hi) in enumerate([(-.491,-.433),(-.349,-.282),(-.205,-.166),(.166,.208),(.282,.350),(.432,.491)]):
            if lo<0:xa=str(lo)+'*$BodyLength';xb=str(hi)+'*$BodyLength'
            else:xa=str(hi)+'*$BodyLength';xb=str(lo)+'*$BodyLength'
            yy='$BodyWidth/2+$RibRelief' if side>0 else '-$BodyWidth/2+0.04 mm'
            bodybits.append(strip_xz(B,'Diagonal'+tag+str(j),xa,'$FloorHeight',xb,bodytop,'$RibWidth',yy,'$RibRelief+0.04 mm'))
        # Four closed pressed vent covers; right side layout inferred from construction.
        for j,f in enumerate([-.3924,-.245,.2400,.3978]):
            xx=str(f)+'*$BodyLength';z0=bodytop+'-$VentTopGap-$VentHeight'
            bodybits.append(B.box('VentPlate'+tag+str(j),'$VentWidth',.24,'$VentHeight',xx+'-$VentWidth/2',s_y(outer+'-.03 mm',.24,side),z0))
            for k,rx in enumerate([-1,1]):bodybits.append(B.box('VentEdgeV'+tag+str(j)+str(k),.35,.34,'$VentHeight',xx+'+'+str(rx)+'*$VentWidth/2-'+('0.35 mm' if rx>0 else '0 mm'),s_y(outer+'+.10 mm',.34,side),z0))
            for k,rz in enumerate([0,1]):bodybits.append(B.box('VentEdgeH'+tag+str(j)+str(k),'$VentWidth',.34,.35,xx+'-$VentWidth/2',s_y(outer+'+.10 mm',.34,side),z0+('+$VentHeight-.35 mm' if rz else '')))
            yy='$BodyWidth/2+.40 mm' if side>0 else '-$BodyWidth/2-.17 mm'
            for k in [-1,1]:
                bodybits.append(strip_xz(B,'VentX'+tag+str(j)+str(k),xx+'-'+str(k)+'*($VentWidth/2-.65 mm)',z0+'+.6 mm',xx+'+'+str(k)+'*($VentWidth/2-.65 mm)',z0+'+$VentHeight-.6 mm',.36,yy,.23))
            # Lower keeper pad; formed-wire fork is separate bought-reference geometry.
            bodybits.append(B.box('VentKeeper'+tag+str(j),.8,.4,1.6,xx+'-.4 mm',s_y(outer+'-.02 mm',.4,side),'$FloorHeight+6.0 mm'))
        # Sills, eaves and the sliding door runner, with discrete stops.
        bodybits.append(B.box('LowerSill'+tag,'$BodyLength',.55,.6,'-$BodyLength/2',s_y(outer+'-.05 mm',.55,side),'$FloorHeight'))
        bodybits.append(B.box('EavesRail'+tag,'$BodyLength',.50,.8,'-$BodyLength/2',s_y(outer+'-.04 mm',.50,side),bodytop+'-.8 mm'))
        runner_start='-$DoorOpening/2-1.5 mm';runner_len='$BodyLength/2+$DoorOpening/2-4 mm'
        bodybits.append(B.box('DoorRunnerWeb'+tag,runner_len,.65,.65,runner_start,s_y(outer+'-.04 mm',.65,side),'$FloorHeight+$DoorHeight+1.15 mm'))
        bodybits.append(B.box('DoorRunnerLip'+tag,runner_len,1.0,.25,runner_start,s_y(outer+'-.04 mm',1.0,side),'$FloorHeight+$DoorHeight+1.8 mm'))
        for k,xx in enumerate([runner_start,'$BodyLength/2-6 mm']):bodybits.append(B.box('RunnerStop'+tag+str(k),.75,1.05,1.1,xx,s_y(outer+'-.04 mm',1.05,side),'$FloorHeight+$DoorHeight+1.1 mm'))
        for k in [-1,1]:
            xx=str(k)+'*($DoorOpening/2+.6 mm)'
            bodyholes.append(cy('DoorLocatorSocket'+tag+str(k),'.4 mm+$JointClearance',.8,xx,outer+'-.7 mm','$FloorHeight+4 mm',side))
        # A label pocket and plate on the observed lower panels; reverse holders structurally inferred.
        xx='-.285*$BodyLength';zz='$FloorHeight+1.1 mm'
        label=B.box('LabelHolderBlank'+tag,4.0,.45,3.2,xx-'' if False else xx,s_y(outer+'-.03 mm',.45,side),zz)
        slot=B.box('LabelHolderRecess'+tag,3.4,.35,2.6,xx+'+.3 mm',s_y(outer+'+.15 mm',.35,side),zz+'+.3 mm')
        bodybits.append(B.cut('LabelHolder'+tag,label,slot))
    # End sheets follow the same true circular roof envelope; end steelwork is a family inference.
    for end in [-1,1]:
        tag='A' if end<0 else 'B';x0='-$BodyLength/2' if end<0 else '$BodyLength/2-$Wall'
        arc=B.cyl('EndArcEnvelope'+tag,'$RoofRadius-$RoofThickness-$JointClearance','$Wall',x0,0,'$RoofCentreZ',(1,0,0))
        clip=B.box('EndEnvelopeClip'+tag,'$Wall','$BodyWidth','$RoofCrown-$FloorHeight',x0,'-$BodyWidth/2','$FloorHeight')
        ep=B.common('EndPlywood'+tag,arc,clip);bodybits.append(ep)
        # The circle extends well below the floor; clipping makes a closed native panel.
        outx='-$BodyLength/2-.5 mm' if end<0 else '$BodyLength/2-.04 mm'
        for j,f in enumerate([-.46,-.16,.16,.46]):
            top='$RoofCentreZ+sqrt(($RoofRadius-$RoofThickness-$JointClearance)^2-('+str(f)+'*$BodyWidth)^2)'
            bodybits.append(B.box('EndPost'+tag+str(j),.54,.65,top+'-$FloorHeight',outx,str(f)+'*$BodyWidth-.325 mm','$FloorHeight'))
            for k in range(8):bodybits.append(B.cyl('EndBolt'+tag+str(j)+'_'+str(k),'$FastenerDiameter/2',.15,('-$BodyLength/2-.61 mm' if end<0 else '$BodyLength/2+.46 mm'),str(f)+'*$BodyWidth','$FloorHeight+1.3 mm+'+str(k)+'*3.5 mm',(1,0,0)))
        for j,zz in enumerate(['$FloorHeight+7.2 mm','$FloorHeight+20.0 mm']):bodybits.append(B.box('EndRail'+tag+str(j),.54,'$BodyWidth',.65,outx,'-$BodyWidth/2',zz))
        # Lamp bracket, independently present at opposite-hand corners; no invisible text invented.
        yy='-$BodyWidth/2+2 mm' if end<0 else '$BodyWidth/2-3 mm'
        bodybits.append(B.box('LampBase'+tag,.7,1.1,1.2,outx,yy,'$FloorHeight+15 mm'))
    # Internal nut feet and magnet bridges. Entire shell stays open at top/bottom.
    for ex in [-1,1]:
        xx=str(ex)+'*$MountX'
        for sy in [-1,1]:
            tag=str(ex)+str(sy);yy=str(sy)+'*$MountY'
            bodybits.append(B.box('NutFoot'+tag,5,6.0,3.4,xx+'-2.5 mm',yy+'-3 mm','$FloorHeight'))
            bodyholes.append(B.cyl('BodyBoltPassage'+tag,'$ScrewClearance/2',3.8,xx,yy,'$FloorHeight-.1 mm'))
            bodyholes.append(hex_prism(B,'NutTrap'+tag,xx,yy,'$FloorHeight+1.6 mm','$NutAcrossFlats+2*$JointClearance',2.0))
        xx=str(ex)+'*($BodyLength/2-8 mm)'
        bodybits.append(B.box('MagnetBridge'+str(ex),5,'$BodyWidth-1 mm',2,xx+'-2.5 mm','-$BodyWidth/2+.5 mm','$RoofEave-2.35 mm'))
        bodyholes.append(B.cyl('BodyMagnetSeat'+str(ex),'$MagnetDiameter/2+.1 mm','$MagnetThickness+.2 mm',xx,0,'$RoofEave-.35 mm-$MagnetThickness-.1 mm'))
    shell=cut('BodyShell',B.fuse('BodyBeforeSockets',bodybits),bodyholes)
    part('01_BodyShell',shell,'resin','open shell, end framing, vents, runners and nut feet',[0,0,23])
    # Curved roof: analytic concentric cylinder surfaces, six local seam strips.
    outer=B.cyl('RoofOuterCylinder','$RoofRadius','$BodyLength+1 mm','-$BodyLength/2-.5 mm',0,'$RoofCentreZ',(1,0,0))
    inner=B.cyl('RoofInnerCylinder','$RoofRadius-$RoofThickness','$BodyLength+3 mm','-$BodyLength/2-1.5 mm',0,'$RoofCentreZ',(1,0,0))
    blank=B.cut('RoofRadialShell',outer,inner)
    roofclip=B.box('RoofClip','$BodyLength+1 mm','$RoofWidth','$RoofRise+1 mm','-$BodyLength/2-.5 mm','-$RoofWidth/2','$RoofEave')
    roofs=[B.common('RoofSegment',blank,roofclip)];roofholes=[]
    for sy in [-1,1]:roofs.append(B.box('RoofLocatingLip'+str(sy),'$BodyLength-24 mm',.65,2.6,'-$BodyLength/2+12 mm',s_y('$BodyWidth/2-$Wall-$JointClearance-.65 mm',.65,sy),'$RoofEave-2 mm'))
    for ex in [-1,1]:
        xx=str(ex)+'*($BodyLength/2-8 mm)'
        roofs.append(B.cyl('RoofMagnetBoss'+str(ex),2.5,4.0,xx,0,'$RoofEave-.2 mm'))
        roofholes.append(B.cyl('RoofMagnetSeat'+str(ex),'$MagnetDiameter/2+.1 mm','$MagnetThickness+.1 mm',xx,0,'$RoofEave-.21 mm'))
    for i in range(1,8):
        xx='-$BodyLength/2+'+str(i)+'*$BodyLength/8-.06 mm'
        so=B.cyl('RoofSeamOuter'+str(i),'$RoofRadius+.04 mm',.12,xx,0,'$RoofCentreZ',(1,0,0))
        si=B.cyl('RoofSeamInner'+str(i),'$RoofRadius-.04 mm',.2,xx+'-.04 mm',0,'$RoofCentreZ',(1,0,0))
        roofs.append(B.common('RoofSeam'+str(i),B.cut('RoofSeamBand'+str(i),so,si),roofclip))
    roof=cut('Roof',B.fuse('RoofBeforeMagnetPockets',roofs),roofholes)
    part('02_Roof',roof,'resin','analytic shell with locating lips and magnet recesses',[0,0,50])
    # Closed single sliding leaf each side, with pins, seams and supported hardware seats.
    for side in [-1,1]:
        tag='L' if side<0 else 'R';di='$BodyWidth/2+$DoorFaceGap';dep='$DoorThickness';outer=di+'+$DoorThickness'
        z0='$FloorHeight-.05 mm';h='$DoorHeight+1.0 mm';length='$DoorOpening+2*$DoorOverlap'
        bits=[B.box('DoorPanel'+tag,length,dep,h,'-('+length+')/2',s_y(di,dep,side),z0)];tools=[]
        for i in [-1,1]:bits.append(B.box('DoorStile'+tag+str(i),.65,.22,h,str(i)+'*(('+length+')/2-.325 mm)-.325 mm',s_y(outer+'-.03 mm',.22,side),z0))
        for i in [0,1]:bits.append(B.box('DoorRail'+tag+str(i),length,.22,.6,'-('+length+')/2',s_y(outer+'-.03 mm',.22,side),z0+('+'+h+'-.6 mm' if i else '')))
        for i,f in enumerate([-.25,0,.25]):
            tools.append(B.box('DoorBoardJoint'+tag+str(i),.08,.12,h+'-.9 mm',str(f)+'*('+length+')-.04 mm',s_y(outer+'-.08 mm',.12,side),z0+'+.45 mm'))
        for i in [-1,1]:bits.append(cy('DoorLocatorPin'+tag+str(i),.4,'$DoorFaceGap+.70 mm',str(i)+'*($DoorOpening/2+.6 mm)','$BodyWidth/2-.65 mm','$FloorHeight+4 mm',side))
        # Operating latch on the leading left edge in each local side view; not a mirrored weathering pattern.
        xx='-$DoorOpening/2+2 mm' if side<0 else '$DoorOpening/2-4 mm'
        bits.append(B.box('DoorLatchHousing'+tag,4.3,.38,1.15,xx,s_y(outer+'-.03 mm',.38,side),'$FloorHeight+4.4 mm'))
        bits.append(B.box('DoorLatchKeeper'+tag,.7,.4,1.7,xx+'+3.9 mm',s_y(outer+'-.03 mm',.4,side),'$FloorHeight+4.1 mm'))
        # Handle holes accept formed wire; no fragile unsupported resin handles.
        for z in ['$FloorHeight+3.0 mm','$FloorHeight+14.2 mm']:
            bits.append(B.box('HandlePad'+tag+str(len(bits)),1.6,.25,1.2,xx+'-.9 mm',s_y(outer+'-.03 mm',.25,side),z))
        door=cut('DoorLeaf'+tag,B.fuse('DoorBeforeJoints'+tag,bits),tools)
        part('03_Door_'+tag,door,'resin','closed leaf and latch; formed-wire handles separate',[0,side*22,16])
    print('FLOOR_AND_UNDERFRAME',len(doc.Objects),flush=True)
    # Serviceable hidden floor; all suspension bearing blocks unbolt through this floor.
    floorbits=[B.box('FloorPlate','$FrameLength-2*$HeadstockThickness-2*$JointClearance','$BodyWidth-.6 mm','$FloorThickness','-$FrameLength/2+$HeadstockThickness+$JointClearance','-$BodyWidth/2+.3 mm',floorbot)];floorholes=[]
    for ex in [-1,1]:
        for sy in [-1,1]:
            tag=str(ex)+str(sy);xx=str(ex)+'*$MountX';yy=str(sy)+'*$MountY'
            floorholes.append(B.cyl('FloorBolt'+tag,'$ScrewClearance/2','$FloorThickness+.2 mm',xx,yy,floorbot+'-.1 mm'))
            floorholes.append(B.cyl('FloorCounterbore'+tag,1.7,.65,xx,yy,floorbot+'-.01 mm'))
    for k,(sx,sy) in enumerate([(-2.0,-2.0),(19.2,.9)]):
        floorholes.append(B.cyl('BrakePackRetainingPilot'+str(k),'$ScrewPilot/2','$FloorThickness+.2 mm',sx,sy,floorbot+'-.1 mm'))
    # Distinct long underframe, six crossmembers and a removable-equipment mounting spine.
    for i,f in enumerate([-.39,-.22,-.14,.14,.22,.39]):
        xx=str(f)+'*$FrameLength'
        floorbits.append(B.box('CrossmemberWeb'+str(i),.8,27.0,2.4,xx+'-.4 mm',-13.5,floorbot+'-2.35 mm'))
        floorbits.append(B.box('CrossmemberFlange'+str(i),1.8,27.0,.4,xx+'-.9 mm',-13.5,floorbot+'-2.35 mm'))
    # Open ballast recess on upper floor: measured ballast and final mass remain open.
    floorbits.append(B.box('BallastSide1',44,.8,3,-22,-8,'$FloorHeight-.02 mm'))
    floorbits.append(B.box('BallastSide2',44,.8,3,-22,7.2,'$FloorHeight-.02 mm'))
    for ex in [-1,1]:floorbits.append(B.box('BallastEnd'+str(ex),.8,16,3,str(ex)+'*22 mm-.4 mm',-8,'$FloorHeight-.02 mm'))
    for ax in [-1,1]:
        xx=str(ax)+'*$Wheelbase/2'
        for sy in [-1,1]:
            tag=('A' if ax<0 else 'B')+('L' if sy<0 else 'R')
            yy=str(sy)+'*($BearingMouthSpacing/2+$BearingDepth/2)'
            floorholes.append(B.cyl('BearingMountHole'+tag,1.0,'$FloorThickness+.2 mm',xx+'+3.5 mm',yy,floorbot+'-.1 mm'))
            inner='$BearingMouthSpacing/2';depth='$BearingDepth+$BearingBackWall';az='$WheelDiameter/2'
            # The full blind boss retains its back wall. A narrower upper neck
            # clears the separate truss during vertical wheelset withdrawal.
            raw=[cy('BearingBoss'+tag,2.25,depth,xx,inner,az,sy),B.box('BearingNeck'+tag,4.5,'$BearingDepth',floorbot+'-'+az,xx+'-2.25 mm',s_y(inner,'$BearingDepth',sy),az),B.box('BearingFixFoot'+tag,3,'$BearingDepth',4,xx+'+2 mm',s_y(inner,'$BearingDepth',sy),floorbot+'-4 mm')]
            holes=[cy('BearingCup'+tag,'$BearingDiameter/2','$BearingDepth+.02 mm',xx,inner+'-.01 mm',az,sy),cy('BearingFlangeSeat'+tag,'$BearingFlangeDia/2','$BearingFlangeDepth+.02 mm',xx,inner+'-.01 mm',az,sy),B.cyl('BearingFixPilot'+tag,'$ScrewPilot/2',3.9,xx+'+3.5 mm',yy,floorbot+'-3.8 mm')]
            carrier=cut('BearingCarrier'+tag,B.fuse('BearingCarrierBlank'+tag,raw),holes)
            part('14_Bearing_'+tag,carrier,'fdm','removable blind brass-bearing carrier',[ax*8,sy*17,-12],basis='New geometry; VBB/VBA independent bearing-block and screw-access method. Seats are provisional.')
    floor=cut('StructuralFloor',B.fuse('FloorBlankWithBearers',floorbits),floorholes)
    part('05_StructuralFloor',floor,'fdm','long floor with crossmembers and ballast pocket',[0,0,-20])
    # Independent straight solebars, deep triangulated truss and four ferry lugs each side.
    for sy in [-1,1]:
        tag='L' if sy<0 else 'R';inner='$BodyWidth/2-.7 mm';depth='$SolebarWeb';z0=floorbot+'-$SolebarDepth'
        x0='-$FrameLength/2+$HeadstockThickness+$JointClearance';length='$FrameLength-2*$HeadstockThickness-2*$JointClearance'
        bits=[B.box('SolebarWeb'+tag,length,depth,'$SolebarDepth',x0,s_y(inner,depth,sy),z0)]
        for z in [z0,floorbot+'-.3 mm']:bits.append(B.box('SolebarFlange'+tag+str(len(bits)),length,1.15,.30,x0,s_y('$BodyWidth/2-1.3 mm',1.15,sy),z))
        yy='$BodyWidth/2-1.32 mm' if sy>0 else '-$BodyWidth/2+1.92 mm'
        # Truss set in the side plane, not a stretched modern VBA solebar.
        tr=[('-.32*$FrameLength',z0+'+.15 mm'),('-16 mm','6.7 mm'),('16 mm','6.7 mm'),('.32*$FrameLength',z0+'+.15 mm')]
        for i,(a,b) in enumerate(zip(tr,tr[1:])):bits.append(strip_xz(B,'Truss'+tag+str(i),a[0],a[1],b[0],b[1],.85,yy,.6))
        for ex in [-1,1]:
            bits.append(B.box('TrussVertical'+tag+str(ex),.65,.60,z0+'-6.3 mm',str(ex)+'*16 mm-.325 mm',s_y('$BodyWidth/2-1.92 mm',.60,sy),6.7))
            bits.append(B.box('TrussCentreSeat'+tag+str(ex),.85,1.45,.3,str(ex)+'*16 mm-.425 mm',s_y('$BodyWidth/2-1.92 mm',1.45,sy),z0+'+.1 mm'))
            tx=str(ex)+'*.32*$FrameLength'
            bits.append(B.box('TrussEndSeat'+tag+str(ex),.45,1.45,.30,tx+'-.225 mm',s_y('$BodyWidth/2-1.92 mm',1.45,sy),z0+'+.1 mm'))
        pockets=[]
        for i,f in enumerate([-.4095,-.2111,.2101,.4085]):
            xx=str(f)+'*$FrameLength';zz='$FerryEyeHeight'
            lug=cy('FerryLugDisc'+tag+str(i),.85,.65,xx,inner,zz,sy)
            neck=B.box('FerryLugNeck'+tag+str(i),1.2,.65,floorbot+'-'+zz,xx+'-.6 mm',s_y(inner,.65,sy),zz)
            eye=cy('FerryLugBore'+tag+str(i),.37,.9,xx,inner+'-.1 mm',zz,sy)
            bits.append(B.cut('FerryLug'+tag+str(i),B.fuse('FerryLugBlank'+tag+str(i),[lug,neck]),eye))
            # The hole remains open after union with the channel web.
            pockets.append(cy('FerryEyeFinalBore'+tag+str(i),.37,1.6,xx,inner+'-.5 mm',zz,sy))
        # Native relieved pockets receive the separate cosmetic spring hangers;
        # they remove assembly clashes without transferring modern donor gear.
        for ax in [-1,1]:
            axle=str(ax)+'*$Wheelbase/2'
            for sx in [-1,1]:
                hx=axle+'+'+str(sx)+'*$SpringSpan/2'
                pockets.append(B.box('SpringHangerRelief'+tag+str(ax)+str(sx),'0.75 mm+2*$JointClearance',2.1,'3.5 mm+2*$JointClearance',hx+'-.375 mm-$JointClearance',s_y('$BearingMouthSpacing/2+$BearingDepth+$BearingBackWall+.28 mm',2.1,sy),'$SpringMidHeight+.35 mm-$JointClearance'))
            # With the shallower photo-based channel, the central suspension
            # web and centre clip already clear beneath it; no full-depth cut.
        part('06_Solebar_'+tag,cut('LongSolebar'+tag,B.fuse('SolebarBeforeReliefs'+tag,bits),pockets),'resin','straight channel, deep truss, ferry eyes and relieved suspension seats',[0,sy*20,-8])
    for ex in [-1,1]:
        tag='A' if ex<0 else 'B';x0='-$FrameLength/2' if ex<0 else '$FrameLength/2-$HeadstockThickness'
        raw=[B.box('HeadstockWeb'+tag,'$HeadstockThickness','$BodyWidth',3.6,x0,'-$BodyWidth/2',floorbot+'-3.6 mm')]
        for sy in [-1,1]:
            yy=str(sy)+'*$BufferSpacing/2'
            raw.append(B.box('BufferBacking'+tag+str(sy),'$HeadstockThickness',4.5,3.4,x0,yy+'-2.25 mm','$BufferHeight-1.7 mm'))
        stepy='-$BodyWidth/2+1.1 mm' if ex>0 else '$BodyWidth/2-4.5 mm'
        raw.append(B.box('EndStepSupport'+tag,1.0,1.0,2.5,x0,stepy,9.0))
        raw.append(B.box('EndStepTread'+tag,2.6,3.4,.45,x0+('-.9 mm' if ex<0 else '+.1 mm'),stepy,9.0))
        hs=B.fuse('HeadstockBlank'+tag,raw)
        holes=[B.box('CouplingSlot'+tag,'$HeadstockThickness+.4 mm',1.4,2.0,x0+'-.2 mm',-.7,'$BufferHeight-1 mm')]
        part('08_Headstock_'+tag,cut('Headstock'+tag,hs,holes),'resin','buffer beam with open screw-coupling slot',[ex*14,0,-9])
        for sy in [-1,1]:
            btag=tag+('L' if sy<0 else 'R');yy=str(sy)+'*$BufferSpacing/2';start=str(ex)+'*$FrameLength/2'
            bits=[B.box('BufferFlange'+btag,.55,4.1,3.3,('-$FrameLength/2-.55 mm' if ex<0 else '$FrameLength/2'),yy+'-2.05 mm','$BufferHeight-1.65 mm'),B.cyl('BufferBody'+btag,1.3,4.9,start,yy,'$BufferHeight',(ex,0,0)),B.cyl('BufferCollar'+btag,1.45,.6,start+'+'+str(ex)+'*4.1 mm',yy,'$BufferHeight',(ex,0,0)),B.cyl('BufferSpindle'+btag,.75,'$BufferProjection-4.5 mm',start+'+'+str(ex)+'*4.4 mm',yy,'$BufferHeight',(ex,0,0))]
            headstart=start+'+'+str(ex)+'*($BufferProjection-.55 mm)'
            # Blank extends beyond the sphere apex; exact tangency of two
            # clipping faces otherwise leaves a stray OCCT vertex at End A.
            flathead=oval(B,'OvalBufferHead'+btag,headstart,yy,'$BufferHeight','$BufferHeadWidth','$BufferHeadHeight',.70,ex)
            dome=B.add('Part::Sphere','BufferFaceSphere'+btag);B.ex(dome,'Radius','$BufferFaceRadius')
            for axis,value in zip('xyz',[start+'+'+str(ex)+'*($BufferProjection-$BufferFaceRadius)',yy,'$BufferHeight']):B.ex(dome,'Placement.Base.'+axis,value)
            bits.append(B.common('ConvexBufferHead'+btag,flathead,dome))
            for fy in [-1,1]:
                for fz in [-1,1]:bits.append(B.cyl('BufferBolt'+btag+str(fy)+str(fz),.16,.13,start+'+'+str(ex)+'*.52 mm',yy+'+'+str(fy)+'*1.55 mm','$BufferHeight+'+str(fz)+'*1.15 mm',(ex,0,0)))
            # Sequential stock booleans avoid a negative-end OCCT multi-fuse
            # failure at the spherical face/spindle intersection.
            bf=bits[0]
            for bi,operand in enumerate(bits[1:]):
                fused=B.add('Part::Fuse','SelfContainedBuffer'+btag if bi==len(bits)-2 else 'BufferUnion'+btag+str(bi))
                fused.Base=bf;fused.Tool=operand;fused.Refine=True;bf=fused
            part('24_Buffer_'+btag,bf,'resin','self-contained body and analytic oval head',[ex*25,sy*6,-6])
    print('SUSPENSION_AND_BRAKES',len(doc.Objects),flush=True)
    for ax in [-1,1]:
        xx=str(ax)+'*$Wheelbase/2';az='$WheelDiameter/2'
        for sy in [-1,1]:
            tag=('A' if ax<0 else 'B')+('L' if sy<0 else 'R');iy='$BearingMouthSpacing/2+$BearingDepth+$BearingBackWall+.18 mm'
            # A rear web joins the printed cosmetic suspension; bought carrier stays separate.
            bits=[B.box('SuspensionBack'+tag,4.8,.5,7.6,xx+'-2.4 mm',s_y(iy,.5,sy),az+'-1.8 mm')]
            bits.append(B.box('AxleboxSquare'+tag,3.8,1.1,3.8,xx+'-1.9 mm',s_y(iy+'+.2 mm',1.1,sy),az+'-1.9 mm'))
            bits.append(cy('AxleboxRollerCap'+tag,1.55,.5,xx,iy+'+1.15 mm',az,sy))
            # Seven true circular leaf bands, lengths shortened progressively.
            for k in range(7):
                length='$SpringSpan-'+str(k)+'*1.7 mm';rad='(($SpringSpan/2)^2+$SpringSag^2)/(2*$SpringSag)'
                zc='$SpringMidHeight+('+rad+')-'+str(k)+'*($SpringLeafThickness+$SpringLeafGap)'
                co=cy('LeafOuter'+tag+str(k),rad,1.05,xx,iy+'+.30 mm',zc,sy)
                ci=cy('LeafInner'+tag+str(k),'('+rad+')-$SpringLeafThickness',1.3,xx,iy+'+.20 mm',zc,sy)
                clip=B.box('LeafWindow'+tag+str(k),length,1.5,1.8,xx+'-('+length+')/2',s_y(iy+'+.1 mm',1.5,sy),'$SpringMidHeight-'+str(k)+'*($SpringLeafThickness+$SpringLeafGap)-.05 mm')
                bits.append(B.common('Leaf'+tag+str(k),B.cut('LeafBand'+tag+str(k),co,ci),clip))
            # Centre band bonds the leaves and axlebox, pair of short double-link hangers.
            bits.append(B.box('SpringCentreClip'+tag,1.2,1.55,3.3,xx+'-.6 mm',s_y(iy+'+.1 mm',1.55,sy),az+'+1.3 mm'))
            for ex in [-1,1]:
                sx=xx+'+'+str(ex)+'*$SpringSpan/2'
                bits.append(B.box('SpringHanger'+tag+str(ex),.75,1.3,3.5,sx+'-.375 mm',s_y(iy+'+.25 mm',1.3,sy),'$SpringMidHeight+.35 mm'))
                # Connecting rear support reaches central web, remaining behind the visible pack.
                bits.append(B.box('HangerBackBridge'+tag+str(ex),'$SpringSpan/2+.3 mm',.35,.65,xx+('-$SpringSpan/2' if ex<0 else ''),s_y(iy,.35,sy),'$SpringMidHeight+1.2 mm'))
                bits.append(cy('HangerPin'+tag+str(ex),.35,.4,sx,iy+'+1.35 mm','$SpringMidHeight+.7 mm',sy))
            part('10_Suspension_'+tag,B.fuse('Suspension'+tag,bits),'resin','original leaf form and roller-box cosmetic unit',[ax*6,sy*28,-6],basis='New ferry-specific geometry from diagram roller-bearing designation and family photographs. B787148 suspension hidden; original form inferred, Bruninghaus NOT established.')
        # Four shoes around each axle, supported by an independent yoke. Fixed cosmetic brakes.
        bits=[];shoeX=7.25;shoeZ=5.8
        for sx in [-1,1]:
            xxshoe=xx+'+'+str(sx)+'*7.65 mm'
            bits.append(B.box('BrakeYoke'+str(ax)+str(sx),.65,22.0,.65,xxshoe+'-.325 mm',-11,10.1))
            for sy in [-1,1]:
                yy=str(sy)+'*8.5 mm'
                bits.append(B.box('BrakeShoe'+str(ax)+str(sx)+str(sy),.7,1.8,3.2,xxshoe+'-.35 mm',yy+'-.9 mm',4.8))
                bits.append(B.box('BrakeHanger'+str(ax)+str(sx)+str(sy),.5,.65,5.6,xxshoe+'-.25 mm',yy+'-.325 mm',5.0))
        bits.append(B.box('BrakeLongTie'+str(ax),15.95,.55,.55,xx+'-7.975 mm',-.275,10.15))
        bits.append(B.box('BrakeMountStem'+str(ax),2,2.2,floorbot+'-10.3 mm',xx+'-1 mm',-1.1,10.3))
        part('18_TreadBrakes_'+('A' if ax<0 else 'B'),B.fuse('TreadBrakeAssembly'+str(ax),bits),'resin','removable stationary tread shoes and yokes',[ax*4,0,-16])
    # Dual braking equipment retained as the applicable design describes; positions are inference.
    air=[B.cyl('AirReservoir',2.25,12,-19,-5,10.4,(1,0,0)),B.cyl('AirReservoirCap1',2.32,.35,-19,-5,10.4,(1,0,0)),B.cyl('AirReservoirCap2',2.32,.35,-7.35,-5,10.4,(1,0,0)),B.cyl('AirBrakeCylinder',1.8,5.7,-9,4.8,10.5,(1,0,0)),B.cyl('AirPistonRod',.32,4.0,-3.3,4.8,10.5,(1,0,0)),B.box('DistributorBody',3,2.8,2.4,-17,2.8,10.0),B.box('AirPackBackplate',22,13,.55,-21,-7,floorbot+'-.6 mm')]
    for x,y in [(-17,-5),(-9,-5),(-7,4.8),(-15.5,4.2)]:air.append(B.box('AirPackBracket'+str(len(air)),.6,1.0,3.2,x,y-.5,11.2))
    airhole=B.cyl('AirPackRetainingClearance','$ScrewClearance/2',1.0,-2,-2,floorbot+'-.75 mm')
    part('20_AirBrakePack',B.cut('AirBrakePack',B.fuse('AirBrakePackBlank',air),airhole),'resin','air cylinder, reservoir and distributor on screw-retained service plate',[0,-5,-23],basis='Working air brake specifiedVJ002A. Individual positions and cylinder sizes inferred; no exact brake GA obtained. OneM1.6 screw retains plate in hidden FDM pilot.')
    vac=[B.cyl('VacuumCylinder',3.6,4.3,15,5.2,7.9),B.cyl('VacuumCylinderLip',3.85,.4,15,5.2,8.15),B.cyl('VacuumCylinderTop',3.8,.4,15,5.2,11.9),B.cyl('VacuumPiston',.35,2.3,15,5.2,6.0),B.box('VacuumPackPlate',12,11,.55,9,-.3,floorbot+'-.6 mm')]
    for sx in [-1,1]:vac.append(B.box('VacuumBracket'+str(sx),.7,1.0,3.2,15+sx*2.8,4.7,11.2))
    vachole=B.cyl('VacuumPackRetainingClearance','$ScrewClearance/2',1.0,19.2,.9,floorbot+'-.75 mm')
    part('21_VacuumBrakePack',B.cut('VacuumBrakePack',B.fuse('VacuumBrakePackBlank',vac),vachole),'resin','vacuum cylinder on screw-retained service plate',[0,6,-27],basis='Working vacuum brake specifiedVJ002A with10t brake force; hidden equipment layout inferred. Not a through-pipe-only model. OneM1.6 screw retains plate in FDM pilot.')
    for sy in [-1,1]:
        tag='L' if sy<0 else 'R';yy=17.2 if sy>0 else -16.7
        # Independent positions reflect the standard opposing lever arrangement; target pose unseen.
        sign=1 if sy<0 else -1
        lever=strip_xz(B,'HandbrakeLever'+tag,str(sign)+'*6 mm',9.7,str(sign)+'*39 mm',7.4,.7,yy,.5)
        # Create a mounting cheek and guide connected to the lever, not free solids.
        bits=[lever,B.box('HandbrakePivotMount'+tag,1.1,.55,4.2,str(sign)+'*6 mm-.55 mm',yy-.5,9.3)]
        bits.append(B.box('HandbrakeGuide'+tag,.7,.65,5.0,str(sign)+'*38 mm-.35 mm',yy-.55,7.5))
        for k,x in enumerate([str(sign)+'*6 mm',str(sign)+'*38 mm']):
            bits.append(B.box('HandbrakeMountArm'+tag+str(k),1.1,'17.2 mm-($BodyWidth/2-.15 mm)',.75,x+'-.55 mm',s_y('$BodyWidth/2-.15 mm','17.2 mm-($BodyWidth/2-.15 mm)',sy),11.8))
        part('22_Handbrake_'+tag,B.fuse('Handbrake'+tag,bits),'resin','lever with keeper; fine brass replacement optional',[0,sy*29,-10],basis='Family-photo mechanism; chosen-wagon lever position/shape partly obscured. Independent side controls, no asserted mirrored weathering.')
    print('REFERENCE_ENVELOPES_AND_COUPONS',flush=True)
    # Bought-component reference envelopes are excluded from manufacturing exports.
    for ax in [-1,1]:
        xx=str(ax)+'*$Wheelbase/2';az='$WheelDiameter/2';bits=[B.cyl('Axle'+str(ax),'$AxleDiameter/2','$AxleLength',xx,'-$AxleLength/2',az,(0,1,0))]
        for sy in [-1,1]:
            y0='$BackToBack/2' if sy>0 else '-$BackToBack/2-$WheelWidth'
            bits.append(B.cyl('Wheel'+str(ax)+str(sy),'$WheelDiameter/2','$WheelWidth',xx,y0,az,(0,1,0)))
            fy='$BackToBack/2' if sy>0 else '-$BackToBack/2-.5 mm'
            bits.append(B.cyl('WheelFlange'+str(ax)+str(sy),'$WheelDiameter/2+$FlangeDepth',.5,xx,fy,az,(0,1,0)))
        reference('REF_Wheelset_'+('A' if ax<0 else 'B'),B.fuse('WheelsetEnvelope'+str(ax),bits),'13.1mm wheel/26mm axle/14.5mm back-to-back approximate bought-wheel envelope; not printable wheels.')
    # Pipes are represented as distinct native cylinders; no unsupported resin piping exported.
    for name,yy,diam in [('Air',-4.0,'$AirPipeDiameter'),('Vacuum',4.0,'$VacuumPipeDiameter')]:
        reference('REF_'+name+'Pipe',B.cyl(name+'TrainPipe',diam+'/2','$FrameLength-5 mm','-$FrameLength/2+2.5 mm',yy,8.0,(1,0,0)),'Formed metal wire route inferred beneath the frame; active system supported by design sheet, exact valves/branches unrecorded.')
    for ex in [-1,1]:
        tag='A' if ex<0 else 'B';xx=str(ex)+'*($FrameLength/2+2 mm)'
        # Native thin oval rings as visual placeholders for bought screw couplings.
        out=oval(B,'CouplingOuter'+tag,xx,0,'$BufferHeight-1 mm',2.7,4.2,.45,ex)
        ins=oval(B,'CouplingInner'+tag,xx+'-'+str(ex)+'*.1 mm',0,'$BufferHeight-1 mm',1.8,3.2,.65,ex)
        reference('REF_Coupling_'+tag,B.cut('CouplingEnvelope'+tag,out,ins),'Bought international/U-type screw coupling; nominal slot only. Detailed screw/link geometry and retention depend on purchased part.')
    def wire(name,p,q,diam):
        a=V(*[B.val(x) for x in p]);b=V(*[B.val(x) for x in q]);delta=b-a
        return B.cyl(name,diam/2,delta.Length,*p,(delta.x,delta.y,delta.z))
    def wirepack(name,items,description):
        obj=B.add('Part::Compound',name);obj.Links=items
        return reference(name,obj,description)
    for sy in [-1,1]:
        tag='L' if sy<0 else 'R';wires=[];wy=str(sy)+'*($BodyWidth/2+.60 mm)'
        for j,f in enumerate([-.3924,-.245,.2400,.3978]):
            cx=str(f)+'*$BodyLength';pivot='$FloorHeight+8.5 mm';top=bodytop+'-$VentTopGap-$VentHeight-.25 mm'
            for sx in [-1,1]:wires.append(wire('VentControlFork'+tag+str(j)+str(sx),(cx,wy,pivot),(cx+'+'+str(sx)+'*($VentWidth/2-1 mm)',wy,top),.25))
            wires.append(wire('VentControlStem'+tag+str(j),(cx,wy,'$FloorHeight+5.4 mm'),(cx,wy,pivot),.35))
        # Main long grip and the short upper/lower pull handles, one physical side at a time.
        hx='-$DoorOpening/2+.5 mm' if sy<0 else '$DoorOpening/2-.5 mm';hy=str(sy)+'*17.25 mm'
        for i,(z1,z2) in enumerate([('$FloorHeight+3 mm','$FloorHeight+14.2 mm'),('$FloorHeight+1.5 mm','$FloorHeight+3.1 mm'),('$FloorHeight+15 mm','$FloorHeight+16.6 mm')]):
            wires.append(wire('DoorGrip'+tag+str(i),(hx,hy,z1),(hx,hy,z2),.35))
            for k,z in enumerate([z1,z2]):wires.append(wire('DoorGripFoot'+tag+str(i)+str(k),(hx,str(sy)+'*16.75 mm',z),(hx,hy,z),.35))
        wirepack('REF_Handles_'+tag,wires,'Formed0.25/0.35mm wire references. SideL from photographed mechanisms; SideR construction inferred. No unsupported resin rods in part exports. Cut/bend/fit physically NOT RUN.')
    for ex in [-1,1]:
        tag='A' if ex<0 else 'B';x=str(ex)+'*($FrameLength/2+.8 mm)';y='-$BodyWidth/2+1 mm' if ex>0 else '$BodyWidth/2-1 mm'
        wires=[wire('EndHandrail'+tag,(x,y,'$FloorHeight+1 mm'),(x,y,'$FloorHeight+13 mm'),.35)]
        for k,z in enumerate(['$FloorHeight+1 mm','$FloorHeight+13 mm']):wires.append(wire('EndHandrailFoot'+tag+str(k),(str(ex)+'*$FrameLength/2',y,z),(x,y,z),.35))
        # Separate brake hoses, positions inferred. Flexible bought material recommended.
        for j,(yy,dia) in enumerate([(-4.0,.45),(4.0,.65)]):
            p=(str(ex)+'*($FrameLength/2+.2 mm)',yy,'$BufferHeight-.8 mm');q=(str(ex)+'*($FrameLength/2+2.6 mm)',yy,7.4);r=(str(ex)+'*($FrameLength/2+3.5 mm)',yy,7.0)
            wires.extend([wire('HoseUpper'+tag+str(j),p,q,dia),wire('HoseTip'+tag+str(j),q,r,dia)])
        wirepack('REF_EndFittings_'+tag,wires,'End handhold and distinct air/vacuum flexible-hose references. Arrangement inferred from family evidence, not a measured B787148 opposite-end view.')
    # Actual roof/body section coupons derive directly from the delivered components.
    samplebox=B.box('RoofCouponSlice',7,38,15,'$BodyLength/2-33 mm',-19,'$RoofEave-5 mm')
    part('91_RoofFit_Male',B.common('RoofFitMale',roof,samplebox),'resin','actual roof slice with locating lips',[0,0,0],coupon=True)
    # Twin side wall samples joined by a trial base so one physical coupon exports as one solid.
    bsample=B.common('BodyFitSides',shell,samplebox)
    bridge=B.box('RoofFitCouponBridge',7,32,.7,'$BodyLength/2-33 mm',-16,'$RoofEave-5 mm')
    part('92_RoofFit_Female',B.fuse('BodyRoofFitCoupon',[bsample,bridge]),'resin','actual body-wall section on trial bridge',[0,0,0],coupon=True)
    couponbits=[B.box('DetailCouponBase',32,18,1,0,0,0)]
    for i,dia in enumerate([.20,.26,.32,.40]):
        for j,h in enumerate([.10,.15,.20]):couponbits.append(B.cyl('DetailDot'+str(i)+str(j),dia/2,h,3+i*6,3+j*3,1.0))
        couponbits.append(B.box('DetailRib'+str(i),dia,9,.25,2+i*6,8,1))
    # Explicit per-side joint coupon at0.10/0.15/0.20, open accessible mortises.
    for i,c in enumerate([.10,.15,.20]):
        block=B.box('JointBlock'+str(i),5,5,3,3+i*9,1,1)
        slot=B.box('JointSlot'+str(i),2+2*c,3+2*c,3.2,4.5+i*9-c,2-c,1.2)
        couponbits.append(B.cut('JointFemale'+str(i),block,slot))
    part('90_DetailCoupon',B.fuse('DetailCoupon',couponbits),'resin','fastener/rib/slot trial; per-side0.10,0.15,0.20mm',[0,0,0],coupon=True)
    fb=[B.box('BearingCouponBase',30,12,1.5,0,0,0)];fh=[]
    for i,dia in enumerate([2.05,2.15,2.25]):
        fb.append(B.box('BearingCouponBlock'+str(i),6,6,6,2+9*i,3,1.5))
        fh.append(B.cyl('BearingCouponBore'+str(i),dia/2,2.8,5+9*i,2.99,4.3,(0,1,0)))
    part('93_BearingCoupon',cut('BearingCoupon',B.fuse('BearingCouponBlank',fb),fh),'fdm','actual-diameter blind-bearing trial, before ordering final seats',[0,0,0],coupon=True)
    doc.recompute();print('RECOMPUTED',len(doc.Objects),flush=True)
    defs=doc.addObject('App::DocumentObjectGroup','ComponentDefinitions');defs.Label='02 Printable components'
    assembled=doc.addObject('App::DocumentObjectGroup','Assembled');assembled.Label='03 Assembled linked arrangement'
    exploded=doc.addObject('App::DocumentObjectGroup','Exploded');exploded.Label='04 Exploded linked arrangement'
    bought=doc.addObject('App::DocumentObjectGroup','BoughtReferences');bought.Label='05 Bought hardware envelopes DO NOT PRINT'
    coupons=doc.addObject('App::DocumentObjectGroup','TrialCoupons');coupons.Label='06 Actual fit and detail coupons'
    for c in parts+refs:
        ob=c['object'];(bought if c in refs else coupons if c.get('coupon') else defs).addObject(ob)
        if c.get('coupon'):continue
        for group,pre,offset in [(assembled,'A_',[0,0,0]),(exploded,'E_',c['explode'])]:
            q=doc.addObject('App::Link',pre+c['id']);q.setLink(ob);q.LinkTransform=True;group.addObject(q)
            for axis,val in zip('xyz',offset):q.setExpression('LinkPlacement.Base.'+axis,str(val)+' mm * Parameters.Explode')
            hide(q)
    info=doc.addObject('App::DocumentObjectGroup','ReadMe');info.Label='00 Read first'
    for k,v in {
      'Subject':'BR B787148, VJX, photographed Willesden SW Sidings28June1986 in Railfreight red/grey. Revenue classification visible; actual traffic/loading duty on that day not established.',
      'Prototype':'Diagram1/227, lot3472, Ashford1963 supported batch. Applicable VJ002A inferred from lot/E468 lineage. UIC2140.200/2380.200 sequence is an inference, not a proven individual renumbering record.',
      'Standard':'BR3D Modelling Reference Pack R01 core + Fine-Detail Railway Models. Resin/FDM brief overrides the old printer default.',
      'Coordinates':'mm; X longitudinal, Y transverse, Z above rail. X0 vehicle centre, railZ0. Photo sideL=negativeY. EndA=negativeX, endB=positiveX.',
      'Editing':'Parameters yellow values; native Part/Sketcher/Spreadsheet only. Scale is information, converted dimensions drive geometry. Explode changes link placements only. See parameter inventory for ranges.',
      'Manufacture':'Formlabs Form Studio1 target200x125x235mm; Alpha Model ResinV1 50micrometres trial only. X1C PLA 0.4mm nozzle0.12mm layers trial for hidden floor/bearings. Materials/hardware/physical fits not confirmed.',
      'Equipment':'VJ002A supports active air AND vacuum brakes plus hand lever. Locations and routes inferred where hidden. Original leaf suspension inferred; no selected-wagon Bruninghaus proof. Independent visible feature inventory records limits.',
      'PrintStatus':'Geometry-only STL/3MF exports, not supported or sliced PreForm jobs. Printing, washing, curing, transfers, assembly fit and running NOT RUN.',
      'Reuse':'All ferry component geometry NEW; VBB/VBA native feature, independent carriers, linked presentations and verification methods reused. No donor files changed.',
    }.items():note(info,k,v)
    doc.recompute()
    doc.saveAs(str(ROOT/'BR_Ferry_Van_R01.FCStd'))
    manifest={'project':'BR Ferry Van R01','prototype':'B787148 VJX 1986-06-28','runtime':App.Version(),'occ':Part.OCC_VERSION,'parts':[],'references':[],'rows':ROWS,'build_seconds':0}
    errors=[]
    for c in parts+refs:
        sh=c['object'].Shape
        if sh.isNull() or not sh.Vertexes:
            item={k:v for k,v in c.items() if k!='object'}|{'object_name':c['object'].Name,'valid':False,'solids':0,'volume_mm3':0,'bbox':None}
            errors.append(item);print('NULL_PART',c['id'],c['object'].getStatusString(),flush=True)
            (manifest['references'] if c in refs else manifest['parts']).append(item);continue
        bb=sh.optimalBoundingBox(False,False)
        item={k:v for k,v in c.items() if k!='object'}|{'object_name':c['object'].Name,'valid':sh.isValid(),'solids':len(sh.Solids),'volume_mm3':sh.Volume,'bbox':[bb.XMin,bb.YMin,bb.ZMin,bb.XMax,bb.YMax,bb.ZMax]}
        if sh.isNull() or not sh.isValid() or (c in parts and len(sh.Solids)!=1):errors.append(item)
        (manifest['references'] if c in refs else manifest['parts']).append(item)
    for ob in doc.Objects:
        if 'Invalid' in ob.State or 'Error' in ob.State:errors.append({'object':ob.Name,'state':list(ob.State),'status':ob.getStatusString()})
    manifest['build_seconds']=time.time()-t
    (ROOT/'records/build_manifest.json').write_text(json.dumps(manifest,indent=2))
    (ROOT/'records/build_errors.json').write_text(json.dumps(errors,indent=2))
    doc.saveAs(str(ROOT/'BR_Ferry_Van_R01.FCStd'))
    print('SAVED',len(parts),'parts',len(refs),'references','errors',len(errors),'sec',time.time()-t,flush=True)
    if errors:
        print(json.dumps(errors,indent=2),flush=True);return 2
    if not native_only:
        from export_ferry import export_document
        export_document(doc,ROOT)
    return 0

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output-dir');p.add_argument('--native-only',action='store_true');args=p.parse_args()
    rc=main(args.output_dir,args.native_only);sys.stdout.flush();sys.stderr.flush();os._exit(rc)
