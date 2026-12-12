"""OTA Ex-VDA R01: native, proxy-free model. Run with FreeCAD's Python.

This is a disclosed reconstruction of the undated photographed T200945,
Mossend / Tom Smith condition, not a certified 1988-89 release.
All shapes are made by stock Part and Sketcher features and expressions.
The original VDA modules are retained unchanged in source/donor_vda.
"""
import os,sys,json,math,time,hashlib,re
os.environ.setdefault('UCX_VFS_ENABLE','n')
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path[:0]=['/usr/lib/freecad/lib','/usr/lib/freecad-python3/lib','/usr/share/freecad/Mod',str(HERE/'donor_vda')]
import FreeCAD as App, Part, Mesh, MeshPart
from native import Builder, sheet, note, hide
import build_vda, vda_chassis, vda_body
V=App.Vector
ROOT=HERE.parent

class OtaBuilder(Builder):
    """Authoring convenience: all expressions supplied here describe mm.

    Explicitly normalise referenced length quantities to mm, evaluate the
    numeric relation, then restore the mm unit. The saved expressions are
    ordinary FreeCAD expressions; this class is not stored as a Python proxy.
    """
    def expr(self,value):
        if not isinstance(value,str):return str(value)+' mm'
        numeric=re.sub(r'\$([A-Za-z][A-Za-z0-9_]*)',lambda m:'('+self.p.Name+'.'+m.group(1)+' / 1 mm)',value)
        return '('+numeric+') * 1 mm'

def ota_rows():
    rows=[
      ('InsideLength','=FrameLength-53 mm/76.2','BR OT002A issue 1 / DERIVED','Prototype10157mm inner spacing at10210mm frame; model skins thicken OUTWARDS.'),
      ('InsideWidth',2366/76.2,'BR OT002A issue 1','Clear distance between inner faces of side stanchions, not van end width.'),
      ('OverallWidth',2692/76.2,'BR OT002A issue 1','Maximum nominal width; new pocket outer faces follow this datum.'),
      ('DeckThickness',0.65,'MANUFACTURING TRIAL','Resin deck above reduced FDM core; keeps published floor height. 0.55-0.75 mm.'),
      ('DeckGap',0.15,'MANUFACTURING TRIAL','PER SIDE at end/rail seats; centre seam is TOTAL 0.15 mm.'),
      ('DeckGroove',0.10,'MANUFACTURING TRIAL','Shallow board joints; inferred retained timber floor pattern.'),
      ('DeckBoardPitch',2.65,'INFERRED','Transverse floor boards, nominal 202 mm full-size; not a surveyed board schedule.'),
      ('EndPanelThickness',0.70,'MANUFACTURING TRIAL','Resin end panel gauge; outward thickening preserves 10157 mm inner spacing.'),
      ('EndCrown',3700/76.2,'VD001A + PHOTO INFERENCE','Retained end edge about3700mm above rail, ±100mm; distinct from3745mm original roof crown.'),
      ('EndRise',450/76.2,'VDA PROFILE / PHOTO','Circular approximation to traced retained end rise450±100mm, roof skin absent.'),
      ('EndRadius','=(BodyWidth*BodyWidth/4+EndRise*EndRise)/(2*EndRise)','DERIVED','Analytic end crown radius, not a faceted outline.'),
      ('EndCentreZ','=EndCrown-EndRadius','DERIVED','Analytic arc centre.'),
      ('EndRibProjection',0.75,'PHOTO / MANUFACTURING','Exterior T-rib depth, independent of panel thickness.'),
      ('EndIntermediateA',0.0,'PHOTO INTERPRETATION','One visible intermediate rib on observed End A; far-edge occlusion makes the full count uncertain.'),
      ('EndIntermediateB1','=-6.3 mm','TYPE INFERENCE','Unseen End B first intermediate rib; retained two-rib VDA drawing arrangement, independently editable.'),
      ('EndIntermediateB2',6.3,'TYPE INFERENCE','Unseen End B second intermediate rib; no claim that both were photographed.'),
      ('EndJointX',63.2,'MANUFACTURING','Hidden end-foot screw centre; ±63.2 mm from wagon centre.'),
      ('EndJointY',10.5,'MANUFACTURING','End-foot fixing centres ±10.5 mm across wagon.'),
      ('EndJointClearance',0.15,'MANUFACTURING TRIAL','PER SIDE around end locating toes; holes separately specified.'),
      ('EndFixPilot',1.25,'MANUFACTURING TRIAL','M1.6 pilot into end resin foot; hand tap after cure, coupon required.'),
      ('EndFixThrough',1.80,'MANUFACTURING TRIAL','M1.6 clearance DIAMETER in chassis.'),
      ('CarrierHeadDiameter',3.20,'MANUFACTURING TRIAL','DIAMETER at90degree countersink mouth for max3.0mm M1.6 head; measured hardware fit NOT RUN.'),
      ('CarrierHeadDepth',0.65,'DERIVED TRIAL','90degree seat depth from3.20mm mouth to1.90mm throat;0.20mm core remains below seat.'),
      ('CarrierDeckRelief',0.15,'MANUFACTURING TRIAL','Local underside relief depth above flush screw, diameter3.50mm; leaves0.50mm deck,0.40below joints.'),
      ('StanchionHeight',27.6,'PHOTO INFERENCE','Above deck to tip, excluding lifting eye; approximate ±2.6 mm, not a drawing dimension.'),
      ('StanchionSection',1.80,'PHOTO / MANUFACTURING','Along-X width of parallel-sided post; section type/gauge unresolved.'),
      ('StanchionDepth',1.30,'PHOTO / MANUFACTURING','Across-Y depth; reinforced rectangular section is a modelling approximation.'),
      ('StanchionY','=InsideWidth/2+StanchionDepth/2','DERIVED','Centres give published2366mm nominal clear width.'),
      ('StanchionFootDepth',2.1,'MANUFACTURING TRIAL','Replaceable model spigot engagement, not proof of prototype removability.'),
      ('StanchionWire',0.60,'HARDWARE PROPOSAL','Bought brass rod reinforcement; drives bore with declared diametral allowance. Not confirmed stocked.'),
      ('StanchionWireDiametralClearance',0.10,'MANUFACTURING TRIAL','TOTAL DIAMETRAL allowance;0.05mm radial at baseline.'),
      ('StanchionWireBore','=StanchionWire+StanchionWireDiametralClearance','DERIVED TRIAL','DIAMETER,0.70mm at0.60rod+0.10diametral clearance.'),
      ('PocketClearance',0.15,'MANUFACTURING TRIAL','PER SIDE between square post/spigot and pocket. Trial range0.10-0.20.'),
      ('PocketLength',2.8,'PHOTO / MANUFACTURING','Along wagon; external pocket body, local size inferred.'),
      ('PocketWidth','=OverallWidth-2*StanchionY','DERIVED','Across wagon, places outer face at published overall width.'),
      ('PocketHeight',2.65,'PHOTO / MANUFACTURING','From floor−0.55 to floor+2.10; inference not works dimension.'),
      ('ReelDiameter',1.30,'PHOTO / INFERENCE','Strap reel drum diameter, approximately ±0.25 mm.'),
      ('ReelWidth',1.80,'PHOTO / INFERENCE','Reel across exposed fascia; restraint route is interpreted from loaded photo.'),
      ('ReelPin',0.32,'MANUFACTURING TRIAL','Supported axle/ratchet-pin detail.'),
      ('DetailRelief',0.15,'MANUFACTURING TRIAL','Supported fine fixing/weld relief, not measured prototype gauge.'),
      ('NumberPanelX','=-32.2 mm','PHOTO INFERENCE','Near-side number-panel centre; approximate photographic placement only.'),
      ('NumberPanelLength',16.0,'PHOTO INFERENCE','Near-side painted panel width, matched to supported vector artwork.'),
      ('NumberPanelHeight',1.80,'PHOTO INFERENCE','Local deeper fascia/panel face, provisional photographic reconstruction.'),
      ('LoadHeight',17.31,'OPTION ONLY','Representative four-layer log-envelope height above deck; live layer spacing, not an exact duplicate of photo.'),
      ('LoadGap',0.65,'MANUFACTURING','PER SIDE clearance to stanchions for removable lightweight load.'),
    ]
    # Eight distinct near-side positions are photo based. Far side is separately
    # controllable, with an expressly inferred eight-station working baseline.
    positions=[-59.5,-42.1,-23.4,-6.1,12.0,27.8,45.2,61.1]
    for side in ['L','R']:
        for i,x in enumerate(positions,1):
            rows.append(('StanchionX'+side+str(i),'='+str(x)+' mm' if x<0 else x,'PHOTO TRACE' if side=='L' else 'INFERRED FAR SIDE',
                         'Independent station; no uniform-pitch constraint. Right side is not verified by the loaded photograph.'))
    for i,x in enumerate([-53.2,-45.9,-16.2,-9.4,18.3,24.4,51.0,57.8],1):
        rows.append(('ReelXL'+str(i),'='+str(x)+' mm' if x<0 else x,'PHOTO TRACE','Near-side restraint station, ±1.2mm inference. No unseen far-side reel copied.'))
    return rows

