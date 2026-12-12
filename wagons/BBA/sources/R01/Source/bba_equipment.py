"""Independent, explicitly reconstructed air equipment and model coupling parts.

The works pipe/equipment arrangement has not been recovered. These source
definitions are marked provisional and can be replaced without changing the
structural frame. Bought wire is a reference, never a resin print instruction.
"""
import math
import FreeCAD as App
from native import note

BLACK=(.12,.13,.14)

def build_equipment(B):
    out=[]
    def reg(pid,o,process,desc,exp,group='Brake systems',ref=False,col=BLACK):
        note(o,'Evidence','PROVISIONAL reconstruction. Air disc and hand screw system confirmed by BR diagram; this detailed reservoir, distributor and pipe route has no examined works equipment GA.')
        out.append(dict(id=pid,object=o,process=process,description=desc,explode=list(exp),colour=list(col),group=group,reference=ref))
        return o
    def ball(n,r,x,y,z):
        o=B.add('Part::Sphere',n)
        for k,v in [('Radius',r),('Placement.Base.x',x),('Placement.Base.y',y),('Placement.Base.z',z)]:B.ex(o,k,v)
        return o
    # Central reservoir sits between the two long beams. Carrier legs meet the
    # inner beam faces at +/-5 mm without occupying the running-gear envelope.
    tank=[B.cyl('ReservoirShell',1.8,9,5.5,0,12.6,(1,0,0)),
          ball('ReservoirCapA',1.8,5.5,0,12.6),ball('ReservoirCapB',1.8,14.5,0,12.6)]
    for xx in [6.0,14.0]:
        tank.append(B.torus('ReservoirBand'+str(xx),1.80,.16,xx,0,12.6,(1,0,0)))
        tank.append(B.box('TankCrossStrap'+str(xx),.6,10,.5,xx-.3,-5,14.05))
        for sy in [-1,1]:
            tank.append(B.box('TankHanger'+str(xx)+str(sy),.6,.5,3.2,xx-.3,-5 if sy<0 else 4.5,14.05))
            tank.append(B.cyl('TankHangerBolt'+str(xx)+str(sy),.28,.15,xx,sy*4.6,17.1))
    tank.append(B.cyl('TankDrainStem',.25,.8,10,0,10.1))
    tank.append(B.box('TankDrainHandle',1.1,.35,.35,9.45,-.175,10.15))
    reg('BK01_Air_Reservoir',B.fuse('AirReservoirAndCarriers',tank),'RESIN','Domed air reservoir, two carrier straps and drain; size and central mounting provisional',(0,0,-14))
    # One distributor installation, deliberately not mirrored to the other side.
    valve=[B.box('DistributorBody',3.5,2.6,2.6,-15,-10.5,12.8),
           B.cyl('DistributorCover',1.2,.65,-13.25,-10.5,14.1,(0,-1,0)),
           B.box('DistributorSupport',4.5,4.5,.55,-15.5,-10.5,15.2),
           B.box('DistributorUpright',4.5,.5,2.1,-15.5,-6.5,15.2)]
    for xx in [-14.6,-11.9]:
        for zz in [13.25,14.95]:valve.append(B.cyl('DistributorBolt'+str(xx)+str(zz),.2,.3,xx,-10.5,zz,(0,-1,0)))
    reg('BK02_Distributor',B.fuse('DistributorAssembly',valve),'RESIN','Single air distributor and bracket; location inferred and separately editable',(0,-12,-10))
    # Long air line: straight 0.5 mm metal wire through dedicated frame holes.
    main=B.cyl('BrakePipeWire','$AirPipeDiameter/2','$FrameLength',
               '-$FrameLength/2',9,'$CoreTop-1.4 mm',(1,0,0))
    reg('BK03_Main_Air_Pipe',main,'WIRE','0.5 mm wire; nominal straight length200mm baseline, trim to fitted end cocks; route through0.9mm drilled/preserved holes',(0,0,-5),ref=True,col=(.32,.30,.25))
    # Short disconnected runs represent separately formed wires; fittings are
    # supported by the reservoir/distributor and should be fitted after painting.
    branch=[B.cyl('TankBranchX',.175,7.0,15.9,0,12.6,(1,0,0)),
            B.cyl('TankBranchZ',.175,3.9,22.9,0,12.6),
            B.cyl('TankBranchY',.175,8.75,22.9,0,16.5,(0,1,0))]
    for n,p in enumerate([(22.9,0,12.6),(22.9,0,16.5)]):branch.append(ball('TankBranchBend'+str(n),.175,*p))
    reg('BK04_Reservoir_Pipe',B.fuse('ReservoirBranchWire',branch),'WIRE','0.35 mm formed wire, provisional route; bend to final fitted equipment',(0,0,-7),ref=True,col=(.32,.30,.25))
    for end in [-1,1]:
        tag='A' if end<0 else 'B';h=str(end)+'*$FrameLength/2'
        # End cock and hose stay inside the buffer projection. Rubber pipe shape
        # is an indicative static hung envelope; no claimed flexibility in CAD.
        pp=[B.cyl('EndCockBody'+tag,.48,1.2,h,9,'$CoreTop-1.4 mm',(end,0,0)),
            B.box('EndCockHandle'+tag,.30,1.8,.30,h+(' +0.5 mm' if end>0 else ' -0.8 mm'),8.1,'$CoreTop-0.8 mm')]
        pp.append(B.cyl('EndCockHandleStem'+tag,.15,.7,h+(' +0.65 mm' if end>0 else ' -0.65 mm'),9,'$CoreTop-1.4 mm'))
        reg('BK05_End_Cock_'+tag,B.fuse('EndCock'+tag,pp),'RESIN','Single brake-pipe angle cock; exact handedness remains unverified',(end*17,0,-3))
        # Several native circular segments and spherical elbow envelopes, all
        # genuinely connected, preserve editable wire dimensions.
        x=h+(' +1.0 mm' if end>0 else ' -1.0 mm')
        # A 0.30mm inboard routing adjustment clears the rectangular buffer
        # base's bolt heads while retaining insertion in the angle cock.
        hose=[B.cyl('HoseDrop'+tag,.30,5.0,x,8.7,'$CoreTop-6.2 mm'),
              B.cyl('HoseReturn'+tag,.30,2.0,x,6.7,'$CoreTop-6.2 mm',(0,1,0)),
              ball('HoseElbow'+tag,.30,x,8.7,'$CoreTop-6.2 mm'),
              B.cyl('HoseCouplingHead'+tag,.48,.9,x,6.1,'$CoreTop-6.2 mm',(0,1,0))]
        hose_part=reg('BK06_Hung_Air_Hose_'+tag,B.fuse('HungAirHose'+tag,hose),'WIRE','0.6 mm flexible black wire/rubber tube; cosmetic hung hose and coupling head',(end*19,0,-4),ref=True)
        note(hose_part,'Manufacturing','Indicative hose centreline moved0.30mm INBOARD to clear buffer mounting bolts. Bend bought wire to the installed angle cock; not a measured prototype offset.')
    return out

