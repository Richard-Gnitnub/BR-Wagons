"""Native Holdall body, two removable hoods and independent end structures.

Profile and rib construction are new, using the Touax Sfins 2 family envelope
and inspected 1987/1989/1990 production photographs. They do not certify the
unseen 012-4P 1988 details. Ordinary edits need only standard FreeCAD features.
"""
from native import App, Part, V, note
import math


def parameter_rows():
    return [
      ('HoodWall',1.0,'MANUFACTURING','Normal wall offset; inward reinforcement. Useful trial range 0.9-1.3 mm.'),
      ('RibRelief',.50,'PHOTO INFERENCE','Rib proud of skin, within the stated external envelope.'),
      ('RibWidth',1.10,'PHOTO INFERENCE','Eight recessed bays per hood in inspected production photographs; rib width trial 0.9-1.3 mm.'),
      ('ShoulderZ',3100/76.2,'INFERRED EXTERIOR','Outside lower shoulder bend above rail; derived from later loading envelope and production silhouette.'),
      ('Shoulder2Z',3420/76.2,'INFERRED EXTERIOR','Second roof/profile break above rail.'),
      ('Shoulder2HalfWidth',1195/76.2,'INFERRED EXTERIOR','Half width at second break.'),
      ('Shoulder3Z',3740/76.2,'INFERRED EXTERIOR','Upper roof/profile break above rail.'),
      ('Shoulder3HalfWidth',790/76.2,'INFERRED EXTERIOR','Half width at upper break.'),
      ('HoodBottomOffset',.20,'PHOTO / MANUFACTURING','Hood skirt below nominal floor level.'),
      ('HoodSeamGap',.30,'MANUFACTURING','TOTAL axial clearance at the closed centre seam.'),
      ('HoodEndGap',.20,'MANUFACTURING','Axial clearance PER END to fixed end sheet.'),
      ('EndWall',1.20,'MANUFACTURING','End sheet inward thickness; outer face retained at headstock datum.'),
      ('RailHeight',1.20,'PHOTO INFERENCE','Visible hood top/bottom longitudinal edge beam depth.'),
      ('HoodLipLength',2.0,'MANUFACTURING','Hidden centre overlap insertion, axial length.'),
      ('HoodLipWall',.65,'MANUFACTURING','Hidden overlap normal wall.'),
      ('HoodLipClearance',.20,'MANUFACTURING','Normal clearance PER MATING FACE under the opposite hood.'),
      ('HoodFootLength',5.2,'MANUFACTURING','Hidden screw foot length along wagon.'),
      ('HoodFootHeight',2.60,'MANUFACTURING','Hidden foot above floor; M1.6 nut pocket open at top.'),
      ('HoodFootWidth',3.85,'MANUFACTURING','Foot reaches inwards from side skin; local reinforcement.'),
      ('HoodScrewDiameter',1.80,'MANUFACTURING','TOTAL hole diameter for nominal M1.6 screw; untested.'),
      ('HoodNutAF',3.50,'MANUFACTURING','Pocket across flats; nominal 3.2 mm nut plus 0.15 mm PER FACE.'),
      ('HandwheelDiameter',6.60,'PHOTO INFERENCE','End operating wheels, roughly 503 mm prototype; not a handbrake.'),
      ('HandwheelWire',.40,'MANUFACTURING','Printed rim section diameter; metal replacement preferred if fragile.'),
      ('HandwheelZ',24.0,'PHOTO INFERENCE','End operating-wheel centre above rail.'),
      ('HandwheelY',12.2,'PHOTO INFERENCE','Opposed end operating-wheel stations from centreline.'),
      ('EndChannelDepth',1.05,'PHOTO INFERENCE','Prominent external end framing depth.'),
      ('EndChannelWidth',1.35,'PHOTO INFERENCE','Width of end vertical framing members.'),
      ('DetailRelief',.10,'MANUFACTURING','Fine fastening relief. Physical resolution and survival NOT RUN.'),
      ('RollerDiameter',1.35,'PHOTO INFERENCE','Visible hood guide roller diameter; mechanism not operational.'),
    ]


def expr(B,v):
    return B.expr(v)