def parameters():
    needed=set(re.findall(r'\$([A-Za-z][A-Za-z0-9_]*)',(HERE/'donor_vda/vda_chassis.py').read_text()))
    needed|={'Scale','Explode','FrameLength','BodyWidth','Wheelbase','FloorHeight','FloorThickness','BufferProjection','AxleLength'}
    needed|={r[0] for r in vda_chassis.parameter_rows()}
    needed.discard('Scale')
    allrows=build_vda.CORE_ROWS+vda_body.parameter_rows()+vda_chassis.parameter_rows()
    result=[];seen=set()
    for row in allrows:
        if row[0] in needed and row[0] not in seen:
            seen.add(row[0]);result.append(row)
    for row in ota_rows():
        if row[0] not in seen:result.append(row);seen.add(row[0])
    # The observed near-side lever is cranked over the axle bay. These controls
    # remain independent; the right-hand counterpart is an inference.
    for i,row in enumerate(result):
        if row[0].startswith('Handbrake'):
            hand_values={'HandbrakePivotL':'=-12.4 mm','HandbrakeGuideL':22.5,'HandbrakeLengthL':39.4}
            result[i]=(row[0],hand_values.get(row[0],row[1]),
                'PHOTO TRACE' if row[0].endswith('L') else 'UNOBSERVED TYPE INFERENCE',
                'T200945 near-side trace: pivot−12.4, guide22.5, grip27mm; approximate±1.5mm. Pivot is interpreted.'
                if row[0].endswith('L') else 'Independent unobserved VDA-type counterpart; not mirrored from the shifted photographed-side lever. Exact OTA arrangement unresolved.')
        if row[0]=='BodyMountClearance':
            result[i]=(row[0],row[1],'LEGACY CONSTRUCTION ONLY','Retained obsolete VDA through-hole construction; excluded from final floor. Does not drive a final OTA component.')
    return result

def part(parts,id,obj,process,description,explode=(0,0,0),**flags):
    parts.append(dict(id=id,object=obj,process=process,description=description,explode=list(explode),**flags))
    note(obj,'PartID',id);note(obj,'Manufacture',process)
    return obj

