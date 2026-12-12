"""VCA exterior: new subject geometry, native FreeCAD features only.

VC010A/VC010D establish the envelope and the two central sliding leaves.
Photographic detail is qualified in the source record. VBB/VDA provide native
construction helpers and concealed joint conventions, not authority for the
new door/panel pattern. The saved document has no Python proxy dependency.
"""
import FreeCAD as App
from native import note
from body_native import BodyBuilder, fixing_field, side_profile


def parameter_rows():
    return [
        ('BodyWidth',34.2,'I - inferred','Outer plain skin below 2692 mm roof; not a drawing dimension; +/-0.35 mm'),
        ('WallThickness',0.9,'M - manufacturing','Inward resin shell; intended test range 0.85-1.1 mm'),
        ('CentralOpening',4876/76.2,'D - BR VC010A/D','Clear central opening; TWO sliding leaves per side'),
        ('DoorHeight',1994/76.2,'D - BR VC010A/D','Clear opening height; closed cosmetic leaves'),
        ('DoorOverlap',0.65,'P/I - photo estimate','Each outer door edge extends beyond clear doorway; +/-0.3 mm'),
        ('DoorSpan','=CentralOpening+2*DoorOverlap','Derived','Closed visible pair including estimated overlaps'),
        ('DoorProjection',0.16,'M/P - supported relief','Door leaf surface stands outside fixed side skin'),
        ('DoorJointGap',0.16,'M - manufacturing','Visible closed meeting seam width; no working slider'),
        ('DoorJointDepth',0.12,'M - manufacturing','Shallow groove in continuous substrate'),
        ('CornerPostWidth',1.0,'P - photo estimate','Outer side post; +/-0.2 mm'),
        ('RoofWidth',2692/76.2,'D - BR VC010A/D','Overall roof/body envelope width'),
        ('RoofCrown',3746/76.2,'D - BR VC010A/D','Roof crown above rail'),
        ('RoofRise',5.59,'P - VC010A end tracing','Arc rise425.7mm from calibrated scan; circular approximation, +/-0.3 mm model'),
        ('RoofHemDrop',1.40,'P - VC010A end tracing','106.4mm short eaves skirt beneath arc; +/-0.25 mm model'),
        ('RoofHemThickness',0.25,'M - manufacturing','Supported skirt trial, not a qualified process minimum'),
        ('RoofThickness',0.8,'M - manufacturing','Radial roof thickness; test range 0.75-1.0 mm'),
        ('RoofOverhang',0.25,'P - photo estimate','Per end past plain end sheet'),
        ('RoofRadius','=(RoofWidth*RoofWidth/4+RoofRise*RoofRise)/(2*RoofRise)','Derived','Analytic circular roof'),
        ('RoofCentreZ','=RoofCrown-RoofRadius','Derived','Shared roof/body trimming datum'),
        ('RibHeight',0.18,'M/P - supported relief','Eight intermediate horizontal ribs; nine unequal bands'),
        ('DetailRelief',0.16,'M - manufacturing','Fixed-side stiffener relief; 0.12-0.2 mm test range'),
        ('FixingDiameter',0.22,'M - manufacturing','Supported round heads; exact fastener types/counts unconfirmed'),
        ('FixingRelief',0.08,'M - manufacturing','Shallow heads; test coupon before full shell'),
        ('LatchWellWidth',3.8,'P - photo estimate','Four narrow wells per side; two on each leaf; +/-0.35 mm'),
        ('LatchWellHeight',6.8,'P - photo estimate','Recess height from corrected 200480 comparator; +/-0.4 mm'),
        ('LatchWellBottom',6.1,'P - photo estimate','Bottom of wells above floor; +/-0.5 mm'),
        ('LatchWellDepth',0.42,'M - manufacturing','Cut from raised door face; retains solid backing'),
        ('LatchShaftDiameter',0.32,'M - manufacturing','Supported spindle; optional formed wire'),
        ('LatchWellOuterFraction','0.14','P - diagram/photo estimate','First well in each leaf, fraction from its left edge in outside view'),
        ('LatchWellInnerFraction','0.74','P - diagram/photo estimate','Second well in each leaf, fraction from its left edge in outside view'),
        ('DoorStopBottom',14.0,'P - photo estimate','Corner stop lower flange above floor'),
        ('DoorStopHeight',1.6,'P - photo estimate','Supported stop bracket; local shape estimate'),
        ('LampBracketOffset',6.1,'I - same-family inference','Low offset end lamp iron; selected-wagon ends incompletely covered'),
        ('EndFixingDiameter',0.28,'M/P - estimate','Corner/end fascia supported fixing head allowance'),
        ('RailfreightBandBottom',34.8,'P - photo estimate','Paint only; livery record supplies evidence/uncertainty'),
    ]