def build_couplings(B):
    """Two independent native NEM-compatible swing arms, model engineering only."""
    out=[]
    def reg(pid,o,proc,desc,exp,ref=False):
        note(o,'Evidence','MODEL ENGINEERING. NEM362 nominal3.2x1.75x7.1mm opening, top at8.5mm rail datum. Allowance0.10mm PER SIDE. Physical retention and chosen coupler reach NOT RUN.')
        out.append(dict(id=pid,object=o,process=proc,description=desc,explode=list(exp),colour=[.13,.14,.15],group='Buffers and couplings',reference=ref,coupling=True))
        return o
    for end in [-1,1]:
        tag='A' if end<0 else 'B';head=str(end)+'*$FrameLength/2'
        pivot=head+(' -1.8 mm' if end>0 else ' +1.8 mm')
        face=head+('+$BufferProjection+$CouplingFaceOffset' if end>0 else '-$BufferProjection-$CouplingFaceOffset')
        x0=face+'-$CouplingDepth-0.5 mm' if end>0 else face
        # The top of nominal internal space is8.5; added manufacturing clearance
        # extends0.1 above and below. It is not a centre-height convention.
        top='$CouplingTop+$CouplingFit'
        bottom='$CouplingTop-$CouplingHeight-$CouplingFit'
        shell=B.box('NEMSocketBlank'+tag,'$CouplingDepth+0.5 mm','$CouplingWidth+2*$CouplingFit+1.0 mm',
                    '$CouplingHeight+2*$CouplingFit+1.0 mm',x0,'-$CouplingWidth/2-$CouplingFit-0.5 mm',bottom+'-0.5 mm')
        tools=[B.box('NEMSocketCavity'+tag,'$CouplingDepth+0.1 mm','$CouplingWidth+2*$CouplingFit',
               '$CouplingHeight+2*$CouplingFit', x0+(' +0.5 mm' if end>0 else ' -0.1 mm'),
               '-$CouplingWidth/2-$CouplingFit',bottom)]
        # Retaining windows expose the two latch tabs; sample shank needed.
        tools.append(B.box('NEMLatchWindows'+tag,1.3,6,1.2,
                     x0+(' +0.55 mm' if end>0 else ' +$CouplingDepth-1.35 mm'),-3,bottom+'+0.30 mm'))
        sock=B.cut('NEMSocket'+tag,shell,B.fuse('NEMTools'+tag,tools))
        z=bottom+'-0.5 mm'
        armstart=pivot if end>0 else x0+'+$CouplingDepth-0.1 mm'
        armlength='('+x0+')-('+pivot+')+0.6 mm' if end>0 else '('+pivot+')-('+x0+')-$CouplingDepth+0.6 mm'
        arm=B.box('CouplingArmPlate'+tag,armlength,2.8,'$CouplingArmWeb',armstart,-1.4,z)
        ring=B.cyl('CouplingPivotBoss'+tag,2.2,2.0,pivot,0,z)
        union=B.fuse('CouplingArmBlank'+tag,[sock,arm,ring])
        hole=B.cyl('CouplingPivotClearance'+tag,.9,3.0,pivot,0,z+'-0.1 mm')
        obj=reg('CP01_NEM_Swing_Arm_'+tag,B.cut('CouplingSwingArm'+tag,union,hole),'FDM','Serviceable M1.6-retained swingarm; nominal NEM362 socket plus explicit fit clearance',(end*18,0,-12))
        out[-1]['yaw_tag']=tag;out[-1]['pivot_expr']=pivot
        # Separate mounting block bonds below the resin headstock; swingarm remains screw removable.
        ztop='$SolebarTop-$HeadstockDepth';z0=bottom+'+1.65 mm'
        mount=B.box('CouplingMountBlank'+tag,5.0,4.5,ztop+'-($CouplingTop+$CouplingFit+0.75 mm)',pivot+'-2.5 mm',-2.25,'$CouplingTop+$CouplingFit+0.75 mm')
        stem=B.cyl('CouplingMountStem'+tag,1.8,'$CouplingTop+$CouplingFit+0.85 mm-('+z0+')',pivot,0,z0)
        # Top mounting pad meets the headstock underside; a slot clears the cosmetic hook.
        wings=B.box('CouplingMountWings'+tag,4.0,4.5,0.7,pivot+'-2 mm',-2.25,ztop+'-0.7 mm')
        mount=B.cut('CouplingHanger'+tag,B.fuse('CouplingMountBody'+tag,[mount,wings,stem]),
                    B.fuse('CouplingHangerTools'+tag,[B.cyl('CouplingPilot'+tag,.625,8.0,pivot,0,z0+'-0.1 mm'),B.box('HangerDrawhookRelief'+tag,5.4,1.3,3.0,pivot+'-2.7 mm',-.65,'$BufferHeight-1 mm')]))
        reg('CP02_Coupling_Hanger_'+tag,mount,'FDM','Headstock-underface hanger with M1.6 pilot and drawhook relief; fit trial required',(end*10,0,-7))
        # Cosmetic drawhook remains above the NEM mechanism.
        base=B.box('DrawhookBase'+tag,1.7,.65,1.1,head+(' -0.25 mm' if end>0 else ' -1.45 mm'),-.325,'$BufferHeight-0.55 mm')
        hook=B.torus('DrawhookRing'+tag,.7,.25,head+(' +1.3 mm' if end>0 else ' -1.3 mm'),0,'$BufferHeight+.15 mm',(0,1,0))
        reg('CP03_Cosmetic_Drawhook_'+tag,B.fuse('CosmeticDrawhook'+tag,[base,hook]),'RESIN','Supported cosmetic drawhook; no load-bearing screw-link function',(end*24,0,-1))
    return out

