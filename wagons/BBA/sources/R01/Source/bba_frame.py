"""Native BB001B frame; works GA not recovered, local sections labelled inferred."""
import FreeCAD as App
from native import xz_solid,yz_solid,note

COLOUR=(0.11,0.12,0.13)

def build_frame(B):
    out=[]
    def reg(id,o,proc,desc,expl,colour=COLOUR):
        note(o,'Evidence','BR BB001B issue2 principal dimensions; Colin Craig1999 calibrated side profile. Inner transverse structure partly inferred. All thicknesses are model manufacturing values.')
        out.append(dict(id=id,object=o,process=proc,description=desc,explode=list(expl),colour=list(colour),group='Structural underframe',reference=False))
        return o
    def cut(n,o,tools):return B.cut(n,o,B.fuse(n+'Tools',tools)) if tools else o
    def stations(side=0):
        xs=[-100,-88.84514436,-56.43044619,-34.12073491,34.12073491,56.43044619,88.84514436,100]
        zs=['$SolebarEndBottom','$SolebarBayBottom','$SolebarBayBottom','$SolebarCentreBottom','$SolebarCentreBottom','$SolebarBayBottom','$SolebarBayBottom','$SolebarEndBottom']
        return [(str(x/200)+'*$FrameLength',z) for x,z in zip(xs,zs)]
    lower=stations()
    xinner0='-$FrameLength/2+$HeadstockThickness+$JointAllowance'
    xinner1='$FrameLength/2-$HeadstockThickness-$JointAllowance'
    corelower=[(xinner0,'$SolebarEndBottom+0.3 mm')]+[(x,z+'+0.3 mm') for x,z in lower[1:-1]]+[(xinner1,'$SolebarEndBottom+0.3 mm')]
    # Open FDM ladder: two inner longitudinal I-sections, rather than a solidfloor.
    items=[]
    for si,sign in enumerate([-1,1]):
        yy=str(sign)+'*$CoreBeamY'
        items.append(xz_solid(B,'CoreWeb'+str(si),corelower+[(xinner1,'$CoreTop'),(xinner0,'$CoreTop')],yy+'+$CoreWeb/2','$CoreWeb'))
        items.append(B.box('CoreTopFlange'+str(si),xinner1+'-('+xinner0+')','$CoreFlangeWidth','$CoreFlange',xinner0,yy+'-$CoreFlangeWidth/2','$CoreTop-$CoreFlange'))
        lp=corelower+[(x,'('+z+')+$CoreFlange') for x,z in reversed(corelower)]
        items.append(xz_solid(B,'CoreLowerFlange'+str(si),lp,yy+'+$CoreFlangeWidth/2','$CoreFlangeWidth'))
    # Crossmembers have open space between them; stations inferred, pivots sourced.
    cross=[('-$BogieCentres/2','$PivotSeatZ'),('-0.23*$FrameLength','$SolebarCentreBottom+2.1 mm'),('-0.12*$FrameLength','$SolebarCentreBottom+1.1 mm'),('0 mm','$SolebarCentreBottom+1.1 mm'),('0.12*$FrameLength','$SolebarCentreBottom+1.1 mm'),('0.23*$FrameLength','$SolebarCentreBottom+2.1 mm'),('$BogieCentres/2','$PivotSeatZ')]
    corecuts=[]
    for k,(xx,zz) in enumerate(cross):
        width='$FrameWidth-2*$SolebarFlangeWidth-0.12 mm'
        items.append(B.box('CrossWeb'+str(k),0.8,width,'$CoreTop-('+zz+')',xx+'-0.4 mm','-('+width+')/2',zz))
        items.append(B.box('CrossBottomFlange'+str(k),2.4,width,0.5,xx+'-1.2 mm','-('+width+')/2',zz))
        if True:
            corecuts.append(B.cyl('AirRouteThrough'+str(k),0.45,3.0,xx+'-1.5 mm',9.0,'$CoreTop-1.4 mm',(1,0,0)))
    # End connections and hidden fasciamating tabs carry no prototype claim.
    for s in [-1,1]:
        xx=('$FrameLength/2-$HeadstockThickness-3.2 mm') if s>0 else '-$FrameLength/2+$HeadstockThickness+$JointAllowance'
        items.append(B.box('EndMountBridge'+str(s),3.05,'$FrameWidth-2*$SolebarFlangeWidth-0.12 mm',2.0,xx,'-$FrameWidth/2+$SolebarFlangeWidth+0.06 mm','$CoreTop-2 mm'))
        corecuts.append(B.cyl('EndAirPipeClear'+str(s),0.45,6.5,('-$FrameLength/2-0.5 mm' if s<0 else '$FrameLength/2-6 mm'),9.0,'$CoreTop-1.4 mm',(1,0,0)))
        # Two tabs project into headstock sockets; no interference due to clearancedcuts.
        for y in [-8,8]:
            xt=('$FrameLength/2-$HeadstockThickness-0.5 mm') if s>0 else '-$FrameLength/2+$HeadstockThickness-0.65 mm'
            items.append(B.box('HeadstockTongue'+str(s)+str(y),1.15,2.2,1.2,xt,y-1.1,'$CoreTop-1.6 mm'))
    # Fullframe mounts and three-pointbody supports.
    for s in [-1,1]:
        xx=str(s)+'*$BogieCentres/2'
        items.append(B.box('BodyBolster'+str(s),5.2,20.0,'$CoreTop-$PivotSeatZ',xx+'-2.6 mm',-10.0,'$PivotSeatZ'))
        # Bore to accept independent screw-retained shouldered pivot bush.
        corecuts.append(B.cyl('BogieAirPipeClear'+str(s),0.45,5.7,xx+'-2.85 mm',9.0,'$CoreTop-1.4 mm',(1,0,0)))
        corecuts.append(B.cyl('PivotMountThrough'+str(s),'$BodyPivotPilot/2',7.0,xx,0,'$PivotSeatZ-0.5 mm'))
        if s<0:
            # A: lateral support pads with a centre relief, permitting pitch.
            corecuts.append(B.box('PivotASeatRelief',5.6,13.0,0.25,xx+'-2.8 mm',-6.5,'$PivotSeatZ-0.02 mm'))
            for yy in [-8,8]:
                items.append(B.cyl('PivotALoadPad'+str(yy),1.8,0.25,xx,yy,'$PivotSeatZ-0.25 mm'))
        # B has flat14.8mm centralcontact; sidebearers are0.25mm lower.
        corecuts.append(B.cyl('PivotFlangeRecess'+str(s),2.65,0.8 if s<0 else 0.55,xx,0,'$PivotSeatZ-0.05 mm'))
    # Resin fascias locate in twelve hidden rectangular tongues.
    for xx in [-78,-50,-24,24,50,78]:
        for side in [-1,1]:
            y0=('$FrameWidth/2-$SolebarFlangeWidth-0.20 mm') if side>0 else '-$FrameWidth/2+$SolebarFlangeWidth-0.80 mm'
            # Ties connect to existing long innerflanges above the runninggear.
            items.append(B.box('TongueTie'+str(xx)+str(side),2.2,'$FrameWidth/2-$CoreBeamY-$CoreFlangeWidth/2-$SolebarFlangeWidth+0.8 mm',0.7,
               str(xx)+' mm-1.1 mm',('$CoreBeamY+$CoreFlangeWidth/2-0.1 mm') if side>0 else '-$FrameWidth/2+$SolebarFlangeWidth-0.7 mm','$CoreTop-0.7 mm'))
    for end in [-1,1]:
        for yy in [-9,9]:
            xi='-$FrameLength/2+$HeadstockThickness' if end<0 else '$FrameLength/2-$HeadstockThickness-2.8 mm'
            corecuts.append(B.box('ResinShelfReserve'+str(end)+str(yy),'2.8 mm+2*$JointAllowance','4.4 mm+2*$JointAllowance','1.2 mm+2*$JointAllowance',xi+'-$JointAllowance',str(yy)+' mm-2.2 mm-$JointAllowance','$SolebarTop-1.2 mm-$JointAllowance'))
    corecuts.append(B.cyl('ReservoirBranchPassage',0.35,14.0,22.9,-7.0,16.5,(0,1,0)))
    core=reg('UF01_Open_Structural_Core',cut('OpenLadderChassis',B.fuse('CoreMembers',items),corecuts),'FDM','Open inner I-beams, transverse members and three-point bogie supports',(0,0,-16))
    note(core,'Manufacturing','One-piece X1C functionalcore. No chassis seam. Long visible resin solebars split with hidden registration to this core.0.2mmnozzle0.08mmlayerstartingprofile only.')
    # Visible outersolebars: four resinparts. Baseline seam beneath centraldeckrib.
    for side in [-1,1]:
      for half in [-1,1]:
        tag=('L' if side<0 else 'R')+('A' if half<0 else 'B')
        if half<0:
            pts=lower[:4]+[('-$FasciaGap/2','$SolebarCentreBottom')]
            x0='-$FrameLength/2';x1='-$FasciaGap/2'
        else:
            pts=[('$FasciaGap/2','$SolebarCentreBottom')]+lower[4:]
            x0='$FasciaGap/2';x1='$FrameLength/2'
        youter='$FrameWidth/2' if side>0 else '-$FrameWidth/2+$SolebarWeb'
        web=xz_solid(B,'SolebarWeb'+tag,pts+[(x1,'$SolebarTop'),(x0,'$SolebarTop')],youter,'$SolebarWeb')
        yf='$FrameWidth/2' if side>0 else '-$FrameWidth/2+$SolebarFlangeWidth'
        pp=[web,B.box('SolebarUpperFlange'+tag,x1+'-('+x0+')','$SolebarFlangeWidth','$SolebarFlange',x0,
              '$FrameWidth/2-$SolebarFlangeWidth' if side>0 else '-$FrameWidth/2','$SolebarTop-$SolebarFlange')]
        lip=pts+[(x,'('+z+')+$SolebarFlange') for x,z in reversed(pts)]
        pp.append(xz_solid(B,'SolebarLowerFlange'+tag,lip,yf,'$SolebarFlangeWidth'))
        # Innerreinforcement atcrossmembers, subtleouterweldbeads not arbitraryrivets.
        for xx in ([-78,-50,-24] if half<0 else [24,50,78]):
            bottom='$SolebarBayBottom' if abs(xx)>56.5 else ('$SolebarCentreBottom+2 mm' if abs(xx)>34.2 else '$SolebarCentreBottom')
            pp.append(B.box('InternalStiffener'+tag+str(xx),0.4,'$SolebarFlangeWidth','$SolebarTop-('+bottom+')',str(xx)+' mm-0.2 mm',
               '$FrameWidth/2-$SolebarFlangeWidth' if side>0 else '-$FrameWidth/2',bottom))
        tools=[]
        for xx in ([-78,-50,-24] if half<0 else [24,50,78]):
            tools.append(B.box('FasciaTongueSeat'+tag+str(xx),'2.2 mm+2*$JointAllowance','0.80 mm+$JointAllowance','0.7 mm+$JointAllowance',str(xx)+' mm-1.1 mm-$JointAllowance',
                '$FrameWidth/2-$SolebarFlangeWidth-$JointAllowance' if side>0 else '-$FrameWidth/2+$SolebarFlangeWidth-0.8 mm', '$SolebarTop-0.7 mm-$JointAllowance'))
        # Exactheadstock overlap isremoved: solebar ends areexternalweb; coreclearinside.
        o=reg('UF02_Solebar_'+tag,cut('Solebar'+tag,B.fuse('SolebarBlank'+tag,pp),tools),'RESIN','Deep-centre fish-belly solebar with raised bogie bays',(half*7,side*10,0))
        note(o,'Joint','Centre seam0.15mmTOTAL. Hidden FDMtongue allowance0.15mmPER SIDE; physicallyNOTRUN.')
    # Resinheadstocks andendfixingseats. Independentends permitdifferentdetailandmarkings.
    for end in [-1,1]:
        tag='A' if end<0 else 'B'
        xx='-$FrameLength/2' if end<0 else '$FrameLength/2-$HeadstockThickness'
        z0='$SolebarTop-$HeadstockDepth'
        pp=[B.box('HeadstockBlank'+tag,'$HeadstockThickness','$FrameWidth-2*$SolebarWeb-2*$JointAllowance','$HeadstockDepth',xx,
             '-$FrameWidth/2+$SolebarWeb+$JointAllowance',z0)]
        for yy in [-9,9]:
            #Inboardendframe shelf belowplateplane, not visible through notch.
            xi='-$FrameLength/2+$HeadstockThickness' if end<0 else '$FrameLength/2-$HeadstockThickness-2.8 mm'
            pp.append(B.box('EndFrameShelf'+tag+str(yy),2.8,4.4,1.2,xi,yy-2.2,'$SolebarTop-1.2 mm'))
        tools=[]
        for side in [-1,1]:
            y0='$FrameWidth/2-$SolebarFlangeWidth-$JointAllowance' if side>0 else '-$FrameWidth/2-0.1 mm'
            tools.append(B.box('HeadstockFlangeRelief'+tag+str(side),'$HeadstockThickness+0.4 mm','$SolebarFlangeWidth+$JointAllowance+0.1 mm','$SolebarFlange+$JointAllowance+0.2 mm',xx+'-0.2 mm',y0,'$SolebarTop-$SolebarFlange-$JointAllowance'))
            # The end flange rises towards the bogie bay. Clear its highest
            # point inside the headstock, retaining JointAllowance vertically
            # and laterally. This concealed fit relief is model engineering.
            rise='($SolebarBayBottom-$SolebarEndBottom)*$HeadstockThickness/(0.0557742782*$FrameLength)'
            tools.append(B.box('HeadstockLowerFlangeRelief'+tag+str(side),
                '$HeadstockThickness+0.4 mm','$SolebarFlangeWidth+$JointAllowance+0.1 mm',
                '$SolebarFlange+$JointAllowance+0.2 mm+'+rise,
                xx+'-0.2 mm',y0,'$SolebarEndBottom-0.2 mm'))
        for y in [-8,8]:
            tools.append(B.box('HeadstockSocket'+tag+str(y),'$HeadstockThickness+0.4 mm','2.2 mm+2*$JointAllowance','1.2 mm+2*$JointAllowance',xx+'-0.2 mm',str(y)+' mm-1.1 mm-$JointAllowance','$SolebarTop-1.6 mm-$JointAllowance'))
        for yy in ['-$BufferSpacing/2','$BufferSpacing/2']:
            tools.append(B.cyl('BufferSpigotSeat'+tag+str(len(tools)),'$BufferMountPilot/2+$JointAllowance','$HeadstockThickness+0.4 mm',xx+'-0.2 mm',yy,'$BufferHeight',(1,0,0)))
        tools.append(B.cyl('HeadstockPipeSeat'+tag,0.45,'$HeadstockThickness+0.4 mm',xx+'-0.2 mm',9.0,'$CoreTop-1.4 mm',(1,0,0)))
        tools.append(B.box('DrawhookSlot'+tag,'$HeadstockThickness+0.4 mm',1.0,1.4,xx+'-0.2 mm',-0.5,'$BufferHeight-0.7 mm'))
        for yy in [-9,9]:
            xi='-$FrameLength/2+$HeadstockThickness+0.6 mm' if end<0 else '$FrameLength/2-$HeadstockThickness-2.2 mm'
            tools.append(B.box('EndTabSlot'+tag+str(yy),'$EndJointTabDepth+2*$JointAllowance','$EndJointTabWidth+2*$JointAllowance',1.45,
                          xi+'-$JointAllowance',str(yy)+' mm-$EndJointTabWidth/2-$JointAllowance','$SolebarTop-1.4 mm'))
        o=reg('UF03_Headstock_'+tag,cut('Headstock'+tag,B.fuse('HeadstockMounts'+tag,pp),tools),'RESIN','Buffer/coupling beam with hidden end-frame registration',(end*12,0,0))
        note(o,'Manufacturing','Concealed upper/lower flange reliefs provide JointAllowance0.15mm PER SIDE laterally and0.15mm VERTICAL clearance above the rising lower flange. No prototype cut-out is claimed.')
    # Separate shoulderedbushes protectbogiepivot bearing andprovidehardstop.
    for end in [-1,1]:
        xx=str(end)+'*$BogieCentres/2';tag='A' if end<0 else 'B'
        lift='0.25 mm' if end<0 else '0 mm'
        shoulder='$BogieBolsterThickness+1.4 mm+$PivotAxialPlay'
        pp=[B.cyl('PivotShoulder'+tag,'$BodyPivotShoulder/2',shoulder+'+'+lift,xx,0,'$PivotSeatZ-('+shoulder+')'),
            B.cyl('PivotCollar'+tag,2.5,0.5,xx,0,'$PivotSeatZ+'+lift)]
        o=cut('ShoulderedBush'+tag,B.fuse('PivotBushBlank'+tag,pp),[B.cyl('PivotBushScrew'+tag,'$BodyPivotClearance/2',5.0,xx,0,'$PivotSeatZ-4.0 mm')])
        reg('UF04_Pivot_Bush_'+tag,o,'FDM','Replaceable shouldered pivot bush, M1.6 screw from below',(end*3,0,-10))
    return out