def profile(B,name,x,skin=False,bottom=None):
    """Controlled exterior with deliberate shoulder planes, not mesh facets.

    The original E690 section/bend radii were not recovered. The later operator
    section and production end photographs support this low-order section.
    Do not describe the inferred break positions as original drawing dimensions.
    """
    off='$RibRelief' if skin else '0 mm'
    h=f'$BodyWidth/2-({off})'
    z0=bottom if bottom is not None else '$FloorHeight-$HoodBottomOffset'
    z1=f'$ShoulderZ-({off})'
    z2=f'$Shoulder2Z-({off})'
    z3=f'$Shoulder3Z-({off})'
    z4=f'$OverallHeight-({off})'
    w2=f'$Shoulder2HalfWidth-({off})*.55'
    w3=f'$Shoulder3HalfWidth-({off})*.30'
    pts=[(x,f'-({h})',z0),(x,f'-({h})',z1),(x,f'-({w2})',z2),
         (x,f'-({w3})',z3),(x,0,z4),(x,w3,z3),(x,w2,z2),(x,h,z1),(x,h,z0)]
    return B.poly3(name,pts)


def hex_prism(B,name,x,y,z,af,height):
    pts=[]
    for k in range(6):
        a=math.radians(30+60*k)
        pts.append((f'({x})+({af})*{math.cos(a)/math.sqrt(3):.12f}',
                    f'({y})+({af})*{math.sin(a)/math.sqrt(3):.12f}',z))
    return B.extrude(name,B.poly3(name+'_Section',pts),(0,0,1),height)