def build_body_coupons(B):
    out=[]
    def reg(pid,o,desc):
        note(o,'PhysicalTest','NOT RUN. Print in the intended material and orientation; mark results before adjusting fitted dimensions.')
        out.append(dict(id=pid,object=o,process='RESIN',description=desc,explode=[0,0,0],colour=[.3,.5,.65],group='Verification geometry',reference=False,coupon=True))
    # A single connected ladder with independently labelled slots:0.10/0.15/0.20
    # per-side around a nominal1.5x3mm male endframe tab.
    blank=B.box('HiddenJointCouponBlank',24,12,3,0,0,0);tools=[]
    for j,gap in enumerate([.10,.15,.20]):
        tools.append(B.box('EndTabCouponSlot'+str(j),1.5+2*gap,3+2*gap,3.4,3+j*7,3,-.2))
        for dot in range(j+1):tools.append(B.cyl('JointCouponDot'+str(j)+str(dot),.3,.5,3+j*7+dot*.9,9,2.6))
    reg('Coupon_Hidden_Joints',B.cut('HiddenJointFitCoupon',blank,B.fuse('JointCouponTools',tools)),
        'Three end-tab fits, dots1/2/3 =0.10/0.15/0.20mm PER SIDE; separate male1.5x3mm tab supplied')
    male=B.fuse('JointMaleCoupon',[B.box('JointMaleBase',10,6,1,0,16,0),B.box('JointMaleTab',1.5,3,2.5,4.25,17.5,1)])
    reg('Coupon_Hidden_Joint_Male',male,'Nominal1.5x3mm male end-frame tab on handling base')
    # NEM socket coupon is a direct link to the actual arm, separately printable.
    for tag in ['A']:
        o=B.link('NEMFitCoupon',B.d.getObject('CouplingSwingArm'+tag))
        reg('Coupon_NEM_Socket',o,'Actual baseline NEM swingarm; test latch/retention with selected bought shank')
        out[-1]['process']='FDM'
    return out