def modify_chassis(B,parts):
    d=B.d
    # Preserve all running-gear support datums. Only top 0.65 mm becomes resin.
    B.ex(d.FloorBlank,'Height','$FloorThickness-$DeckThickness')
    # Follow the observed-face reconstruction at End A. Its far-edge occlusion
    # is a stated uncertainty; End B independently retains the drawing type.
    lands=d.HeadstockProtectedLandsA
    lands.Shapes=[o for o in lands.Shapes if 'PostFlange' not in o.Name and 'PostWeb' not in o.Name]
    for label,width,height,z in [('Flange','$EndPostWidth','$FloorHeight-$HeadstockBottom-$HeadstockPostFoot+0.1','$HeadstockBottom+$HeadstockPostFoot'),
                                 ('Web','$HeadstockPostWebWidth','$HeadstockPostFoot+0.2','$HeadstockBottom-0.1')]:
        new=B.box('OTA_HeadstockACentral'+label,'$HeadstockFaceRecess+0.1',width,height,
                  '-$FrameLength/2-0.1','$EndIntermediateA-('+width+')/2',z)
        lands.Shapes=list(lands.Shapes)+[new]
    for side,alias in [('L','EndIntermediateB1'),('R','EndIntermediateB2')]:
        B.ex(d.getObject('HeadstockProtectedBPostFlange'+side),'Placement.Base.y','$'+alias+'-$EndPostWidth/2')
        B.ex(d.getObject('HeadstockProtectedBPostWeb'+side),'Placement.Base.y','$'+alias+'-$HeadstockPostWebWidth/2')
    tools=d.FloorAndPipeSeatsTools
    tools.Shapes=[o for o in tools.Shapes if not o.Name.startswith(('BodyMountFloorThrough','BodyMountHeadCounterbore'))]
    holes=[]
    for ax in (-1,1):
        for side in (-1,1):
            tag=('A' if ax<0 else 'B')+('L' if side<0 else 'R')
            cx=str(ax)+'*$Wheelbase/2+$BearingMountOffset'
            cy=str(side)+'*($BearingMouthSpacing/2+($BearingDepth+$BearingBackWall)/2)'
            cone=B.add('Part::Cone','OTA_CarrierHeadCountersink'+tag)
            for key,value in [('Radius1','$BearingMountClearance/2'),('Radius2','$CarrierHeadDiameter/2'),
                ('Height','$CarrierHeadDepth'),('Placement.Base.x',cx),('Placement.Base.y',cy),
                ('Placement.Base.z','$FloorHeight-$DeckThickness-$CarrierHeadDepth')]:B.ex(cone,key,value)
            holes.append(cone)
    for end in (-1,1):
        for side in (-1,1):
            tag=('A' if end<0 else 'B')+('L' if side<0 else 'R')
            holes.append(B.cyl('OTA_EndFootFloorHole'+tag,'$EndFixThrough/2','$FloorThickness+0.3',
                str(end)+'*$EndJointX',str(side)+'*$EndJointY','$FloorHeight-$FloorThickness-0.1'))
            holes.append(B.cyl('OTA_EndFootHeadRelief'+tag,1.65,0.50,
                str(end)+'*$EndJointX',str(side)+'*$EndJointY','$FloorHeight-$FloorThickness-0.05'))
    tools.Shapes=list(tools.Shapes)+holes
    # Low transverse stiffeners are integrated into the new structural floor;
    # these are model engineering provisions. No fitted ballast is claimed.
    ribs=[]
    for i,x in enumerate([-59,-31,0,31,59]):
        ribs.append(B.box('OTA_FrameCrossmember'+str(i),1.2,26,1.25,x-.6,-13,'$FloorHeight-$FloorThickness-1.2'))
    floor=next(c for c in parts if c['id']=='Structural_Floor')
    ribbed=B.fuse('OTA_StructuralFloorWithRibs',[floor['object']]+ribs)
    pipe_clearance=B.cyl('OTA_CrossmemberAirPipeClearance','$AirPipeDiameter/2+0.1',
        '$FrameLength+4','-$FrameLength/2-2',4.5,'$FloorHeight-$FloorThickness-0.5',(1,0,0))
    floor['object']=B.cut('OTA_StructuralFloor',ribbed,pipe_clearance)
    floor['description']='modified VDA floor, five underside stiffeners and end-foot screw access'
    floor['reuse']='modified'
    note(floor['object'],'DesignScope','Original floor underside preserved. Open-deck overlay replaces upper0.65mm; added model stiffeners are engineering inference, not a surveyed conversion crossmember schedule.')
    # Clear resin deck above headstocks. End panel seats remain at outer edge.
    decktool=B.box('OTA_DeckHeadstockClearance','$InsideLength+2*$DeckGap','$BodyWidth+1',
        '$DeckThickness+0.1','-$InsideLength/2-$DeckGap','-$BodyWidth/2-0.5','$FloorHeight-$DeckThickness')
    for c in parts:
        if c['id'].startswith('Headstock_'):
            c['object']=B.cut('OTA_'+c['object'].Name,c['object'],decktool)
            c['reuse']='modified';c['description']='VDA headstock with open-deck rebate; original buffer and coupling datums retained'
        if c['id'].startswith('Disc_Brakes_'):
            c['object']=B.cut('OTA_'+c['object'].Name,c['object'],pipe_clearance)
            c['reuse']='modified';c['description']='VDA cosmetic disc pack with native0.10mm radial air-wire clearance through upper mount'
            note(c['object'],'ConversionInterface','Only the upper hidden mounting bridge is relieved for the proposed air-wire route. Visible lower disc/caliper method remains VDA-derived and historically inferred; no native or mesh repair is used.')
        if not c.get('reuse'):c['reuse']='reused unchanged'
        if c.get('reference'):c['reuse']='modified metadata; same proposed envelope'
        note(c['object'],'OTACompatibility','OT002A issue1 matches VD001A frame/wheelbase/buffers/long-link/air-disc type. Local donor cosmetic details remain inferred for T200945; geometry reuse does not establish individual prototype fitting history.')
        if c['id'].startswith('Bearing_Block_'):
            note(c['object'],'ServiceAccess','Lift removable resin deck panel, undo carrier screw, remove corresponding brake pack, then withdraw bearing block and wheelset. Actual bought bearing, screw, endplay and physical assembly NOT RUN.')
        if c['id']=='Handbrake_L':
            c['reuse']='modified';c['description']='T200945 photographed-side cranked lever at traced pivot and guide stations'
            note(c['object'],'PhotoEstimate','T200945 image: pivot nearu1048, guide1378–1395, grip1425–1430.1D calibrated trace gives model−12.4/22.5/27mm; ±1.5mm inferred position, pivot less distinct. Local lever gauge and detailed rack remain modelling inferences; original210283 pose is not used.')
        if c['id']=='Handbrake_R':
            c['description']='unobserved VDA-type opposite-side handbrake working assumption'
            note(c['object'],'PhotoEstimate','Selected OTA opposite side is obscured. This independently controlled VDA-type component remains an unverified working assumption; it does not copy the shifted photographed-side pose or establish dated OTA equipment.')
    return parts

