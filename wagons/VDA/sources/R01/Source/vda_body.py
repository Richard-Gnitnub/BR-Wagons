"""VDA 210283: new native body and roof; BR VD001A and dated photographs.

Construction utilities and concealed floor/roof joint method descend from VBB
R02. No VBB body dimensions, door layout or end-frame shapes are reused.
All saved geometry is standard FreeCAD features with native expressions.
"""
import math
import FreeCAD as App
import Part
from native import note
from body_native import BodyBuilder, fixing_field, side_profile


def parameter_rows():
    return [
        ('BodyWidth',34.2,'INFERRED','Plain wall outside width below 2692 mm roof; +/-0.35 mm model source uncertainty'),
        ('WallThickness',0.9,'MANUFACTURING','Inward shell wall; test range 0.85-1.10; not prototype panel gauge'),
        ('EndFrameProjection',1.0,'PHOTO ESTIMATE','End skin recessed behind headstock face; external end posts fill this depth'),
        ('CornerPostWidth',1.0,'PHOTO ESTIMATE','Longitudinal side corner projection; 0.8-1.2 mm'),
        ('CentralOpening',4978/76.2,'BR VD001A','Published central clear doorway, closed doors in this model'),
        ('CupboardOpening',2486/76.2,'BR VD001A','Published opening of EACH paired cupboard doorway, not each leaf'),
        ('DoorHeight',1989/76.2,'BR VD001A','Clear doorway height from published diagram'),
        ('DividerWidth','=(FrameLength-2*CornerPostWidth-CentralOpening-2*CupboardOpening)/2','DERIVED','Residual side post width, approximate closed-leaf construction'),
        ('DoorGap',0.16,'MANUFACTURING','Visible shallow panel joint; closed cosmetic doors'),
        ('DoorJointDepth',0.15,'MANUFACTURING','Shallow panel division groove in supported shell'),
        ('RoofWidth',2692/76.2,'BR VD001A','Overall roof width'),
        ('RoofCrown',3745/76.2,'BR VD001A','Crown height above rail'),
        ('RoofRise',6.15,'DRAWING/PHOTO TRACE','Circular approximation to VD001A roof and 200955 end; source estimate +/-0.3 mm'),
        ('RoofHemDrop',1.10,'PHOTO ESTIMATE','Supported eaves skirt below arc spring; +/-0.3 mm'),
        ('RoofHemThickness',0.25,'MANUFACTURING','Supported fine resin skirt; coupon required'),
        ('RoofThickness',0.8,'MANUFACTURING','Radial shell wall, trial range 0.75-1.0 mm'),
        ('RoofOverhang',0.25,'PHOTO ESTIMATE','Per end beyond headstock plane'),
        ('RoofRadius','=(RoofWidth*RoofWidth/4+RoofRise*RoofRise)/(2*RoofRise)','DERIVED','Analytic circular roof radius'),
        ('RoofCentreZ','=RoofCrown-RoofRadius','DERIVED','Shared roof/end profile centre'),
        ('DetailRelief',0.16,'MANUFACTURING','Supported door frame relief'),
        ('RibHeight',0.18,'MANUFACTURING','Seven horizontal intermediate strips / eight panel courses per leaf'),
        ('RibRelief',0.11,'MANUFACTURING','Shallow continuous side stiffener relief'),
        ('FixingDiameter',0.22,'MANUFACTURING','Photo-observed shallow round heads; exact original fastener type unresolved'),
        ('FixingRelief',0.08,'MANUFACTURING','Supported raised heads, not unsupported miniature spheres'),
        ('LatchWellWidth',5.6,'PHOTO ESTIMATE','Sliding door well width; source estimate +/-0.5 mm'),
        ('CupboardWellWidth',4.2,'PHOTO ESTIMATE','Cupboard lever recess width; +/-0.4 mm'),
        ('LatchWellHeight',5.2,'PHOTO ESTIMATE','Well height; +/-0.4 mm'),
        ('LatchWellBottom',3.7,'PHOTO ESTIMATE','Recess bottom above floor, +/-0.4 mm'),
        ('LatchWellDepth',0.43,'MANUFACTURING','Leaves nominal 0.47 mm substrate at 0.9 mm wall'),
        ('LatchShaftDiameter',0.35,'MANUFACTURING','Supported cosmetic shaft; formed wire alternative'),
        ('HingeDiameter',0.55,'PHOTO/MANUFACTURING','Vertical cupboard hinge knuckles, supported at wall'),
        ('HingeLength',1.65,'PHOTO ESTIMATE','Each of two hinges at each outer leaf edge'),
        ('EndPostSpacing',12.6,'DRAWING/PHOTO ESTIMATE','Two intermediate end post centres, +/-0.5 mm'),
        ('EndPostWidth',1.25,'PHOTO ESTIMATE','T-section flange width, +/-0.2 mm'),
        ('EndFlangeTopDrop',3.0,'PHOTO ESTIMATE','Broad flange stops below roof; narrow web continues, 200955 end photo; +/-0.5 mm'),
        ('EndRailHeightLower',11.5,'PHOTO ESTIMATE','Lower horizontal end rail above floor'),
        ('EndRailHeightUpper',25.5,'PHOTO ESTIMATE','Upper horizontal end rail above floor'),
        ('LampOffset',9.4,'PHOTO ESTIMATE','End lamp iron lateral offset, photographed on 200955; 210283 ends unconfirmed'),
        ('RailfreightBandBottom',34.2,'PHOTO ESTIMATE','Absolute Z of red/grey boundary; paint only, +/-0.4 mm'),
    ]