def build_fasteners(B):
    """Bought retaining hardware envelopes, individually serviceable from below."""
    out=[]
    def add(pid,o,desc):
        note(o,'HardwareStatus','Nominal M1.6 envelope. Supplier, head style and final screw length are not yet selected. NOT a printable fastener.')
        out.append(dict(id=pid,object=o,process='BOUGHT',description=desc,explode=[0,0,-24],colour=[.5,.52,.54],group='Small fittings',reference=True))
    for end in [-1,1]:
        tag='A' if end<0 else 'B';xx=str(end)+'*$BogieCentres/2'
        top='$PivotSeatZ-$BogieBolsterThickness-1.4 mm-$PivotAxialPlay'
        washer=B.cut('PivotWasher'+tag,B.cyl('PivotWasherBlank'+tag,2.5,.3,xx,0,top+'-0.3 mm'),B.cyl('PivotWasherBore'+tag,.9,.6,xx,0,top+'-0.45 mm'))
        add('HW01_Pivot_Washer_'+tag,washer,'M1.6 washer envelope:5.0mm OD,1.8mm ID,0.30mm thick; top11.45mm gives0.15mm axial freedom')
        screw=B.fuse('PivotScrew'+tag,[B.cyl('PivotScrewHead'+tag,1.5,.9,xx,0,top+'-1.2 mm'),B.cyl('PivotScrewShaft'+tag,.8,6,xx,0,top+'-0.3 mm')])
        slot=B.box('PivotScrewDriverSlot'+tag,.45,3.4,.3,xx+'-0.225 mm',-1.7,top+'-1.25 mm')
        add('HW02_Pivot_Screw_'+tag,B.cut('PivotSlottedScrew'+tag,screw,slot),'M1.6x6 screw envelope;6mm length under head, pilot requires material-specific finishing')
    return out