def build_body(base_builder):
    B=BodyBuilder(base_builder.d,base_builder.g,base_builder.p)
    parent=[]
    for s in (-1,1):
        parent.append(B.box('VCA_SideSkin'+str(s),'$FrameLength','$WallThickness','$RoofCrown-$FloorHeight',
            '-$FrameLength/2','$BodyWidth/2-$WallThickness' if s>0 else '-$BodyWidth/2','$FloorHeight'))
        parent.append(B.box('VCA_EndSkin'+str(s),'$WallThickness','$BodyWidth','$RoofCrown-$FloorHeight',
            '$FrameLength/2-$WallThickness' if s>0 else '-$FrameLength/2','-$BodyWidth/2','$FloorHeight'))
    cap=B.cyl('VCA_BodyRoofEnvelope','$RoofRadius-$RoofThickness-$JointClearance','$FrameLength+4',
        '-$FrameLength/2-2',0,'$RoofCentreZ',(1,0,0))
    shell=B.common('VCA_CurvedParentShell',B.fuse('VCA_FourWallParent',parent),cap)
    ribs=[];tools=[];fittings=[];fields=[];well_regions=[]
    # U increases rightwards when seen from outside. The opposite side is an
    # explicit rotational inference, with its own named geometry.
    for s in (-1,1):
        t='L' if s<0 else 'R';m=-s
        def xx(u):return '(%d)*(%s)'%(m,u)
        def global_start(u,w):return xx(str(u)) if m>0 else xx('('+str(u)+')+('+str(w)+')')
        def strip(n,u,w,z,h,rel,projection='0'):
            r='('+str(rel)+')';p='('+str(projection)+')'
            y='$BodyWidth/2-0.025' if s>0 else '-$BodyWidth/2-'+p+'-'+r
            return B.box(n,w,p+'+'+r+'+0.025',h,global_start(u,w),y,z)
        panels=[('FixedL','-$FrameLength/2+$CornerPostWidth','($FrameLength-$DoorSpan)/2-$CornerPostWidth',False),
                ('DoorL','-$DoorSpan/2','$DoorSpan/2',True),
                ('DoorR','0','$DoorSpan/2',True),
                ('FixedR','$DoorSpan/2','($FrameLength-$DoorSpan)/2-$CornerPostWidth',False)]
        sites=[]
        for name,u,w,door in panels:
            p='$DoorProjection' if door else '0'
            if door:
                ribs.append(strip(t+name+'RaisedLeaf',u,w,'$FloorHeight+0.08','$DoorHeight-0.16','$DoorProjection'))
            for k in range(8):
                ribs.append(strip(t+name+'HorizontalRib'+str(k),'('+u+')+0.10','('+w+')-0.20',
                    '$FloorHeight+$DoorHeight*(0.045+0.12*%d)-$RibHeight/2'%k,'$RibHeight','$DetailRelief',p))
            for pos,z in [('Bottom','$FloorHeight+0.16'),('Top','$FloorHeight+$DoorHeight-0.30')]:
                ribs.append(strip(t+name+pos+'Frame','('+u+')+0.08','('+w+')-0.16',z,0.30,'$DetailRelief+0.04',p))
            # Fine fixing columns, not extra doors. Three internal columns per
            # panel are regularised from the clear same-design photograph.
            for frac in (.25,.5,.75):
                line='('+u+')+('+w+')*%g'%frac
                ribs.append(strip(t+name+'FinePanelSeam'+str(frac),'('+line+')-0.028',0.056,
                    '$FloorHeight+0.45','$DoorHeight-0.90',0.028,p))
                for j in range(24):
                    sites.append((xx(line),'$FloorHeight+0.70+($DoorHeight-1.40)*%d/23'%j,'$FixingDiameter',door,'Panel'))
            rows=[('$FloorHeight+0.30','Border'),('$FloorHeight+$DoorHeight-0.24','Border')]
            rows += [('$FloorHeight+$DoorHeight*(0.045+0.12*%d)'%j,'Rib') for j in range(8)]
            for z,level in rows:
                for j in range(30):
                    sites.append((xx('('+u+')+0.48+(('+w+')-0.96)*%d/29'%j),z,'$FixingDiameter',door,level))
        for u in ('-$DoorSpan/2','0','$DoorSpan/2'):
            ribs.append(strip(t+'DoorStile'+str(len(ribs)),'('+u+')-0.18',0.36,'$FloorHeight+0.05','$DoorHeight-0.10',0.24,'$DoorProjection'))
            y='$BodyWidth/2+$DoorProjection-$DoorJointDepth' if s>0 else '-$BodyWidth/2-$DoorProjection-0.6'
            tools.append(B.box(t+'DoorJoint'+str(len(tools)),'$DoorJointGap','$DoorJointDepth+0.6','$DoorHeight-0.32',
                '('+xx(u)+')-$DoorJointGap/2',y,'$FloorHeight+0.16'))
        for e in (-1,1):
            u='-$FrameLength/2' if e<0 else '$FrameLength/2-$CornerPostWidth'
            ribs.append(strip(t+'CornerPost'+str(e),u,'$CornerPostWidth','$FloorHeight','$DoorHeight+0.55',0.24))
        # Full-length runners are needed for the two central leaves to travel
        # over fixed outer panels. They are not additional operating leaves.
        ribs.append(strip(t+'UpperRunner','-$FrameLength/2+0.35','$FrameLength-0.7',
            '$FloorHeight+$DoorHeight+0.16',0.44,0.32))
        ribs.append(strip(t+'LowerRunner','-$FrameLength/2+0.35','$FrameLength-0.7',
            '$FloorHeight',0.42,0.46))
        for k,u in enumerate(('-$DoorSpan/2+1.0','-1.0','1.0','$DoorSpan/2-1.0')):
            ribs.append(strip(t+'LowerGuide'+str(k),'('+u+')-0.40',0.8,'$FloorHeight+0.30',0.85,0.36,'$DoorProjection'))
        regions=[]
        for leaf,start in [('A','-$DoorSpan/2'),('B','0')]:
            for k,fraction in enumerate(('$LatchWellOuterFraction','$LatchWellInnerFraction')):
                # Explicit spreadsheet reference preserves the dimensionless
                # fraction while BodyBuilder normalises the length aliases.
                uexpr='('+start+')+$DoorSpan/2*'+B.p.Name+'.'+fraction[1:]
                c=xx(uexpr);left='('+c+')-$LatchWellWidth/2'
                y='$BodyWidth/2+$DoorProjection-$LatchWellDepth' if s>0 else '-$BodyWidth/2-$DoorProjection-0.7'
                tools.append(B.box(t+leaf+'Well'+str(k),'$LatchWellWidth','$LatchWellDepth+0.7','$LatchWellHeight',
                    left,y,'$FloorHeight+$LatchWellBottom'))
                regions.append((B.val(left),B.val(left)+B.val('$LatchWellWidth'),B.val('$FloorHeight+$LatchWellBottom'),B.val('$FloorHeight+$LatchWellBottom+$LatchWellHeight')))
                # Spindle toward right edge of each recess in the outside view.
                sx=xx('('+uexpr+')+$LatchWellWidth/2-0.45')
                face=str(s)+'*($BodyWidth/2+$DoorProjection-$LatchWellDepth-0.025)'
                fittings.append(B.cyl(t+leaf+'Spindle'+str(k),'$LatchShaftDiameter/2','$LatchWellHeight-0.30',
                    sx,str(s)+'*($BodyWidth/2+$DoorProjection-$LatchWellDepth+0.10)','$FloorHeight+$LatchWellBottom+0.15'))
                for j,dz in enumerate((.35,6.0)):
                    fittings.append(B.box(t+leaf+'SpindleSeat%d_%d'%(k,j),0.65,0.25,0.35,
                        '('+sx+')-0.325',str(s)+'*($BodyWidth/2+$DoorProjection-$LatchWellDepth)'+('-0.25' if s<0 else ''),'$FloorHeight+$LatchWellBottom+%g'%dz))
                def pt(du,dz):return (xx('('+uexpr+')+('+du+')'),'$FloorHeight+$LatchWellBottom+'+str(dz))
                points=[pt('-$LatchWellWidth/2+0.10',.70),pt('-0.65',.70),pt('0.10',1.06),
                        pt('$LatchWellWidth/2-0.12',1.06),pt('$LatchWellWidth/2-0.12',1.40),
                        pt('0.01',1.40),pt('-0.75',1.04),pt('-$LatchWellWidth/2+0.10',1.04)]
                fittings.append(side_profile(B,t+leaf+'CrankedOperatingLever'+str(k),points,s,face,0.34))
                fittings.append(B.cyl(t+leaf+'LatchPivot'+str(k),0.34,0.36,sx,face,'$FloorHeight+$LatchWellBottom+1.22',(0,s,0)))
                # Supported slotted keeper; a real through gap in local bracket,
                # backed by the solid well so no trapped resin volume exists.
                keyx=xx('('+uexpr+')-0.45')
                ky=str(s)+'*($BodyWidth/2+$DoorProjection-$LatchWellDepth-0.025)'+('-0.25' if s<0 else '')
                keeper=B.box(t+leaf+'KeeperBlank'+str(k),0.50,0.30,1.70,'('+keyx+')-0.25',ky,'$FloorHeight+$LatchWellBottom+0.20')
                slot=B.box(t+leaf+'KeeperSlot'+str(k),0.18,0.65,0.45,'('+keyx+')-0.09',
                    str(s)+'*($BodyWidth/2+$DoorProjection-$LatchWellDepth)'+('-0.40' if s<0 else '-0.20'),'$FloorHeight+$LatchWellBottom+1.32')
                fittings.append(B.cut(t+leaf+'SlottedKeeper'+str(k),keeper,slot))
        for isdoor in (False,True):
            for level,extra in [('Panel','0.028'),('Rib','$DetailRelief'),('Border','$DetailRelief+0.04')]:
                pts=[a[:3] for a in sites if a[3]==isdoor and a[4]==level and not any(x0-.22<=B.val(a[0])<=x1+.22 and z0-.22<=B.val(a[1])<=z1+.22 for x0,x1,z0,z1 in regions)]
                face=str(s)+'*($BodyWidth/2-0.025)'
                relief='$FixingRelief+0.025+('+extra+')'+('+$DoorProjection' if isdoor else '')
                field=fixing_field(B,t+('Door' if isdoor else 'FixedPanel')+level+'FixingField',pts,s,face,relief)
                note(field,'CountQualification','Three internal vertical rows; heads on eight horizontal ribs and top/bottom borders. About30heads per row regularises the photograph. Exact fixing count/type and hidden sites remain unresolved.')
                fields.append(field)
        well_regions+=regions
    detailed=B.fuse('VCA_ParentAndPanelFrames',[shell]+ribs)
    substrate=B.cut('VCA_RecessedDoorWellsAndJoints',detailed,B.fuse('VCA_AllSideCutters',tools))
    # Plain ends: no VDA intermediate external posts or cupboard hinges.
    for e in (-1,1):
        t='A' if e<0 else 'B';face='$FrameLength/2-0.025' if e>0 else '-$FrameLength/2-0.15'
        for s in (-1,1):
            y='$BodyWidth/2-0.65' if s>0 else '-$BodyWidth/2'
            fittings.append(B.box(t+'EndCornerStrap'+str(s),0.175,0.65,'$DoorHeight+0.5',face,y,'$FloorHeight'))
            for k in range(12):
                fittings.append(B.cyl(t+'EndCornerHead%d_%d'%(s,k),'$EndFixingDiameter/2','$FixingRelief+0.03',
                    '$FrameLength/2+0.12' if e>0 else '-$FrameLength/2-0.12',str(s)+'*($BodyWidth/2-0.32)',
                    '$FloorHeight+0.9+($DoorHeight-1.8)*%d/11'%k,(e,0,0)))
        r='$RoofRadius-$RoofThickness-$JointClearance'
        outer=B.cyl(t+'EndArchOuter',r,0.175,face,0,'$RoofCentreZ',(1,0,0))
        inner=B.cyl(t+'EndArchInner','('+r+')-0.42',0.6,'('+face+')-0.20',0,'$RoofCentreZ',(1,0,0))
        clip=B.box(t+'EndArchClip',1,'$BodyWidth',10,'('+face+')-0.3','-$BodyWidth/2','$RoofCrown-9')
        fittings.append(B.common(t+'PlainEndTopStrap',B.cut(t+'EndArchRing',outer,inner),clip))
        # High projection is a door stop, low offset fitting is the lamp iron.
        by=str(e)+'*($BodyWidth/2-0.7)'
        fittings.append(B.box(t+'DoorStopBack',0.45,1.1,'$DoorStopHeight',face,'('+by+')-0.55','$FloorHeight+$DoorStopBottom'))
        fx='$FrameLength/2+0.1' if e>0 else '-$FrameLength/2-0.9'
        for k,z in enumerate(('$FloorHeight+$DoorStopBottom','$FloorHeight+$DoorStopBottom+$DoorStopHeight-0.28')):
            fittings.append(B.box(t+'DoorStopFlange'+str(k),0.8,1.1,0.28,fx,'('+by+')-0.55',z))
        ly=str(-e)+'*$LampBracketOffset'
        fittings.append(B.box(t+'LampBack',0.45,0.60,1.7,face,'('+ly+')-0.30','$FloorHeight+0.8'))
        fittings.append(B.box(t+'LampShelf',0.8,0.44,0.22,fx,'('+ly+')-0.22','$FloorHeight+1.15'))
        fittings.append(B.box(t+'LampTongue',0.25,0.40,1.4,'$FrameLength/2+0.65' if e>0 else '-$FrameLength/2-0.9','('+ly+')-0.20','$FloorHeight+1.15'))
    body=B.fuse('VCA_DetailedShellBeforeFixings',[substrate]+fittings)
    # Concealed retained four-M1.6 mounting convention. The VCA-specific shell
    # owns these new feet; neither donor definition is edited.
    pads=[];holes=[]
    for a in (-1,1):
        for s in (-1,1):
            t=('%d_%d'%(a,s)).replace('-','M');cx=str(a)+'*$BodyMountX';cy=str(s)+'*$BodyMountY'
            py='$BodyMountY-2.6' if s>0 else '-$BodyWidth/2+$WallThickness-0.1'
            pads.append(B.box('VCA_MountFoot'+t,7,'$BodyWidth/2-$WallThickness-$BodyMountY+2.7','$BodyMountBossHeight','('+cx+')-3.5',py,'$FloorHeight'))
            holes.append(B.cyl('VCA_MountHole'+t,'$BodyMountClearance/2','$BodyMountBossHeight+0.2',cx,cy,'$FloorHeight-0.1'))
            nut=B.add('Part::Prism','VCA_CaptiveNut'+t);nut.Polygon=6
            B.ex(nut,'Circumradius','($BodyMountNutAF+2*$JointClearance)/sqrt(3)');B.ex(nut,'Height',1.55)
            for axis,v in [('x',cx),('y',cy),('z','$FloorHeight+$BodyMountBossHeight-1.45')]:B.ex(nut,'Placement.Base.'+axis,v)
            holes.append(nut)
    body=B.cut('VCA_MountedBody',B.fuse('VCA_BodyAndFeet',[body]+pads),B.fuse('VCA_MountCutters',holes))
    eaves=[]
    for s in (-1,1):
        inn='$RoofWidth/2-$RoofHemThickness-$JointClearance'
        eaves.append(B.box('VCA_EavesRelief'+str(s),'$FrameLength+4',2,20,'-$FrameLength/2-2',inn if s>0 else '-('+inn+')-2','$RoofCrown-$RoofRise-$RoofHemDrop-$JointClearance'))
    eavetools=B.fuse('VCA_EavesReliefTools',eaves)
    body=B.common('VCA_FinishedSubstrateRoofTrim',B.cut('VCA_SubstrateEavesTrim',body,eavetools),cap)
    fields=[B.cut(f.Name+'ClearOfEaves',f,eavetools) for f in fields]
    body=B.fuse('VCA_BodyShell',[body]+fields)
    note(body,'Prototype','VCA standard production: two central sliding leaves and two fixed outer side panels per side. Plain ends; no VDA cupboard pairs, hinges or external end-post grid.')
    note(body,'Manufacturing','Open top and bottom. Closed cosmetic doors. Native wells, supported handles and regularised fixing fields. Model thicknesses are manufacturing allowances; hidden interior is reduced by thickening and nut feet.')
    parts=[dict(id='01_VCA_Body',object=body,process='resin',description='VCA shell: two central sliding doors, fixed outer panels, plain ends',explode=[0,0,20])]
    # Separate analytic circular roof with positive concealed end locators.
    outer=B.cyl('VCA_RoofOuter','$RoofRadius','$FrameLength+2*$RoofOverhang','-$FrameLength/2-$RoofOverhang',0,'$RoofCentreZ',(1,0,0))
    inner=B.cyl('VCA_RoofInner','$RoofRadius-$RoofThickness','$FrameLength+2*$RoofOverhang+2','-$FrameLength/2-$RoofOverhang-1',0,'$RoofCentreZ',(1,0,0))
    clip=B.box('VCA_RoofClip','$FrameLength+2*$RoofOverhang+1','$RoofWidth',20,'-$FrameLength/2-$RoofOverhang-0.5','-$RoofWidth/2','$RoofCrown-$RoofRise-$RoofThickness-0.5')
    roof=B.common('VCA_RoofArc',B.cut('VCA_RadialRoofShell',outer,inner),clip);bits=[roof]
    for s in (-1,1):
        bits.append(B.box('VCA_RoofHem'+str(s),'$FrameLength+2*$RoofOverhang','$RoofHemThickness','$RoofHemDrop+0.06',
            '-$FrameLength/2-$RoofOverhang','$RoofWidth/2-$RoofHemThickness' if s>0 else '-$RoofWidth/2','$RoofCrown-$RoofRise-$RoofHemDrop'))
    for e in (-1,1):
        xp='$FrameLength/2-$WallThickness-$JointClearance-1' if e>0 else '-$FrameLength/2+$WallThickness+$JointClearance'
        a=B.cyl('VCA_LocatorOuter'+str(e),'$RoofRadius-$RoofThickness+0.08',1,xp,0,'$RoofCentreZ',(1,0,0))
        b=B.cyl('VCA_LocatorInner'+str(e),'$RoofRadius-$RoofThickness-1',1.5,'('+xp+')-0.25',0,'$RoofCentreZ',(1,0,0))
        tr=B.box('VCA_LocatorClip'+str(e),2,'$BodyWidth-2*$WallThickness-2*$JointClearance',10,'('+xp+')-0.5','-($BodyWidth-2*$WallThickness-2*$JointClearance)/2','$RoofCrown-8')
        bits.append(B.common('VCA_RoofLocator'+str(e),B.cut('VCA_LocatorRing'+str(e),a,b),tr))
    roof=B.fuse('VCA_RemovableRoof',bits)
    note(roof,'Section','VCA crown/width sourced from BR VC010A/D;5.59mm arc rise and1.40mm hem from scan trace. Circular approximation; seams not invented. Native cylinder and cuts, not mesh-derived faces.')
    note(roof,'Joint','Concealed curved end ribs: axial clearance per end and radial body clearance controlled by JointClearance. Lift upwards for access; no snap fit assumed.')
    parts.append(dict(id='02_VCA_Roof',object=roof,process='resin',description='VCA arched roof with eaves and positive internal locators',explode=[0,0,48]))
    section=B.box('VCA_ActualRoofJointSample',16,'$BodyWidth+5','$RoofCrown+5','$FrameLength/2-14','-($BodyWidth+5)/2',0)
    for ident,ob,description in [('91_VCA_BodyJointCoupon',body,'Actual end/body section for cured roof-fit trial'),('92_VCA_RoofJointCoupon',roof,'Matching actual roof section for cured roof-fit trial')]:
        c=B.common(ident,ob,section)
        parts.append(dict(id=ident,object=c,process='resin',description=description,coupon=True,explode=[0,0,0]))
    return parts