def build_body(base_builder):
    B=BodyBuilder(base_builder.d,base_builder.g,base_builder.p)
    substrate=[]; detail=[]; cutters=[]; fields=[]
    # End skins are inset. External end T-posts terminate at the headstock face.
    for side in (-1,1):
        yy='$BodyWidth/2-$WallThickness' if side>0 else '-$BodyWidth/2'
        substrate.append(B.box('VDA_SideSkin'+str(side),'$FrameLength-2*$EndFrameProjection','$WallThickness',
            '$RoofCrown-$FloorHeight','-$FrameLength/2+$EndFrameProjection',yy,'$FloorHeight'))
    for end in (-1,1):
        xx='$FrameLength/2-$EndFrameProjection-$WallThickness' if end>0 else '-$FrameLength/2+$EndFrameProjection'
        substrate.append(B.box('VDA_EndSkin'+str(end),'$WallThickness','$BodyWidth','$RoofCrown-$FloorHeight',
            xx,'-$BodyWidth/2','$FloorHeight'))
        for side in (-1,1):
            xx='$FrameLength/2-$EndFrameProjection-0.05' if end>0 else '-$FrameLength/2'
            yy='$BodyWidth/2-0.8' if side>0 else '-$BodyWidth/2'
            substrate.append(B.box('VDA_CornerPost%d_%d'%(end,side),'$EndFrameProjection+0.05',0.8,
                '$RoofCrown-$FloorHeight',xx,yy,'$FloorHeight'))
    cap=B.cyl('VDA_BodyRoofClearanceSurface','$RoofRadius-$RoofThickness-$JointClearance','$FrameLength+4',
        '-$FrameLength/2-2',0,'$RoofCentreZ',(1,0,0))
    shell=B.common('VDA_ParentShell',B.fuse('VDA_FourWallAndCornerParent',substrate),cap)
    for side in (-1,1):
        tag='L' if side<0 else 'R'
        # u increases rightwards in an OUTSIDE view. Rotational counterpart is
        # an explicitly inferred far-side baseline, not verified same-wagon data.
        m=-side
        def xx(u):return '(%d)*(%s)'%(m,u)
        def strip(n,x,l,z,h,r=None):
            rel=str(r) if r is not None else '$DetailRelief'
            yy='$BodyWidth/2-0.03' if side>0 else '-$BodyWidth/2-('+rel+')'
            return B.box(n,l,'('+rel+')+0.03',h,x,yy,z)
        # Six closed leaves: two central sliding leaves, two cupboard pairs.
        left='-$CentralOpening/2-$DividerWidth-$CupboardOpening'
        right='$CentralOpening/2+$DividerWidth'
        leaves=[('CL1',left,'$CupboardOpening/2'),('CL2','('+left+')+$CupboardOpening/2','$CupboardOpening/2'),
                ('SL','-$CentralOpening/2','$CentralOpening/2'),('SR','0','$CentralOpening/2'),
                ('CR1',right,'$CupboardOpening/2'),('CR2','('+right+')+$CupboardOpening/2','$CupboardOpening/2')]
        fixpoints=[]
        for lid,start,width in leaves:
            # Work in global x after reflecting the local leaf range.
            a=xx(start) if m>0 else xx('('+start+')+('+width+')')
            w='('+width+')'
            for k in range(1,8):
                detail.append(strip(tag+lid+'Course'+str(k),'('+a+')+0.22',w+'-0.44',
                    '$FloorHeight+$DoorHeight*%d/8-$RibHeight/2'%k,'$RibHeight','$RibRelief'))
            for name,z in [('Lower','$FloorHeight+0.12'),('Upper','$FloorHeight+$DoorHeight-0.32')]:
                detail.append(strip(tag+lid+name+'Frame','('+a+')+0.08',w+'-0.16',z,0.3,'$DetailRelief+0.04'))
            for pos,u in [('Left',start),('Right','('+start+')+('+width+')')]:
                x=xx(u)
                detail.append(strip(tag+lid+pos+'Upright','('+x+')-0.13',0.26,'$FloorHeight+0.12','$DoorHeight-0.24',0.12))
            # Native fixing fields. Positions are regularised, not an assertion
            # of a surveyed rivet count in paint-obscured photography.
            cols=(.50,) if lid.startswith('C') else (.25,.50,.75)
            for fraction in cols:
                u='('+start+')+('+width+')*%g'%fraction
                line_x=xx(u)
                detail.append(strip(tag+lid+'FineSeam'+str(fraction),'('+line_x+')-0.025',0.05,'$FloorHeight+0.45','$DoorHeight-0.9',0.025))
                for j in range(24):
                    fixpoints.append((xx(u),'$FloorHeight+0.70+($DoorHeight-1.40)*%d/23'%j,'$FixingDiameter'))
            count=15 if lid.startswith('C') else 30
            for z in ('$FloorHeight+0.32','$FloorHeight+$DoorHeight/2+0.10','$FloorHeight+$DoorHeight-0.24'):
                for j in range(count):
                    fixpoints.append((xx('('+start+')+0.42+(('+width+')-0.84)*%d/%d'%(j,count-1)),z,'$FixingDiameter'))
        # Full-height narrow boundaries and heavy outer posts.
        boundaries=[left,'('+left+')+$CupboardOpening/2','-$CentralOpening/2','0',
                    '$CentralOpening/2',right,'('+right+')+$CupboardOpening/2','('+right+')+$CupboardOpening']
        for i,u in enumerate(boundaries):
            x=xx(u);yy='$BodyWidth/2-$DoorJointDepth' if side>0 else '-$BodyWidth/2-0.5'
            cutters.append(B.box(tag+'DoorJoint'+str(i),'$DoorGap','$DoorJointDepth+0.5','$DoorHeight-0.30',
                '('+x+')-$DoorGap/2',yy,'$FloorHeight+0.15'))
        for sign in (-1,1):
            a='$CentralOpening/2' if sign>0 else '-$CentralOpening/2-$DividerWidth'
            detail.append(strip(tag+'DoorwayDivider'+str(sign),a,'$DividerWidth','$FloorHeight','$DoorHeight+0.4',0.24))
        detail.append(strip(tag+'UpperDoorRunner','-$FrameLength/2+0.6','$FrameLength-1.2',
            '$FloorHeight+$DoorHeight+0.18',0.50,0.35))
        # Only central doors have a lower sliding runner. Cupboards have sills.
        detail.append(strip(tag+'CentralLowerRunner','-$CentralOpening/2-0.65','$CentralOpening+1.3',
            '$FloorHeight-0.02',0.45,0.42))
        # Four wells/side. Cupboard latches lie just right of each paired seam.
        wells=[('CupL','('+left+')+$CupboardOpening/2+3.25','$CupboardWellWidth',-1),
               ('SlideL','-$CentralOpening/2+9.2','$LatchWellWidth',-1),
               ('SlideR','$CentralOpening/2-9.2','$LatchWellWidth',1),
               ('CupR','('+right+')+$CupboardOpening/2+3.25','$CupboardWellWidth',-1)]
        regions=[];latchbits=[]
        for ident,u,width,hand in wells:
            c=xx(u);a='('+c+')-('+width+')/2'
            yy='$BodyWidth/2-$LatchWellDepth' if side>0 else '-$BodyWidth/2-0.65'
            well=B.box(tag+ident+'LatchRecess',width,'$LatchWellDepth+0.65','$LatchWellHeight',a,yy,
                '$FloorHeight+$LatchWellBottom')
            cutters.append(well)
            regions.append((B.val(a),B.val(a)+B.val(width),B.val('$FloorHeight+$LatchWellBottom'),B.val('$FloorHeight+$LatchWellBottom+$LatchWellHeight')))
            # Recess back and edge flanges; no fragile freely suspended handle.
            shaft='('+c+')+'+str(hand*m)+'*(('+width+')/2-0.6)'
            yaxis=str(side)+'*($BodyWidth/2-$LatchWellDepth+0.16)'
            latchbits.append(B.cyl(tag+ident+'VerticalShaft','$LatchShaftDiameter/2','$LatchWellHeight-0.40',
                shaft,yaxis,'$FloorHeight+$LatchWellBottom+0.20'))
            for z in ('$FloorHeight+$LatchWellBottom+0.55','$FloorHeight+$LatchWellBottom+$LatchWellHeight-0.60'):
                latchbits.append(B.box(tag+ident+'ShaftSeat'+str(len(latchbits)),0.65,0.25,0.30,
                    '('+shaft+')-0.325',str(side)+'*($BodyWidth/2-$LatchWellDepth)'+('-0.25' if side<0 else ''),z))
            local=[(u+'-1.8','$FloorHeight+$LatchWellBottom+1.7'),(u+'-1.8','$FloorHeight+$LatchWellBottom+2.15'),
                   (u+'+0.55','$FloorHeight+$LatchWellBottom+2.65'),(u+'+1.3','$FloorHeight+$LatchWellBottom+2.05'),
                   (u+'+1.5','$FloorHeight+$LatchWellBottom+1.0'),(u+'+1.1','$FloorHeight+$LatchWellBottom+0.9'),
                   (u+'+0.9','$FloorHeight+$LatchWellBottom+1.8'),(u+'+0.4','$FloorHeight+$LatchWellBottom+2.10')]
            coords=[(xx(x),z) for x,z in local]
            face=str(side)+'*($BodyWidth/2-$LatchWellDepth-0.02)'
            latchbits.append(side_profile(B,tag+ident+'CrankedHandle',coords,side,face,0.34))
            if ident.startswith('Cup'):
                # Cupboard operating quadrant is distinct from the sliding
                # door shaft: a native circular quarter-ring in its well.
                qx=xx('('+u+')-('+width+')/2+0.20')
                qz='$FloorHeight+$LatchWellBottom+0.55'
                qo=B.cyl(tag+ident+'CrankedQuadrantOuter',3.35,0.23,qx,face,qz,(0,side,0));qo.Angle=90
                qi=B.cyl(tag+ident+'CrankedQuadrantInner',2.95,0.43,qx,
                    str(side)+'*($BodyWidth/2-$LatchWellDepth-0.12)',qz,(0,side,0));qi.Angle=90
                if side>0:
                    for ob in (qo,qi):ob.Placement.Rotation=ob.Placement.Rotation.multiply(App.Rotation(App.Vector(0,0,1),180))
                latchbits.append(B.cut(tag+ident+'CrankedOperatingQuadrant',qo,qi))
            # Fine white handle paint is a rendering/finishing instruction only.
        # Cupboard hinges: two knuckles on each of four outer leaf edges.
        hinge_axes=[left,'-$CentralOpening/2-$DividerWidth',right,'('+right+')+$CupboardOpening']
        for h,u in enumerate(hinge_axes):
            x=xx(u)
            for k,z in enumerate(('$FloorHeight+1.0','$FloorHeight+$DoorHeight-2.65')):
                detail.append(strip(tag+'HingeStrap%d_%d'%(h,k),'('+x+')-0.45',0.9,z,1.7,0.24))
                detail.append(B.cyl(tag+'HingePin%d_%d'%(h,k),'$HingeDiameter/2','$HingeLength',x,
                    str(side)+'*($BodyWidth/2+0.14)',z))
                for dz in (.28,1.28):
                    detail.append(B.cyl(tag+'HingeHead%d_%d_%s'%(h,k,str(dz)),0.13,0.13,
                        '('+x+')+0.26',str(side)+'*($BodyWidth/2+0.23)',z+'+%g'%dz,(0,side,0)))
        # Sliding-leaf anti-lift/runner brackets, observed low on 210283.
        for i,u in enumerate(('-$CentralOpening/2+1.5','-16.8','16.8','$CentralOpening/2-1.5')):
            x=xx(u)
            detail.append(strip(tag+'LowerRunnerBracket'+str(i),'('+x+')-0.38',0.76,'$FloorHeight+0.30',1.20,0.35))
        # Clip whole fixing sites around wells and grooves before native fusion.
        sites=[]
        for p in fixpoints:
            x,z=B.val(p[0]),B.val(p[1])
            if any(a-.24<=x<=b+.24 and lo-.24<=z<=hi+.24 for a,b,lo,hi in regions):continue
            if any(abs(x-B.val(xx(u)))<.20 for u in boundaries):continue
            sites.append(p)
        f=fixing_field(B,tag+'DoorFixingField',sites,side,
            str(side)+'*($BodyWidth/2-0.025)','$FixingRelief+0.025')
        fields.append(f)
        detail.extend(latchbits)
        note(f,'CountQualification','Fixed site selection regularises visible rows. Head diameter and all retained coordinates remain live. Paint/corrosion prevents a complete surveyed prototype count.')
    # External end frame, common VD001A arrangement; strong vertical T posts.
    endbits=[]
    for end in (-1,1):
        tag='A' if end<0 else 'B'
        plane=str(end)+'*($FrameLength/2-$EndFrameProjection)'
        xb=plane+'-0.03' if end>0 else plane+'-$EndFrameProjection'
        for k,y in enumerate(('-$EndPostSpacing/2','$EndPostSpacing/2')):
            endbits.append(B.box(tag+'EndPostWeb'+str(k),'$EndFrameProjection+0.03',0.35,
                '$RoofCrown-$FloorHeight',xb,'('+y+')-0.175','$FloorHeight'))
            xf='$FrameLength/2-0.25' if end>0 else '-$FrameLength/2'
            endbits.append(B.box(tag+'EndPostFlange'+str(k),0.25,'$EndPostWidth',
                '$RoofCentreZ+sqrt(($RoofRadius-$RoofThickness-$JointClearance)^2-($EndPostSpacing/2)^2)-$FloorHeight-$EndFlangeTopDrop',
                xf,'('+y+')-$EndPostWidth/2','$FloorHeight'))
        for k,z in enumerate(('$FloorHeight+$EndRailHeightLower','$FloorHeight+$EndRailHeightUpper')):
            endbits.append(B.box(tag+'EndHorizontalWeb'+str(k),'$EndFrameProjection*0.68+0.03','$BodyWidth-1.45',0.26,
                plane+'-0.03' if end>0 else plane+'-$EndFrameProjection*0.68','-$BodyWidth/2+0.725',z))
            endbits.append(B.box(tag+'EndHorizontalLip'+str(k),0.26,'$BodyWidth-1.45',0.60,
                plane+'+$EndFrameProjection*0.68-0.25' if end>0 else plane+'-$EndFrameProjection*0.68',
                '-$BodyWidth/2+0.725',z+'-0.12'))
        # Lower lamp iron seen on 200955; handed repeat remains an inference.
        ly=str(-end)+'*$LampOffset'
        endbits.append(B.box(tag+'LampBackplate',0.23,0.60,2.0,plane+'-0.02' if end>0 else plane+'-0.21',
            '('+ly+')-0.3','$FloorHeight+1.40'))
        endbits.append(B.box(tag+'LampShelf',0.62,0.50,0.28,plane if end>0 else plane+'-0.62',
            '('+ly+')-0.25','$FloorHeight+2.15'))
        endbits.append(B.box(tag+'LampTongue',0.25,0.42,1.40,plane+'+0.40' if end>0 else plane+'-0.65',
            '('+ly+')-0.21','$FloorHeight+2.15'))
        for j,z in enumerate((1.8,2.8)):
            endbits.append(B.cyl(tag+'LampBolt'+str(j),0.11,0.12,
                plane+'+0.21' if end>0 else plane+'-0.21',ly,'$FloorHeight+%g'%z,(end,0,0)))
    endframe=B.common('VDA_EndFramesProfiled',B.fuse('VDA_EndFrameMembers',endbits),cap)
    # Well cuts precede insertion of their shafts and levers.
    uncut=B.fuse('VDA_BodySubstrateAndDoorFrames',[shell]+[o for o in detail if 'Shaft' not in o.Name and 'Cranked' not in o.Name and 'Hinge' not in o.Name])
    cutbase=B.cut('VDA_BodyWithDoorJointsAndWells',uncut,B.fuse('VDA_DoorRecessTools',cutters))
    latches=[o for o in detail if 'Shaft' in o.Name or 'Cranked' in o.Name or 'Hinge' in o.Name]
    body=B.fuse('VDA_DetailedShellBeforeMounts',[cutbase,endframe]+latches)
    # Concealed VBB-style captured-nut feet, retained fixing pattern.
    pads=[];holes=[]
    for a in (-1,1):
        for s in (-1,1):
            tag=('%d_%d'%(a,s)).replace('-','M')
            cx='(%d)*$BodyMountX'%a;cy='(%d)*$BodyMountY'%s
            py='$BodyMountY-2.6' if s>0 else '-$BodyWidth/2+$WallThickness-0.1'
            pads.append(B.box('VDA_BodyMountFoot'+tag,7,'$BodyWidth/2-$WallThickness-$BodyMountY+2.7',
                '$BodyMountBossHeight','('+cx+')-3.5',py,'$FloorHeight'))
            holes.append(B.cyl('VDA_BodyMountHole'+tag,'$BodyMountClearance/2','$BodyMountBossHeight+0.2',cx,cy,'$FloorHeight-0.1'))
            nut=B.add('Part::Prism','VDA_CaptiveNut'+tag);nut.Polygon=6
            B.ex(nut,'Circumradius','($BodyMountNutAF+2*$JointClearance)/sqrt(3)');B.ex(nut,'Height',1.55)
            for axis,val in [('x',cx),('y',cy),('z','$FloorHeight+$BodyMountBossHeight-1.45')]:B.ex(nut,'Placement.Base.'+axis,val)
            holes.append(nut)
    body=B.cut('VDA_BodyWithCaptiveNutSeats',B.fuse('VDA_BodyWithMountFeet',[body]+pads),B.fuse('VDA_BodyMountTools',holes))
    eaves=[]
    for side in (-1,1):
        inn='$RoofWidth/2-$RoofHemThickness-$JointClearance'
        y=inn if side>0 else '-('+inn+')-2'
        eaves.append(B.box('VDA_EavesClearance'+str(side),'$FrameLength+4',2,20,'-$FrameLength/2-2',y,
            '$RoofCrown-$RoofRise-$RoofHemDrop-$JointClearance'))
    tools=B.fuse('VDA_EavesClearanceTools',eaves)
    body=B.cut('VDA_BodyEavesTrim',body,tools)
    # Enforce the existing radial roof-clearance envelope after adding runners
    # and fittings; trimming only the original wall left upper-runner clashes.
    body=B.common('VDA_DetailedBodyRoofTrim',body,cap)
    body=B.fuse('VDA_BodyShell',[body]+[B.cut(f.Name+'EavesTrim',f,tools) for f in fields])
    note(body,'RoofClearance','Completed detailed substrate, including upper door runners, is natively intersected with the shared RoofRadius-RoofThickness-JointClearance envelope. JointClearance is radial; no change to roof geometry. Fixing fields lie below the envelope.')
    note(body,'Prototype','210283, standard VD001A, Lot3908; Gavin Judd photograph Bridgend1Dec1988. End details use shared VD001A diagram and 200955 supplementary photos. Far-side/hidden fitting repeats inferred.')
    note(body,'Manufacture','Closed non-working doors; open top/bottom. Integral surface detail with concealed M1.6 nut feet; no trapped resin cavity. Nominal0.90mmwall;0.47mmbehindwells. Do not infer prototype sheet gauge.')
    parts=[dict(id='01_VDA_Body',object=body,process='resin',description='VDA shell, six closed leaves per side, native fittings and external end frame',explode=[0,0,20])]
    # True cylindrical roof, not a faceted imported mesh. New VDA section.
    out=B.cyl('VDA_RoofOuter','$RoofRadius','$FrameLength+2*$RoofOverhang','-$FrameLength/2-$RoofOverhang',0,'$RoofCentreZ',(1,0,0))
    inn=B.cyl('VDA_RoofInner','$RoofRadius-$RoofThickness','$FrameLength+2*$RoofOverhang+2','-$FrameLength/2-$RoofOverhang-1',0,'$RoofCentreZ',(1,0,0))
    ring=B.cut('VDA_RadialRoofShell',out,inn)
    clip=B.box('VDA_RoofArcClip','$FrameLength+2*$RoofOverhang+1','$RoofWidth',20,
        '-$FrameLength/2-$RoofOverhang-0.5','-$RoofWidth/2','$RoofCrown-$RoofRise-$RoofThickness-0.5')
    roof=B.common('VDA_RoofArc',ring,clip);roofbits=[roof]
    for side in (-1,1):
        y='$RoofWidth/2-$RoofHemThickness' if side>0 else '-$RoofWidth/2'
        roofbits.append(B.box('VDA_RoofHem'+str(side),'$FrameLength+2*$RoofOverhang','$RoofHemThickness','$RoofHemDrop+0.06',
            '-$FrameLength/2-$RoofOverhang',y,'$RoofCrown-$RoofRise-$RoofHemDrop'))
    for end in (-1,1):
        xp='$FrameLength/2-$EndFrameProjection-$WallThickness-$JointClearance-1' if end>0 else '-$FrameLength/2+$EndFrameProjection+$WallThickness+$JointClearance'
        a=B.cyl('VDA_LocatorOuter'+str(end),'$RoofRadius-$RoofThickness+0.08',1,xp,0,'$RoofCentreZ',(1,0,0))
        b=B.cyl('VDA_LocatorInner'+str(end),'$RoofRadius-$RoofThickness-1',1.5,'('+xp+')-0.25',0,'$RoofCentreZ',(1,0,0))
        c=B.cut('VDA_LocatorRing'+str(end),a,b)
        tr=B.box('VDA_LocatorLimit'+str(end),2,'$BodyWidth-2*$WallThickness-2*$JointClearance',10,
            '('+xp+')-0.5','-($BodyWidth-2*$WallThickness-2*$JointClearance)/2','$RoofCrown-8')
        roofbits.append(B.common('VDA_RoofLocator'+str(end),c,tr))
    roof=B.fuse('VDA_RemovableRoof',roofbits)
    note(roof,'Section','Circular VDA approximation; rise6.15 mm at2692/76.2 width, crown3745/76.2. Section and hem inferred fromBRdiagram and200955end; not copied VBBroof.')
    note(roof,'Fit','End locating ribs have axialJointClearance; body crown has radialJointClearance. Eaves hidden trim enforces per-side gap. Roof remains removable for screw access.')
    parts.append(dict(id='02_VDA_Roof',object=roof,process='resin',description='Smooth VDA arched roof, eaves hems and concealed positive locators',explode=[0,0,48]))
    # A true section of the actual mating parts tests the concealed roof joint.
    couponclip=B.box('VDA_ActualJointCouponSection',16,'$BodyWidth+5','$RoofCrown+5',
        '$FrameLength/2-14','-($BodyWidth+5)/2',0)
    for ident,ob,description in [('91_VDA_BodyJointCoupon',body,'Actual 14 mm body-end section for roof/joint trial'),
                                 ('92_VDA_RoofJointCoupon',roof,'Matching removable roof-end section for joint trial')]:
        c=B.common(ident,ob,couponclip)
        note(c,'TrialScope','Live clipped section of the actual mating definition, not a generic gap block. Print body/roof in intended orientation and cure before judging the0.15mm per-side fit.')
        parts.append(dict(id=ident,object=c,process='resin',description=description,explode=[0,0,0],coupon=True))
    return parts