def ends(B,parts):
    for end in (-1,1):
        tag='A' if end<0 else 'B'
        inner=str(end)+'*$InsideLength/2'
        xskin=inner if end>0 else '('+inner+')-$EndPanelThickness'
        outer='('+inner+')+'+str(end)+'*$EndPanelThickness'
        blank=B.box('OTA_EndSkinBlank'+tag,'$EndPanelThickness','$BodyWidth','$EndCrown-$FloorHeight',
             xskin,'-$BodyWidth/2','$FloorHeight')
        cap=B.cyl('OTA_EndArcLimit'+tag,'$EndRadius',5,
             '('+inner+')-2.5',0,'$EndCentreZ',(1,0,0))
        panel=B.common('OTA_EndPanelCurved'+tag,blank,cap)
        bits=[panel]
        # Retained external vertical T posts and two transverse members.
        rib_positions=(['-$BodyWidth/2+0.45','$EndIntermediateA','$BodyWidth/2-0.45'] if end<0 else
                       ['-$BodyWidth/2+0.45','$EndIntermediateB1','$EndIntermediateB2','$BodyWidth/2-0.45'])
        for j,y in enumerate(rib_positions):
            corner=j in (0,len(rib_positions)-1)
            x=outer+'-0.03' if end>0 else outer+'-$EndRibProjection'
            web=B.box('OTA_EndVerticalWeb'+tag+str(j),'$EndRibProjection+0.03',0.35,
                  '$EndCrown-$FloorHeight',x,'('+y+')-0.175','$FloorHeight')
            flange=B.box('OTA_EndVerticalFlange'+tag+str(j),0.25,1.0 if corner else 1.25,
                  '$EndCrown-$FloorHeight-1.0',outer+'+$EndRibProjection-0.25' if end>0 else outer+'-$EndRibProjection',
                  '('+y+')-'+('0.50' if corner else '0.625'),'$FloorHeight')
            bits.extend([B.common('OTA_EndWebTrim'+tag+str(j),web,cap),B.common('OTA_EndFlangeTrim'+tag+str(j),flange,cap)])
        for j,z in enumerate([10.9,24.3]):
            bits.append(B.box('OTA_EndRailWeb'+tag+str(j),'$EndRibProjection*0.7+0.04','$BodyWidth-1.0',0.25,
                outer+'-0.03' if end>0 else outer+'-$EndRibProjection*0.7','-$BodyWidth/2+0.5','$FloorHeight+'+str(z)))
            bits.append(B.box('OTA_EndRailFlange'+tag+str(j),0.25,'$BodyWidth-1.0',0.65,
                outer+'+$EndRibProjection*0.7-0.25' if end>0 else outer+'-$EndRibProjection*0.7',
                '-$BodyWidth/2+0.5','$FloorHeight+'+str(z)+'-0.20'))
        # Curved, exposed roof-removal lip; analytic ring, not a retained roof.
        xo=outer+'-0.04' if end>0 else outer+'-0.38'
        a=B.cyl('OTA_EndCappingOuter'+tag,'$EndRadius+0.04',0.42,xo,0,'$EndCentreZ',(1,0,0))
        b=B.cyl('OTA_EndCappingInner'+tag,'$EndRadius-0.38',0.62,'('+xo+')-0.10',0,'$EndCentreZ',(1,0,0))
        ring=B.cut('OTA_EndCappingRing'+tag,a,b)
        clip=B.box('OTA_EndCappingClip'+tag,1.0,'$BodyWidth',10,'('+xo+')-0.2','-$BodyWidth/2','$EndCrown-$EndRise-0.5')
        bits.append(B.common('OTA_ExposedRoofRemovalLip'+tag,ring,clip))
        # Thin interior backing seams and selected supported fixings are
        # conservative modelling inferences; no mirrored damage or lettering.
        for j,z in enumerate([8.5,17.5,26.5]):
            bits.append(B.box('OTA_InnerPanelSeam'+tag+str(j),0.12,'$BodyWidth-1.4',0.12,
                inner+'-0.09' if end>0 else inner+'-0.03','-$BodyWidth/2+0.7','$FloorHeight+'+str(z)))
        for j,y in enumerate(rib_positions):
            for k,z in enumerate([2.0,10.8,20.0,26.0]):
                bits.append(B.cyl('OTA_EndSupportedFixing'+tag+str(j)+str(k),0.14,'$DetailRelief',
                    outer+'+'+str(end)+'*0.72',y,'$FloorHeight+'+str(z),(end,0,0)))
        # Independent mechanical feet, below the visible deck in rebated slots.
        feet=[];holes=[]
        for side in (-1,1):
            y=str(side)+'*$EndJointY';xx='$EndJointX-2.1' if end>0 else '-$InsideLength/2'
            ln='$InsideLength/2-$EndJointX+2.1'
            feet.append(B.box('OTA_EndLocatorFoot'+tag+str(side),ln,4.0,1.40,xx,'('+y+')-2.0','$FloorHeight-$DeckThickness+0.02'))
            holes.append(B.cyl('OTA_EndFixPilot'+tag+str(side),'$EndFixPilot/2',1.60,
                str(end)+'*$EndJointX',y,'$FloorHeight-$DeckThickness-0.05'))
            # Vertical bridge ties hidden toe into panel at original datum.
            feet.append(B.box('OTA_EndFootBridge'+tag+str(side),0.45,4.0,1.5,
                inner+'-0.30' if end>0 else inner+'-0.15','('+y+')-2.0','$FloorHeight-$DeckThickness+0.02'))
        raw=B.fuse('OTA_EndAssemblyBlank'+tag,bits+feet)
        final=B.cut('OTA_RetainedEnd'+tag,raw,B.fuse('OTA_EndJointTools'+tag,holes))
        note(final,'Evidence','Observed End A has one unambiguous visible intermediate rib, two transverse rails and roof-removal edge. One-centre-rib reconstruction assumes visible outer posts are corners; adjacent-wagon occlusion makes full count uncertain. End B independently retains two drawing-type intermediate ribs as inference. Inner seams and exact fixing count unverified. No borrowed OCA end or damage pattern.')
        note(final,'ThicknessAdjustment','Inside end faces follow10157/76.2mm spacing.0.70mm resin panel is thickened outward; overall end extent exceeds thin-sheet prototype. End feet are model assembly provisions and leave two small interior toe lands visible.')
        part(parts,'Retained_End_'+tag,final,'resin','new separable retained VDA end with exposed inner face and bolted feet',(end*25,0,12),reuse='modified from VDA end construction')