def build_resin_coupon(base_builder):
    B=BodyBuilder(base_builder.d,base_builder.g,base_builder.p)
    blank=B.box('VCA_DetailCouponBase',30,15,1.2,-15,-7.5,0);bits=[blank]
    for i,(rel,wall) in enumerate(((.08,.25),(.12,.35),(.16,.45),(.20,.55))):
        x=-13+i*7
        bits.append(B.box('VCA_CouponRib'+str(i),5,.18,rel,x,-5,1.19))
        bits.append(B.cyl('VCA_CouponHead'+str(i),.11,rel+.02,x+2,-3,1.18))
        bits.append(B.box('VCA_CouponWall'+str(i),5,wall,3,x,0,1.19))
        for j in range(i+1):bits.append(B.cyl('VCA_CouponIndex%d_%d'%(i,j),.25,.20,x+j*.8,5,1.19))
    ob=B.fuse('VCA_ResinDetailCoupon',bits)
    note(ob,'Trial','Columns1-4: relief0.08/0.12/0.16/0.20 mm, wall0.25/0.35/0.45/0.55 mm. Print/support/cure as intended shell. No demonstrated minimum claimed.')
    return dict(id='90_VCA_ResinDetailCoupon',object=ob,process='resin',description='Supported relief and fine-wall comparison coupon',coupon=True,explode=[0,0,0])