def build_resin_coupon(base_builder):
    B=BodyBuilder(base_builder.d,base_builder.g,base_builder.p)
    blank=B.box('VDA_DetailCouponBase',30,15,1.2,-15,-7.5,0);bits=[blank]
    for i,(rel,wall) in enumerate(((.08,.25),(.12,.35),(.16,.45),(.20,.55))):
        x=-13+i*7
        bits.append(B.box('VDA_CouponRib'+str(i),5,.18,rel,x,-5,1.19))
        bits.append(B.cyl('VDA_CouponHead'+str(i),.11,rel+.02,x+2,-3,1.18))
        bits.append(B.box('VDA_CouponWall'+str(i),5,wall,3,x,0,1.19))
        for j in range(i+1):bits.append(B.cyl('VDA_CouponIndex%d_%d'%(i,j),.25,.20,x+j*.8,5,1.19))
    ob=B.fuse('VDA_ResinDetailCoupon',bits)
    note(ob,'Test','Columns1-4: relief0.08/0.12/0.16/0.20mm; wall0.25/0.35/0.45/0.55mm. Same material, orientation, support and cure as chosen shell. No tested minimum claimed.')
    return dict(id='90_VDA_ResinDetailCoupon',object=ob,process='resin',description='Trial supported relief and thin-wall coupon',explode=[0,0,0],coupon=True)