def build(B):
    out=[]
    frame='$FrameLength'
    start='-$FrameLength/2+$EndWall+$HoodEndGap'
    # Close the construction profile well below the rail plane. Removing that
    # lower band leaves a genuinely open U-shell at the required skirt datum;
    # it cannot leave an accidental thin floor across the hood.
    skinprof=profile(B,'HoodSkinSection',start,True,'-5 mm')
    ribprof=profile(B,'HoodRibEnvelope',start,False,'-5 mm')
    skinband=B.offset('NormalWallBand',skinprof,'-$HoodWall',True)
    span='$FrameLength-2*($EndWall+$HoodEndGap)'
    tube=B.extrude('FullHoodTube',skinband,(1,0,0),span)
    # Remove the mathematical lower closing strip, leaving the full U-shaped
    # shell open below. The open underside gives wash/cure/support access.
    floorcut=B.box('OpenHoodBottom', '$FrameLength+4 mm','$BodyWidth+4 mm',
                   '$FloorHeight-$HoodBottomOffset+1 mm',
                   '-$FrameLength/2-2 mm','-$BodyWidth/2-2 mm',-1)
    open_tube=B.cut('OpenHoodShell',tube,floorcut)
    ribband=B.offset('RibBand',ribprof,'-($RibRelief+.12 mm)',True)
    ribtube=B.extrude('ContinuousRibEnvelope',ribband,(1,0,0),span)
    ribtube=B.cut('OpenRibEnvelope',ribtube,floorcut)
    # Hidden overlaps share the same section. They are a manufacturing joint,
    # not a claim to reproduce the prototype lifting/nesting mechanism.
    neckband=B.offset('OverlapNeckBand',skinprof,'-($HoodWall+$HoodLipClearance+$HoodLipWall)',True)
    necktube=B.extrude('OverlapNeckTube',neckband,(1,0,0),span)
    lipouter=B.offset('OverlapOuterSection',skinprof,'-($HoodWall+$HoodLipClearance)',False)
    lipband=B.offset('OverlapWallBand',lipouter,'-$HoodLipWall',True)
    liptube=B.extrude('OverlapTube',lipband,(1,0,0),span)
    lipbottom=B.box('HiddenOverlapFloorClearance','$FrameLength+4 mm','$BodyWidth+4 mm',
        '$FloorHeight+1.15 mm','-$FrameLength/2-2 mm','-$BodyWidth/2-2 mm',-1)
    necktube=B.cut('OverlapNeckOpen',necktube,lipbottom)
    liptube=B.cut('OverlapOpen',liptube,lipbottom)

    for sign,tag in [(-1,'A'),(1,'B')]:
        x0=start if sign<0 else '$HoodSeamGap/2'
        x1='-$HoodSeamGap/2' if sign<0 else '$FrameLength/2-$EndWall-$HoodEndGap'
        length=f'({x1})-({x0})'
        clip=B.box('Hood'+tag+'_Range',length,'$BodyWidth+3 mm','$OverallHeight+2 mm',x0,'-$BodyWidth/2-1.5 mm',0)
        shell=B.common('Hood'+tag+'_Skin',open_tube,clip)
        additions=[];tools=[]
        for j in range(9):
            # End ribs remain within each half, centre and end seam widths are
            # explicit. Seven intermediate ribs create eight recessed bays.
            xx=f'({x0})+({length})*{j}/8-$RibWidth/2'
            if j==0:xx=x0
            if j==8:xx=f'({x1})-$RibWidth'
            rc=B.box(f'Hood{tag}_RibRange{j}','$RibWidth','$BodyWidth+3 mm','$OverallHeight+1 mm',xx,'-$BodyWidth/2-1.5 mm',0)
            additions.append(B.common(f'Hood{tag}_Rib{j}',ribtube,rc))
        for side in (-1,1):
            yy='$BodyWidth/2-$RibRelief-.08 mm' if side>0 else '-$BodyWidth/2'
            for zz,t in [('$FloorHeight-$HoodBottomOffset','Bottom'),('$ShoulderZ-$RailHeight','Shoulder')]:
                additions.append(B.box(f'Hood{tag}_{side}_{t}Rail',length,'$RibRelief+.08 mm','$RailHeight',x0,yy,zz))
            # Fine continuous guide bead, not an invented row of rivets.
            yb='$BodyWidth/2-.12 mm' if side>0 else '-$BodyWidth/2'
            additions.append(B.box(f'Hood{tag}_GuideBead{side}',length,.09,.16,x0,yb,'$FloorHeight-.08 mm'))
            for frac in (.25,.40):
                cx=f'{sign}*$FrameLength*{frac}'
                cy=f'{side}*($FloorWidth/2-1.8 mm)'
                foot_y='$BodyWidth/2-$RibRelief-$HoodWall-$HoodFootWidth+.10 mm' if side>0 else '-$BodyWidth/2+$RibRelief+$HoodWall-.10 mm'
                foot=B.box(f'Hood{tag}_Foot_{side}_{frac}','$HoodFootLength','$HoodFootWidth','$HoodFootHeight',
                           f'({cx})-$HoodFootLength/2',foot_y,'$FloorHeight')
                additions.append(foot)
                tools.append(B.cyl(f'Hood{tag}_Screw_{side}_{frac}','$HoodScrewDiameter/2','$HoodFootHeight+1 mm',cx,cy,'$FloorHeight-.2 mm'))
                tools.append(hex_prism(B,f'Hood{tag}_Nut_{side}_{frac}',cx,cy,'$FloorHeight+.75 mm','$HoodNutAF','$HoodFootHeight'))
            for j,xx in enumerate([f'({x0})+5 mm',f'({x1})-5 mm']):
                # Roller centre remains above the separate chassis rail.
                roller=B.cyl(f'Hood{tag}_Roller_{side}_{j}','$RollerDiameter/2',.50,xx,
                    '$BodyWidth/2-.50 mm' if side>0 else '-$BodyWidth/2','$FloorHeight+.30 mm',(0,1,0))
                additions.append(roller)
        if tag=='A':
            neckclip=B.box('CentreOverlapNeckRange',1.0,'$BodyWidth+1 mm','$OverallHeight+1 mm','-$HoodLipLength-.9 mm','-$BodyWidth/2-.5 mm',0)
            lipclip=B.box('CentreOverlapLipRange','2*$HoodLipLength','$BodyWidth+1 mm','$OverallHeight+1 mm','-$HoodLipLength','-$BodyWidth/2-.5 mm',0)
            additions += [B.common('CentreOverlapNeck',necktube,neckclip),B.common('CentreOverlapLip',liptube,lipclip)]
        hood=B.fuse('Hood_'+tag,[shell]+additions)
        if tools:hood=B.cut('Hood_'+tag+'_Finished',hood,B.fuse('Hood_'+tag+'_Cutters',tools))
        note(hood,'Evidence','New production-family geometry. Eight bays per hood corroborated in inspected production photographs; 012-4P 1988 image itself inaccessible. Profile breaks and rib sections are inferred.')
        note(hood,'ManufacturingJoint','Closed configuration only. Removable upward after underside M1.6 screws. Centre lip is a model joint; no working lifting/nesting claim.')
        out.append(dict(id='Hood_'+tag,object=hood,process='resin',description='Eight-bay removable hood, '+('hidden centre lip' if tag=='A' else 'female centre interface'),explode=[sign*7,0,36+(tag=='B')*12],provenance='new'))

    for sign,tag in [(-1,'A'),(1,'B')]:
        xbase='-$FrameLength/2' if sign<0 else '$FrameLength/2-$EndWall'
        section=profile(B,'End'+tag+'_Section',xbase,False)
        sheet=B.extrude('End'+tag+'_Sheet',section,(1,0,0),'$EndWall')
        # The below-floor extension integrates the headstock. It does not occupy
        # the chassis-floor volume; the floor stops inward of each end sheet.
        adds=[B.box('End'+tag+'_Headstock','$EndWall','$BodyWidth',
                    '$FloorHeight-$HoodBottomOffset-$BufferHeight+2.0 mm',
                    xbase,'-$BodyWidth/2','$BufferHeight-2.0 mm')]
        outside='-$FrameLength/2-$EndChannelDepth' if sign<0 else '$FrameLength/2-.04 mm'
        depth='$EndChannelDepth+.04 mm'
        # External end frame: two prominent uprights and three lower cross ties.
        for side in (-1,1):
            yy=f'{side}*($BodyWidth*.235)-$EndChannelWidth/2'
            upright=B.box(f'End{tag}_Upright{side}',depth,'$EndChannelWidth',
                         '$OverallHeight-$BufferHeight+2 mm',outside,yy,'$BufferHeight-1.8 mm')
            # Clip the top to the same native envelope.
            trimprof=profile(B,f'End{tag}_TrimProfile{side}',outside,False)
            trim=B.extrude(f'End{tag}_TrimSolid{side}',trimprof,(1,0,0),depth)
            upper=B.common(f'End{tag}_ClippedUpright{side}',upright,trim)
            lower=B.box(f'End{tag}_LowerUpright{side}',depth,'$EndChannelWidth',
                        '$FloorHeight-$HoodBottomOffset-$BufferHeight+1.8 mm',outside,yy,'$BufferHeight-1.8 mm')
            adds += [upper,lower]
        for j,(zz,hh) in enumerate([('23 mm',.65),('30 mm',.65),('$ShoulderZ-1.1 mm',1.15)]):
            adds.append(B.box(f'End{tag}_Cross{j}',depth,'$BodyWidth',hh,outside,'-$BodyWidth/2',zz))
        # Thin intermediate ties stop at the uprights as in the comparative end.
        for j,zz in enumerate([26.5,33.5]):
            adds.append(B.box(f'End{tag}_InnerCross{j}',depth,'$BodyWidth*.47',.35,outside,'-$BodyWidth*.235',zz))
        # Two integral inward lugs accept removable vertical M1.6 screws.
        cuts=[]
        for side in (-1,1):
            cx=f'{sign}*($FrameLength/2-3.2 mm)'
            cy=f'{side}*9 mm'
            lugx='-$FrameLength/2+$EndWall-.05 mm' if sign<0 else '$FrameLength/2-$EndWall-3.8 mm+.05 mm'
            adds.append(B.box(f'End{tag}_Mount{side}',3.8,4.5,2.2,lugx,f'({cy})-2.25 mm','$FloorHeight'))
            cuts.append(B.cyl(f'End{tag}_MountHole{side}',.9,4,cx,cy,'$FloorHeight-.3 mm'))
            cuts.append(hex_prism(B,f'End{tag}_MountNut{side}',cx,cy,'$FloorHeight+.65 mm','3.5 mm','2 mm'))
            # Provisional printed-buffer locating peg: 1.5 mm nominal in a
            # 1.8 mm diameter bore, 0.15 mm RADIAL allowance.
            cuts.append(B.cyl(f'End{tag}_BufferSocket{side}',.9,'$EndWall+.3 mm',
                '-$FrameLength/2-.1 mm' if sign<0 else '$FrameLength/2-$EndWall-.1 mm',
                f'{side}*$BufferSpacing/2','$BufferHeight',(1,0,0)))
            cuts.append(B.cyl(f'End{tag}_OperatingShaftBore{side}',.325,'$EndWall+.3 mm',
                '-$FrameLength/2-.1 mm' if sign<0 else '$FrameLength/2-$EndWall-.1 mm',
                f'{side}*$HandwheelY','$HandwheelZ',(1,0,0)))
            cuts.append(B.cyl(f'End{tag}_UpperGuideSocket{side}',.40,'$EndWall+$EndChannelDepth+.4 mm',
                '-$FrameLength/2-$EndChannelDepth-.2 mm' if sign<0 else '$FrameLength/2-$EndWall-.2 mm',
                f'{side}*($BodyWidth/2-1.4 mm)','$ShoulderZ-.3 mm',(1,0,0)))
            for edge in (-1,1):
                cuts.append(B.cyl(f'End{tag}_StepSocket_{side}_{edge}',.40,'$EndWall+.3 mm',
                  '-$FrameLength/2-.1 mm' if sign<0 else '$FrameLength/2-$EndWall-.1 mm',
                  f'{side}*($BodyWidth/2-2.2 mm)+{edge}*1.35 mm','12.4 mm',(1,0,0)))
        end=B.fuse('Fixed_End_'+tag,[sheet]+adds)
        end=B.cut('Fixed_End_'+tag+'_Finished',end,B.fuse('End'+tag+'_MountTools',cuts))
        note(end,'Evidence','Separate production-family end. Two uprights, lower cross ties and upper header are supported by 027/082/010 views. Exact 012 end fastening and hidden linkage remain unresolved; both ends constructed separately.')
        out.append(dict(id='Fixed_End_'+tag,object=end,process='resin',description='Separate framed blue end and headstock',explode=[sign*23,0,8],provenance='new'))
        # End lifting/operating wheels are NOT the side-mounted handbrake.
        for side in (-1,1):
            wx=f'{sign}*($FrameLength/2+$EndChannelDepth+.55 mm)'
            wy=f'{side}*$HandwheelY'
            rim_outer=B.cyl(f'End{tag}_WheelRimOuter{side}','$HandwheelDiameter/2','$HandwheelWire',f'({wx})-$HandwheelWire/2',wy,'$HandwheelZ',(1,0,0))
            rim_inner=B.cyl(f'End{tag}_WheelRimInner{side}','$HandwheelDiameter/2-$HandwheelWire','$HandwheelWire+.4 mm',f'({wx})-$HandwheelWire/2-.2 mm',wy,'$HandwheelZ',(1,0,0))
            rim=B.cut(f'End{tag}_WheelRim{side}',rim_outer,rim_inner)
            spoke=B.cyl(f'End{tag}_WheelSpoke{side}','$HandwheelWire/2','$HandwheelDiameter-$HandwheelWire',wx,wy,'$HandwheelZ-$HandwheelDiameter/2+$HandwheelWire/2',(0,0,1))
            hub=B.cyl(f'End{tag}_WheelHub{side}',.25,'$EndChannelDepth+1.55 mm',
                      '-$FrameLength/2-$EndChannelDepth-1.25 mm' if sign<0 else '$FrameLength/2-.30 mm',wy,'$HandwheelZ',(1,0,0))
            wheel=B.fuse(f'End{tag}_OperatingWheel{side}',[rim,spoke,hub])
            out.append(dict(id=f'Operating_Wheel_{tag}_{"L" if side<0 else "R"}',object=wheel,process='resin',description='End hood operating wheel; replaceable fine fitting',explode=[sign*32,side*4,8],provenance='new'))
        # Upper roller/locking blocks are deliberately simple, with no invented
        # unseen working shaft route. Their long shafts are removable metal.
        for side in (-1,1):
            xx='-$FrameLength/2-$EndChannelDepth-1.15 mm' if sign<0 else '$FrameLength/2+$EndChannelDepth+.15 mm'
            cy=f'{side}*($BodyWidth/2-1.4 mm)'
            bracket=B.box(f'End{tag}_GuideBracket{side}',1.0,.8,1.8,xx,f'({cy})-.4 mm','$ShoulderZ-.8 mm')
            bore=B.cyl(f'End{tag}_GuideBracketBore{side}',.325,1.4,f'({xx})-.2 mm',cy,'$ShoulderZ+.5 mm',(1,0,0))
            bracket=B.cut(f'End{tag}_GuideBracketCut{side}',bracket,bore)
            peg=B.cyl(f'End{tag}_GuideBracketPeg{side}',.25,'$EndChannelDepth+.9 mm',
                '-$FrameLength/2-$EndChannelDepth-.5 mm' if sign<0 else '$FrameLength/2-.4 mm',cy,'$ShoulderZ-.3 mm',(1,0,0))
            bracket=B.fuse(f'End{tag}_GuideBracketFinished{side}',[bracket,peg])
            out.append(dict(id=f'Upper_Guide_{tag}_{"L" if side<0 else "R"}',object=bracket,process='resin',description='Replaceable upper guide bracket, pin bore trial',explode=[sign*26,side*5,20],provenance='new'))
        for side in (-1,1):
            yy=f'{side}*($BodyWidth/2-2.2 mm)'
            xx='-$FrameLength/2-1.5 mm' if sign<0 else '$FrameLength/2+.15 mm'
            # Replaceable U step. The unsupported underside dimensions are
            # inferred; the final resin/wire choice needs a physical trial.
            pieces=[B.box(f'End{tag}_StepTread{side}',1.35,3.2,.45,xx,f'({yy})-1.6 mm',8.2)]
            for edge in (-1,1):
                px='-$FrameLength/2-.60 mm' if sign<0 else '$FrameLength/2+.15 mm'
                pieces.append(B.box(f'End{tag}_StepHanger_{side}_{edge}',.45,.45,4.2,px,f'({yy})+{edge}*1.35 mm-.225 mm',8.5))
                pieces.append(B.cyl(f'End{tag}_StepPin_{side}_{edge}',.30,1.0,
                    '-$FrameLength/2-.6 mm' if sign<0 else '$FrameLength/2-.4 mm',
                    f'({yy})+{edge}*1.35 mm',12.4,(1,0,0)))
            step=B.fuse(f'End{tag}_ReplaceableStep{side}',pieces)
            note(step,'Evidence','End steps visible on comparative production wagon; exact dimensions and selected012condition inferred. Two0.6mm pins in0.8mm bores give0.10mm radial clearance.')
            out.append(dict(id=f'End_Step_{tag}_{"L" if side<0 else "R"}',object=step,process='resin',description='Replaceable end step with locating pins',explode=[sign*28,side*6,-3],provenance='new'))
    return out