def deck_and_sides(B,parts):
    # Two removable deck pieces expose bearing screws. Flat top remains at Z1199/76.2.
    floorz='$FloorHeight-$DeckThickness'
    for end in (-1,1):
        tag='A' if end<0 else 'B'
        xx='-$InsideLength/2+$DeckGap' if end<0 else '$DeckGap/2'
        length='$InsideLength/2-1.5*$DeckGap'
        base=B.box('OTA_DeckBlank'+tag,length,'$InsideWidth-2*$DeckGap','$DeckThickness',xx,
            '-$InsideWidth/2+$DeckGap',floorz)
        cutters=[]
        # Every groove position remains driven by pitch, but fixed topology:
        # bounded edits only; number of boards is documented, not dynamically added.
        for i in range(1,25):
            gx=('(-1)*' if end<0 else '')+'('+str(i)+'*$DeckBoardPitch)'
            cutters.append(B.box('OTA_DeckBoardJoint'+tag+str(i),0.12,'$InsideWidth+1','$DeckGroove+0.02',
                '('+gx+')-0.06','-$InsideWidth/2-0.5','$FloorHeight-$DeckGroove'))
        for side in (-1,1):
            fy=str(side)+'*$EndJointY'
            fx='$EndJointX-2.1-$EndJointClearance' if end>0 else '-$InsideLength/2-$EndJointClearance'
            cutters.append(B.box('OTA_DeckEndToeNotch'+tag+str(side),'$InsideLength/2-$EndJointX+2.1+2*$EndJointClearance',
                '4+2*$EndJointClearance','$DeckThickness+2',fx,'('+fy+')-2-$EndJointClearance',floorz+'-0.1'))
            side_tag='L' if side<0 else 'R'
            for i in range(1,9):
                px='$StanchionX'+side_tag+str(i);py=str(side)+'*$StanchionY'
                cutters.append(B.box('OTA_DeckPocketNotch'+tag+side_tag+str(i),
                    '$PocketLength+2*$DeckGap','$PocketWidth+2*$DeckGap','$DeckThickness+0.3',
                    px+'-$PocketLength/2-$DeckGap',py+'-$PocketWidth/2-$DeckGap',floorz+'-0.1'))
            for ax in (-1,1):
                cx=str(ax)+'*$Wheelbase/2+$BearingMountOffset'
                cy=str(side)+'*($BearingMouthSpacing/2+($BearingDepth+$BearingBackWall)/2)'
                cutters.append(B.cyl('OTA_DeckCarrierHeadRelief'+tag+side_tag+str(ax).replace('-','M'),1.75,
                    '$CarrierDeckRelief+0.10',cx,cy,floorz+'-0.10'))
        deck=B.cut('OTA_VisibleDeck'+tag,base,B.fuse('OTA_DeckCutTools'+tag,cutters))
        note(deck,'Evidence','Retained timber floor is family evidence. Transverse board pitch, joints and absence of specific repairs are conservative inferences: loaded source photograph obscures deck. Panels remove for maintenance; no fictitious damage is mirrored.')
        part(parts,'Deck_Panel_'+tag,deck,'resin','removable exposed deck with restrained board joints',(end*10,0,30),reuse='new')
    for side in (-1,1):
        tag='L' if side<0 else 'R';center=str(side)+'*$StanchionY'
        # Blue fascia sits outside deck panel and above the retained floor core.
        inner='$InsideWidth/2' if side>0 else '-$OverallWidth/2'
        railw='($OverallWidth-$InsideWidth)/2'
        rail=B.box('OTA_FasciaBlank'+tag,'$InsideLength',railw,1.05,'-$InsideLength/2',inner,'$FloorHeight-$DeckThickness')
        bits=[rail];holes=[]
        for i in range(1,9):
            x='$StanchionX'+tag+str(i)
            pocket=B.box('OTA_PocketBlank'+tag+str(i),'$PocketLength','$PocketWidth','$PocketHeight',
                x+'-$PocketLength/2',center+'-$PocketWidth/2','$FloorHeight-0.55')
            bits.append(pocket)
            holes.append(B.box('OTA_PocketSocket'+tag+str(i),'$StanchionSection+2*$PocketClearance',
                '$StanchionDepth+2*$PocketClearance','$StanchionFootDepth+0.25',
                x+'-$StanchionSection/2-$PocketClearance',center+'-$StanchionDepth/2-$PocketClearance',
                '$FloorHeight+$PocketHeight-0.55-$StanchionFootDepth'))
            # Supported base gusset, visible in loaded photo; local size estimated.
            gusset=B.poly('OTA_PocketGussetProfile'+tag+str(i),[(0,0),(2.2,0),(2.2,4.6)])
            gusset.Placement=App.Placement(V(),App.Rotation(V(1,0,0),90))
            B.ex(gusset,'Placement.Base.x',x+'-$PocketLength/2-2.1')
            B.ex(gusset,'Placement.Base.y',center+('+$PocketWidth/2' if side>0 else '-$PocketWidth/2+0.3'))
            B.ex(gusset,'Placement.Base.z','$FloorHeight+0.02')
            bits.append(B.extrude('OTA_PocketGusset'+tag+str(i),gusset,(0,-1,0),0.30))
        if side<0:
            bits.append(B.box('OTA_NearSideNumberPanel','$NumberPanelLength',0.18,'$NumberPanelHeight',
                '$NumberPanelX-$NumberPanelLength/2','-$OverallWidth/2',
                '$FloorHeight+0.40-$NumberPanelHeight/2'))
            for i in range(1,9):
                rx='$ReelXL'+str(i)
                holes.append(B.box('OTA_SeparateReelSeatL'+str(i),2.75,1.85,2.2,
                    rx+'-1.375','-$OverallWidth/2-0.10','$FloorHeight-0.75'))
        fascia=B.cut('OTA_SocketRail'+tag,B.fuse('OTA_FasciaAndPockets'+tag,bits),B.fuse('OTA_SocketCutters'+tag,holes))
        note(fascia,'Evidence','Eight near-side installed stanchions counted independently of two end corner posts in T200945 photo. No vacant near-side pockets securely resolved. Far-side eight-position arrangement inferred separately. OT002A diagram shows ten; discrepancy remains historical uncertainty.')
        part(parts,'Socket_Rail_'+tag,fascia,'resin','new blue deck-edge rail with eight individual stanchion sockets',(0,side*20,8),reuse='new')

def stanchions(B,parts):
    for side in (-1,1):
        tag='L' if side<0 else 'R'
        for i in range(1,9):
            ident=tag+str(i);x='$StanchionX'+ident;y=str(side)+'*$StanchionY'
            z0='$FloorHeight+$PocketHeight-0.55-$StanchionFootDepth+0.10'
            solid=B.box('OTA_StanchionBlank'+ident,'$StanchionSection','$StanchionDepth',
                '$FloorHeight+$StanchionHeight-('+z0+')',x+'-$StanchionSection/2',y+'-$StanchionDepth/2',z0)
            bore=B.cyl('OTA_StanchionReinforcementBore'+ident,'$StanchionWireBore/2',
                '$FloorHeight+$StanchionHeight-('+z0+')+0.20',x,y,z0+'-0.02')
            post=B.cut('OTA_StanchionDrilled'+ident,solid,bore)
            # Rounded lifting eye, independent of section; actual method is
            # supported by early removable type, exact hole section provisional.
            outer=B.cyl('OTA_StanchionEyeOuter'+ident,0.48,0.38,x,y+'-0.19','$FloorHeight+$StanchionHeight-0.06',(0,1,0))
            inner=B.cyl('OTA_StanchionEyeHole'+ident,0.25,0.58,x,y+'-0.29','$FloorHeight+$StanchionHeight-0.06',(0,1,0))
            eye=B.cut('OTA_StanchionLiftingEye'+ident,outer,inner)
            post=B.fuse('OTA_ReplaceableStanchion'+ident,[post,eye])
            note(post,'Construction','Parallel-sided early-type post, not later tapered Exte. Rectangular closed-section approximation; actual open/closed section unresolved.0.60mm brass rod into0.70mm DIAMETER through bore proposed; nominal0.30mm minimum side wall. Tip vents through lifting-eye opening for washing; full-height washing/curing trial NOT RUN. Model replaceability does not independently prove prototype retention mechanism.')
            note(post,'Evidence','Near-side member exists in source photograph; height/section inferred. Far-side geometry and lifting-eye local form remain inference. No weathering/damage is mirrored.')
            part(parts,'Stanchion_'+ident,post,'resin','replaceable parallel stanchion with brass reinforcement bore',(0,side*9,35+i*.7),reuse='new')

def restraint(B,parts):
    # Eight observed near-side reels in four pairs. Far-side equipment is not
    # mirrored to complete an unseen view; its installation remains open.
    fractions=[(-1,a,b,f) for a,b in [(1,2),(3,4),(5,6),(7,8)] for f in [.36,.76]]
    for side in (-1,):
        tag='L' if side<0 else 'R'
        for i,(_,a,b,f) in enumerate(fractions,1):
            x='$ReelXL'+str(i)
            cy=str(side)+'*($OverallWidth/2-$ReelDiameter/2-0.18)'
            z='$FloorHeight+0.35'
            pp=[B.box('OTA_ReelMount'+tag+str(i),2.55,1.70,0.65,'('+x+')-1.275',
                  '$OverallWidth/2-1.75' if side>0 else '-$OverallWidth/2+0.05','$FloorHeight-0.12'),
                B.cyl('OTA_ReelDrum'+tag+str(i),'$ReelDiameter/2','$ReelWidth','('+x+')-$ReelWidth/2',cy,z,(1,0,0))]
            for s in (-1,1):
                pp.append(B.cyl('OTA_ReelCheek'+tag+str(i)+str(s),'$ReelDiameter/2+0.18',0.22,
                    '('+x+')+'+str(s)+'*($ReelWidth/2)',cy,z,(1,0,0)))
            pp.append(B.cyl('OTA_ReelAxlePin'+tag+str(i),'$ReelPin/2','$ReelWidth+0.50',
                '('+x+')-$ReelWidth/2-0.25',cy,z,(1,0,0)))
            pp.append(B.box('OTA_ReelRatchetPawl'+tag+str(i),0.45,0.45,0.60,
                '('+x+')-$ReelWidth/2-0.13',cy+'-0.22',z+'+0.02'))
            ob=B.fuse('OTA_StrapReel'+tag+str(i),pp)
            note(ob,'Evidence','Visible ratchet/reel arrangement interpreted from T200945 photograph; local tooth/pawl geometry and far-side arrangement inferred. Loose nylon straps should be thin tape/foil; not rigid struts or structural support.')
            part(parts,'Strap_Reel_'+tag+str(i),ob,'resin','separate supported strap reel, cheeks and ratchet pawl',(0,side*27,9),reuse='new')
    # No unobserved side number or logo is mirrored into geometry.
    for end in (-1,1):
        tag='A' if end<0 else 'B';x=str(end)+'*($InsideLength/2+$EndPanelThickness+$EndRibProjection)'
        y='-$BodyWidth/2+0.55' if end<0 else '$BodyWidth/2-1.15'
        bits=[B.box('OTA_LampBackplate'+tag,0.25,0.60,1.85,x if end>0 else x+'-0.25',y,'$FloorHeight+1.25'),
              B.box('OTA_LampShelf'+tag,0.65,0.65,0.25,x if end>0 else x+'-0.65',y,'$FloorHeight+2.0'),
              B.box('OTA_LampTongue'+tag,0.25,0.42,1.25,x+'+0.40' if end>0 else x+'-0.65',y+'+0.11','$FloorHeight+2.0')]
        raw=B.fuse('OTA_EndLampBracketBlank'+tag,bits)
        retained=next(c['object'] for c in parts if c['id']=='Retained_End_'+tag)
        o=B.cut('OTA_EndLampBracket'+tag,raw,retained)
        note(o,'Evidence','One near-end corner bracket apparent in source; far-end handedness is an independent inference. Removable resin fitting, wire substitute possible.')
        part(parts,'Lamp_Bracket_'+tag,o,'resin','separate lamp iron and mounting plate',(end*30,0,4),reuse='new')
    # Compact distributor fitted as labelled underframe engineering inference.
    raw=B.box('OTA_DistributorBody',3.1,2.1,2.0,18,2.2,10.6)
    tab=B.box('OTA_DistributorBracket',1.1,2.1,1.7,19,2.2,12.5)
    distributor=B.fuse('OTA_DistributorBlank',[raw,tab])
    floor=next(c['object'] for c in parts if c['id']=='Structural_Floor')
    seated=B.cut('OTA_DistributorFloorSeat',distributor,floor)
    o=B.cut('OTA_Distributor',seated,B.d.OTA_CrossmemberAirPipeClearance)
    note(o,'Evidence','Representative distributor/bracket, hidden in selected photograph. Existence follows pneumatic system; exact equipment variant, body proportions and location UNVERIFIED.')
    part(parts,'Distributor_Inferred',o,'resin','inferred air distributor and bracket',(0,10,-24),reuse='new')