def coupons(B,components):
    out=[]
    # Exact coupon cuts taken from delivered hood definitions, so the trial
    # follows later wall/interface edits automatically.
    for tag in ['A','B']:
        hood=next(c['object'] for c in components if c['id']=='Hood_'+tag)
        xx='-3.5 mm' if tag=='A' else '$HoodSeamGap/2'
        sl=B.box('Coupon'+tag+'_Slice',3.5,'$BodyWidth+2 mm','$OverallHeight+1 mm',xx,'-$BodyWidth/2-1 mm',0)
        coupon=B.common('Centre_Interface_Coupon_'+tag,hood,sl)
        out.append(dict(id='Coupon_Hood_Interface_'+tag,object=coupon,process='resin',description='Actual hood centre-interface slice; dry fit after cure',coupon=True,explode=[0,0,0],provenance='new'))
    # Panel test retains the native 1mm wall, rib, external edge rail and hood
    # fixing boss. Print it before committing two full long shells.
    hood=next(c['object'] for c in components if c['id']=='Hood_A')
    cut=B.box('Thin_Panel_Coupon_Window',14,8,24,'-$FrameLength*.40-7 mm','-$BodyWidth/2-1 mm','$FloorHeight-1 mm')
    coupon=B.common('Thin_Panel_Coupon',hood,cut)
    out.append(dict(id='Coupon_Thin_Panel_and_Foot',object=coupon,process='resin',description='Actual side panel, rib and foot slice',coupon=True,explode=[0,0,0],provenance='new'))
    wheel=next(c['object'] for c in components if c['id']=='Operating_Wheel_B_R')
    linked=B.link('Coupon_OperatingWheel_ActualDefinition',wheel)
    B.ex(linked,'LinkPlacement.Base.x','-($FrameLength/2+$EndChannelDepth+.55 mm)')
    B.ex(linked,'LinkPlacement.Base.y','-$HandwheelY')
    B.ex(linked,'LinkPlacement.Base.z','-$HandwheelZ+$HandwheelDiameter/2+.55 mm')
    base=B.box('Fine_Operating_Coupon_Base',9,11,.8,-4.5,-5.5,0)
    fine=B.fuse('Fine_Operating_Coupon',[linked,base])
    out.append(dict(id='Coupon_Fine_Operating_Wheel',object=fine,process='resin',description='Actual0.4mm operating-wheel rim/spoke on a small support base',coupon=True,explode=[0,0,0],provenance='new'))
    return out