def coupons(B,parts):
    slab=B.box('OTA_SocketCouponBase',24,10,1.5,-12,-5,0);bits=[slab];cutters=[]
    for i,gap in enumerate([.10,.15,.20]):
        x=-8+i*8
        bits.append(B.box('OTA_SocketCouponBlank'+str(i),5,5,3.2,x-2.5,-2.5,1.45))
        cutters.append(B.box('OTA_SocketCouponHole'+str(i),'$StanchionSection+'+str(2*gap),
            '$StanchionDepth+'+str(2*gap),2.4,str(x)+'-$StanchionSection/2-'+str(gap),
            '-$StanchionDepth/2-'+str(gap),2.3))
        for k in range(i+1):bits.append(B.cyl('OTA_CouponIndex'+str(i)+str(k),.25,.2,x-1+k*.8,3.6,1.45))
    o=B.cut('OTA_StanchionSocketCoupon',B.fuse('OTA_SocketCouponSolid',bits),B.fuse('OTA_SocketCouponTools',cutters))
    note(o,'Trial','Left to right as X increases:0.10/0.15/0.20mm PER SIDE; matching post nominal1.80x1.30rectangle. Cure before fit. Live post dimensions, fixed allowance alternatives.')
    part(parts,'Coupon_Stanchion_Sockets',o,'resin','three rectangular socket allowances',(0,0,0),coupon=True,reuse='new')
    # Clip the actual delivered post and end for practical fit/section tests.
    post=next(c['object'] for c in parts if c['id']=='Stanchion_L1')
    box=B.box('OTA_PostCouponClip',6,6,8,'$StanchionXL1-3','-$StanchionY-3','$FloorHeight-0.1')
    c=B.common('OTA_ActualPostCoupon',post,box)
    part(parts,'Coupon_Actual_Stanchion_Foot',c,'resin','live8mm section of actual post foot',(0,0,0),coupon=True,reuse='new')
    end=next(c['object'] for c in parts if c['id']=='Retained_End_A')
    clip=B.box('OTA_EndJointCouponClip',7,7,5,'-$InsideLength/2-2','-$EndJointY-3.5','$FloorHeight-$DeckThickness-0.1')
    c=B.common('OTA_ActualEndJointCoupon',end,clip)
    part(parts,'Coupon_Actual_End_Joint',c,'resin','live section of end panel and M1.6 foot',(0,0,0),coupon=True,reuse='new')
    floor=next(c['object'] for c in parts if c['id']=='Structural_Floor')
    cx='-$Wheelbase/2+$BearingMountOffset'
    cy='-($BearingMouthSpacing/2+($BearingDepth+$BearingBackWall)/2)'
    clip=B.box('OTA_CarrierCouponClip',7,6,2,cx+'-3.5',cy+'-3','$FloorHeight-$FloorThickness-0.1')
    c=B.common('OTA_ActualCarrierSeatCoupon',floor,clip)
    part(parts,'Coupon_Actual_Carrier_Seat',c,'fdm','live countersunk carrier-screw seat,0.85mm structural core',(0,0,0),coupon=True,reuse='new')
    deck=next(c['object'] for c in parts if c['id']=='Deck_Panel_A')
    c=B.common('OTA_ActualDeckHeadClearanceCoupon',deck,clip)
    part(parts,'Coupon_Deck_Screw_Clearance',c,'resin','matching live deck underside screw-head relief',(0,0,0),coupon=True,reuse='new')
    slab=B.box('OTA_ThinDetailCouponBase',30,14,1.2,-15,-7,0);bits=[slab]
    for i,t in enumerate([.25,.35,.50,.70]):
        x=-12+i*7
        bits.append(B.box('OTA_ThinCouponWall'+str(i),4,t,5,x,-2,1.18))
        bits.append(B.cyl('OTA_ThinCouponPeg'+str(i),.16,1.5,x+2,3,1.18))
        bits.append(B.box('OTA_ThinCouponRelief'+str(i),4,.20,.08+i*.04,x,-5,1.19))
    c=B.fuse('OTA_ThinDetailCoupon',bits)
    part(parts,'Coupon_Thin_And_Restraint',c,'resin','walls0.25/0.35/0.50/0.70 and fine supported detail',(0,0,0),coupon=True,reuse='new')

def load_option(B,parts,reference_group):
    # Two lightweight trays can carry twig/cork/foam logs. They do not locate
    # or brace any end or stanchion, and lift independently of strap tapes.
    for end in (-1,1):
        tag='A' if end<0 else 'B';xx=-61 if end<0 else 1
        base=B.box('OTA_LoadTray'+tag,60,'$InsideWidth-2*$LoadGap',0.65,xx,
             '-$InsideWidth/2+$LoadGap','$FloorHeight+0.05')
        part(parts,'Load_Tray_'+tag,base,'fdm','optional lightweight lift-out timber load base',(0,0,0),option=True,reuse='new')
    RB=OtaBuilder(B.d,reference_group,B.p)
    for j,x in enumerate([-60,-30,0,30]):
        for layer in range(4):
            for k in range(5):
                radius=1.75+((j+layer+k)%3)*.18
                y=-11.1+k*5.2+(layer%2)*.6
                z='$FloorHeight+2.6+'+str(layer)+'/3*($LoadHeight-2.6-2.11)'
                log=RB.cyl('TimberReference_%d_%d_%d'%(j,layer,k),radius,28.8,x,y,z,(1,0,0))
                note(log,'Scope','Representative log envelope only. Longitudinal bundles, approximate diameter; not the exact photographed load or a print-ready bark model.')

def main(out=None,export=False):
    global ROOT
    if out:ROOT=Path(out).resolve()
    ROOT.mkdir(parents=True,exist_ok=True)
    for n in ['verification','exports/step','exports/stl/resin','exports/stl/fdm','exports/3mf','views']:(ROOT/n).mkdir(parents=True,exist_ok=True)
    t=time.time();d=App.newDocument('OTA_ExVDA_R01')
    rows=parameters();p=sheet(d,'Parameters',rows,'OTA T200945 | driving dimensions, evidence and provisional fits')
    g=d.addObject('App::DocumentObjectGroup','Construction');g.Label='01 Native construction - stock features only'
    B=Builder(d,g,p)
    print('BUILD VDA-BASED UNDERFRAME',flush=True)
    parts=vda_chassis.build_chassis(B)
    B=OtaBuilder(d,g,p);parts=modify_chassis(B,parts)
    print('BUILD CONVERSION',flush=True)
    for label,fn in [('Ends',ends),('Deck_and_sockets',deck_and_sides),('Stanchions',stanchions),('Restraint',restraint),('Coupons',coupons)]:
        gr=d.addObject('App::DocumentObjectGroup','Construction_'+label);g.addObject(gr)
        fn(OtaBuilder(d,gr,p),parts)
    definitions=d.addObject('App::DocumentObjectGroup','ComponentDefinitions');definitions.Label='02 Vehicle component definitions'
    assembly=d.addObject('App::DocumentObjectGroup','Assembled');assembly.Label='03 Empty wagon - linked assembly'
    exploded=d.addObject('App::DocumentObjectGroup','Exploded');exploded.Label='04 Exploded presentation - linked definitions'
    hardware=d.addObject('App::DocumentObjectGroup','BoughtComponents');hardware.Label='05 Bought hardware envelopes - DO NOT PRINT'
    trials=d.addObject('App::DocumentObjectGroup','TrialCoupons');trials.Label='06 Fit and thin-detail coupons'
    options=d.addObject('App::DocumentObjectGroup','LoadOptions');options.Label='07 Removable load option - excluded from empty assembly'
    loadrefs=d.addObject('App::DocumentObjectGroup','LoadReferences');loadrefs.Label='08 Representative timber load - not exact dated load'
    load_option(B,parts,loadrefs)
    for c in parts:
        ob=c['object'];ob.Label=c['id']+' | '+c['description'];note(ob,'PartID',c['id']);note(ob,'Manufacture',c['process']);note(ob,'ReuseDecision',c.get('reuse','new'))
        (trials if c.get('coupon') else options if c.get('option') else hardware if c.get('reference') else definitions).addObject(ob)
        if c.get('coupon') or c.get('option'):continue
        for group,pre,offset in [(assembly,'Assembled_',(0,0,0)),(exploded,'Exploded_',c['explode'])]:
            link=d.addObject('App::Link',pre+c['id']);link.setLink(ob);link.LinkTransform=True;group.addObject(link)
            for ax,val in zip('xyz',offset):link.setExpression('LinkPlacement.Base.'+ax,str(val)+' mm * Parameters.Explode')
    RB=OtaBuilder(d,hardware,p)
    for end in (-1,1):
        x=str(end)+'*$Wheelbase/2'
        RB.cyl('BoughtAxle'+str(end),'$AxleDiameter/2','$AxleLength',x,'-$AxleLength/2','$WheelDiameter/2',(0,1,0))
        for side in (-1,1):
            y=7.25 if side>0 else -9.75
            RB.cyl('BoughtWheel'+str(end)+'_'+str(side),'$WheelDiameter/2',2.5,x,y,'$WheelDiameter/2',(0,1,0))
            fy=7.25 if side>0 else -7.85
            RB.cyl('BoughtFlange'+str(end)+'_'+str(side),'$WheelDiameter/2+1.0',.6,x,fy,'$WheelDiameter/2',(0,1,0))
    notes=d.addObject('App::DocumentObjectGroup','ModelNotes');notes.Label='00 READ FIRST - evidence boundary and operating controls'
    for k,v in {
      'Subject':'OTA T200945, photographed loaded at Mossend by Tom Smith. Photograph has NO capture date. Transrail-era attribution inferred from T prefix. This is NOT a verified1988-89 condition.',
      'Lineage':'200945 built1976, BR Ashford, lot3855; standard VDA-E/VD001A type. Individual records list OTA/OT002A by1August1994. Exact conversion date and works record not recovered;1988 Cardiff Cathays programme association remains inference.',
      'Stanchions':'Eight near-side load stanchions counted separately from end posts. OT002A issue1 depicts ten; alteration/date not established. Far-side eight-position baseline is inferred and independently editable. Vacant pocket count unresolved.',
      'Geometry':'Principal OT002A dimensions from actual BR diagram sheet; detailed shaping uses actual VDA R01 construction, plus T200945 photo and explicit engineering inferences. Exposed inner ends, empty deck and hidden equipment not fully photographed.',
      'Standard':'BR3DModellingReferencePackR01; OO1:76.2, millimetres; resin-visible/FDM-functional/metal reinforcement profile adaptation.',
      'Datums':'X longitudinal, Y transverse, Z above rail. Origin at wagon centre on rail plane. EndA negativeX; observed SideL negativeY. Artwork only on observed faces.',
      'Manufacturing':'Formlabs FormStudio1 200x125x235mm; AlphaModelResinV1 50/30micrometre supported trial settings, stock/unmeasured shrinkage unconfirmed. X1C PLA0.4nozzle0.12layer trial. Physical print/fit/running NOT RUN.',
      'EndStructure':'End panels and pockets attach to chassis independently of optional timber load. Brass reinforced posts are proposed. No load is required for model structural support; actual durability NOT RUN.',
      'Editing':'Yellow spreadsheet cells drive standard native features. No external builder or Python proxy needed for ordinary recompute. Fixed counts:8stations/side,24boardgrooves/panel; bounded parameter trials only.',
      'Caution':'STEP is exchange geometry. STL/3MF are meshes;3MF layouts are GEOMETRY ONLY, not prepared PreForm or BambuStudio jobs. Bought wheel/bearing/coupling interfaces remain provisional.'
    }.items():note(notes,k,v)
    print('RECOMPUTE',len(d.Objects),flush=True);d.recompute()
    d.saveAs(str(ROOT/'OTA_ExVDA_R01.FCStd'))
    errors=[]
    for c in parts:
        s=c['object'].Shape
        if s.isNull() or not s.isValid() or len(s.Solids)!=1:
            e={'part':c['id'],'null':s.isNull(),'valid':not s.isNull() and s.isValid(),'solids':len(s.Solids)}
            errors.append(e);print('PART_ERROR',e,flush=True)
    for o in d.Objects:
        if 'Invalid' in o.State or 'Error' in o.State:errors.append({'object':o.Name,'state':list(o.State),'status':o.getStatusString()})
    manifest={'project':'OTA Ex-VDA R01','subject':'T200945 undated Mossend photographed condition','historical_acceptance':'NOT RUN: exact date and conversion history unresolved','runtime':App.Version(),'occ':Part.OCC_VERSION,'rows':rows,'parts':[],'errors':errors,'build_seconds':time.time()-t}
    for c in parts:
        ob=c['object'];s=ob.Shape
        data={'object_name':ob.Name,'solids':len(s.Solids),'valid':not s.isNull() and s.isValid()}
        if not s.isNull():
            bb=s.optimalBoundingBox();data.update(volume_mm3=s.Volume,bbox=[bb.XMin,bb.YMin,bb.ZMin,bb.XMax,bb.YMax,bb.ZMax])
        manifest['parts'].append({k:v for k,v in c.items() if k!='object'}|data)
    path=ROOT/'OTA_ExVDA_R01.FCStd';d.saveAs(str(path))
    (ROOT/'verification/build_manifest.json').write_text(json.dumps(manifest,indent=2))
    print('BUILD COMPLETE',len(parts),'parts',len(d.Objects),'objects',len(errors),'errors',round(time.time()-t,2),'seconds',flush=True)
    if errors:print(json.dumps(errors[:15]),flush=True)
    return 1 if errors else 0

if __name__=='__main__':
    import argparse
    ap=argparse.ArgumentParser();ap.add_argument('--output-dir');args=ap.parse_args()
    rc=main(args.output_dir);sys.stdout.flush();sys.stderr.flush();os._exit(rc)
