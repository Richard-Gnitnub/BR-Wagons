"""OBA R01 native running gear.

All geometry is stock FreeCAD feature geometry with live spreadsheet expressions.
The construction script is not required for normal saved-document recomputes.
Prototype dimensions come from OB001C; small hidden details and bought-hardware
fits remain identified engineering assumptions pending measurements and trials.
"""
import math
import FreeCAD as App
from native import note


def parameter_rows():
    return [
        ('BearingMouthSpacing',22.4,'PROVISIONAL hardware','Total separation of inward-facing bearing flange mouths; adjust after measuring cups.'),
        ('BearingBodyDiameter',2.0,'SUPPLIER nominal','ScaleLink WPY54 body diameter.'),
        ('BearingBodyDepth',2.25,'SUPPLIER nominal','WPY54 body depth, excluding nominal flange.'),
        ('BearingFlangeDiameter',3.15,'SUPPLIER nominal','WPY54 flange diameter.'),
        ('BearingFlangeDepth',0.25,'SUPPLIER nominal','WPY54 flange depth.'),
        ('BearingBoreAllowance',0.05,'PROVISIONAL fit','DIAMETRAL clearance added to nominal bearing body.'),
        ('BearingFlangeAllowance',0.10,'PROVISIONAL fit','DIAMETRAL clearance at flange recess.'),
        ('BearingBlindWall',0.65,'DESIGN','Material beyond bearing body in removable carrier.'),
        ('BearingFlangeDepthClearance',0.05,'PROVISIONAL fit','TOTAL extra depth at flange counterbore.'),
        ('BearingAxialFloat',0.15,'PROVISIONAL hardware','TOTAL axle-tip end float used only for reference-cone envelope.'),
        ('CarrierFixOffsetX',3.3,'DESIGN','Mount axis offset from each axle in positive X.'),
        ('CarrierFixY',12.8,'DESIGN','Absolute transverse position of carrier mount axes.'),
        ('CarrierPilotDiameter',1.35,'PROVISIONAL fit','M1.6 pilot in FDM; test screw retention in chosen material.'),
        ('MountClearanceDiameter',1.8,'PROVISIONAL fit','M1.6 clearance bore,0.20mm diametral over nominal screw.'),
        ('CarrierBaseHeight',4.2,'DESIGN','Bearing block height centred on axle.'),
        ('CarrierBlockLength',4.8,'DESIGN','Bearing block X length.'),
        ('CarrierTowerWidth',3.2,'DESIGN','Mount tower transverse width.'),
        ('CarrierTowerLength',3.4,'DESIGN','Mount tower X length.'),
        ('SpringOuterY',14.58,'PHOTO INFERENCE','Inward Y face of visible positive-side spring/axlebox module.'),
        ('SpringWidth',2.0,'PHOTO / CLEARANCE INFERENCE','Spring pack transverse width, kept inboard of the documented door bangers.'),
        ('SpringSpan',18.0,'PHOTO INFERENCE','Full top-leaf span; four graduated leaves modelled.'),
        ('SpringRise',1.55,'PHOTO INFERENCE','Top-leaf rise at ends; analytic circular approximation to parabolic leaf.'),
        ('SpringBaseZ',9.70,'PHOTO INFERENCE','Bottom of lowest leaf above rail; clear of independently positioned solebar.'),
        ('SpringLeafThickness',0.40,'MANUFACTURING adjustment','Four separated leaves, resin static representation.'),
        ('SpringLeafPitch',0.46,'MANUFACTURING adjustment','Vertical pitch;0.06mm nominal visual relief between leaves.'),
        ('SpringLeafShortening',2.0,'PHOTO INFERENCE','Reduction in full span for each lower leaf.'),
        ('AxleboxLength',3.7,'PHOTO INFERENCE','External cosmetic axlebox X length.'),
        ('AxleboxHeight',3.6,'PHOTO INFERENCE','External cosmetic axlebox height.'),
        ('AxleboxDepth',2.4,'PHOTO INFERENCE','External cosmetic axlebox transverse depth.'),
        ('AxleboxCapDiameter',2.25,'PHOTO INFERENCE','Circular roller-bearing cover.'),
        ('AxleboxCapRelief',0.32,'MANUFACTURING adjustment','Cover protrusion above axlebox face.'),
        ('WheelBackToBack',14.4,'PROVISIONAL hardware','Gibson OO sample must be measured;14.4 envelope from Dapol is not a Gibson guarantee.'),
        ('WheelTreadWidth',2.2,'PROVISIONAL hardware','Unverified bought wheel width; clearance envelope only.'),
        ('WheelFlangeDepth',0.60,'PROVISIONAL hardware','RADIAL flange depth envelope, not measured.'),
        ('WheelFlangeThickness',0.45,'PROVISIONAL hardware','Axial flange thickness envelope, not measured.'),
        ('WheelDiscDiameter',7.2,'PHOTO INFERENCE','Cosmetic wheel-mounted brake-disc reference envelope.'),
        ('WheelDiscThickness',0.25,'PROVISIONAL hardware','Disc relief; not an assertion of Gibson4013 actual geometry.'),
        ('BrakeCaliperOutboardY',9.95,'PHOTO INFERENCE','Calipers are clear of nominal wheel-face envelope.'),
        ('BrakeCrossbeamOffsetX',7.2,'DESIGN clearance','Offset keeps brake bridge clear of wheel envelope.'),
        ('ReservoirX','=-10 mm','UNVERIFIED layout','Independently positioned air reservoir; no mirrored counterpart.'),
        ('ReservoirY',5.0,'UNVERIFIED layout','Reservoir transverse centre.'),
        ('ReservoirZ',11.6,'UNVERIFIED layout','Reservoir centre height.'),
        ('ReservoirLength',10.0,'PHOTO INFERENCE','Reservoir cylindrical length.'),
        ('ReservoirDiameter',3.6,'PHOTO INFERENCE','Reservoir external diameter.'),
        ('CylinderX',12.0,'UNVERIFIED layout','Brake cylinder centre X; independent of reservoir.'),
        ('CylinderY','=-4 mm','UNVERIFIED layout','Brake cylinder centre Y.'),
        ('CylinderZ',11.5,'UNVERIFIED layout','Brake cylinder centre Z.'),
        ('CylinderLength',6.0,'PHOTO INFERENCE','Brake cylinder body length.'),
        ('CylinderDiameter',2.7,'PHOTO INFERENCE','Brake cylinder external diameter.'),
        ('DistributorX','=-1 mm','UNVERIFIED layout','Distributor position independently defined.'),
        ('DistributorY','=-6 mm','UNVERIFIED layout','Distributor position independently defined.'),
        ('DistributorZ',10.9,'UNVERIFIED layout','Distributor lower face.'),
        ('HandbrakeAPivotX',1.2,'UNVERIFIED layout','Side A lever pivot, independently parameterised and clear of the adjacent banger.'),
        ('HandbrakeALength',30.0,'PHOTO INFERENCE','Side A long lever length; no claim of exact linkage footprint.'),
        ('HandbrakeAZ',7.85,'PHOTO / CLEARANCE INFERENCE','Side A lever pivot height; clears the adjacent lower banger foot.'),
        ('HandbrakeBPivotX','=-5 mm','UNVERIFIED layout','Side B independent lever pivot.'),
        ('HandbrakeBLength',27.0,'PHOTO INFERENCE','Side B lever extends in negative X; not copied by mirroring A.'),
        ('HandbrakeBZ',9.0,'PHOTO INFERENCE','Side B independent pivot height.'),
        ('HandbrakeFaceY',17.05,'DESIGN clearance','Absolute lever mid-plane; lies within overall2674mm width.'),
        ('HandbrakeThickness',0.45,'MANUFACTURING adjustment','Resin lever transverse thickness.'),
        ('HandbrakeSlope','4 deg','PHOTO INFERENCE','Long lever drop angle towards handle.'),
        ('BufferPegDiameter',1.8,'DESIGN','Mounting peg diameter; headstock mating hole2.10mm gives0.15mm radial clearance.'),
        ('BufferPegLength',1.3,'DESIGN','Peg engagement inward from headstock outer face.'),
        ('BufferCapRise',0.25,'MANUFACTURING adjustment','Analytic spherical convex cap rise; not increased mesh faceting.'),
        ('BufferFaceBaseThickness',0.40,'MANUFACTURING adjustment','Backing disc under convex buffer face.'),
        ('NEMPivotSetback',10.0,'DESIGN','Pivot X setback from headstock plane.'),
        ('NEMPocketFrontSetback',0.7,'DESIGN','Pocket front X setback from headstock; buffer plane is6.824mm further out.'),
        ('NEMApertureWidth',3.2,'NEM362 nominal','Width before process correction; normative range3.1–3.2mm.'),
        ('NEMApertureHeight',1.75,'NEM362 nominal','Height before process correction; normative range1.70–1.75mm.'),
        ('NEMApertureRoofZ',8.5,'NEM362 datum','Rail top to TOP of pocket opening; not its centre.'),
        ('NEMPocketLength',7.1,'NEM362 nominal','Pocket insertion length, normative range7.0–7.1mm.'),
        ('NEMWall',0.55,'MANUFACTURING adjustment','Resin housing wall; coupon required.'),
        ('NEMPivotPlate',1.2,'DESIGN','Swing plate thickness.'),
        ('NEMPivotGap',0.15,'PROVISIONAL fit','TOTAL vertical gap below fixed spacer and above swing plate.'),
        ('NEMPivotRadius',2.25,'DESIGN','Swing plate radius atM1.6 pivot.'),
        ('NEMSpacerDiameter',4.2,'DESIGN','Fixed round FDM spacer diameter;0.10mm radial clearance from pocket rear at all yaw angles.'),
        ('CouplerPullingFaceReach',11.68,'KADEE20 published','Pocket-front/shoulder to pulling face; actual hardware envelope still requires checking.'),
    ]


def build_runninggear(B):
    parts=[]
    resin=(0.13,0.14,0.15); fdm=(0.20,0.22,0.23); steel=(0.38,0.40,0.42); brass=(0.58,0.43,0.17)
    def register(pid,obj,process,description,explode,color=resin,reference=False,extra=None):
        obj.Label=pid+' — '+description
        note(obj,'ComponentID',pid);note(obj,'Process',process)
        note(obj,'EvidenceStatus','Native geometry; prototype/machine fit qualifications are in parameter sheet and guide.')
        if reference:note(obj,'ManufacturingRole','Bought hardware envelope only; DO NOT PRINT.')
        if extra:
            for k,v in extra.items():note(obj,k,v)
        try:obj.ViewObject.ShapeColor=color
        except Exception:pass
        item=dict(id=pid,object=obj,process=process,description=description,explode=list(explode),color=list(color))
        if reference:item['reference']=True
        parts.append(item)
        return obj
    def sphere(n,r,x,y,z):
        o=B.add('Part::Sphere',n)
        for k,v in [('Radius',r),('Placement.Base.x',x),('Placement.Base.y',y),('Placement.Base.z',z)]:B.ex(o,k,v)
        return o
    def cone(n,r1,r2,h,x,y,z,axis):
        o=B.add('Part::Cone',n);o.Placement=App.Placement(App.Vector(),App.Rotation(App.Vector(0,0,1),App.Vector(*axis)))
        for k,v in [('Radius1',r1),('Radius2',r2),('Height',h),('Placement.Base.x',x),('Placement.Base.y',y),('Placement.Base.z',z)]:B.ex(o,k,v)
        return o
    def ybase(side,half,width):return half if side>0 else '-('+half+')-('+width+')'
    axle_positions=[('-$Wheelbase/2','A'),('$Wheelbase/2','B')]
    mount_top='$FrameTop-$FrameThickness'

    # Four independently removable carrier blocks, with the flange face accessible
    # from the wheel side. Visible suspension does not carry the bought wheelset.
    for axle,letter in axle_positions:
        for side,sideid in [(-1,'L'),(1,'R')]:
            p='RG_Carrier_'+letter+sideid
            mouth=str(side)+'*$BearingMouthSpacing/2'
            depth='$BearingFlangeDepth+$BearingBodyDepth+$BearingBlindWall'
            low=ybase(side,'$BearingMouthSpacing/2',depth)
            base=B.box(p+'_Block','$CarrierBlockLength',depth,'$CarrierBaseHeight','('+axle+')-$CarrierBlockLength/2',low,'$AxleHeight-$CarrierBaseHeight/2')
            tower=B.box(p+'_Tower','$CarrierTowerLength','$CarrierTowerWidth','('+mount_top+')-($AxleHeight-$CarrierBaseHeight/2)',
                        '('+axle+')+$CarrierFixOffsetX-$CarrierTowerLength/2',str(side)+'*$CarrierFixY-$CarrierTowerWidth/2','$AxleHeight-$CarrierBaseHeight/2')
            raw=B.fuse(p+'_Blank',[base,tower])
            bore=B.cyl(p+'_BearingBore','($BearingBodyDiameter+$BearingBoreAllowance)/2','$BearingFlangeDepth+$BearingBodyDepth',axle,mouth,'$AxleHeight',(0,side,0))
            lip=B.cyl(p+'_FlangeRelief','($BearingFlangeDiameter+$BearingFlangeAllowance)/2','$BearingFlangeDepth+$BearingFlangeDepthClearance',axle,mouth,'$AxleHeight',(0,side,0))
            screw=B.cyl(p+'_Pilot','$CarrierPilotDiameter/2','('+mount_top+')-($AxleHeight+2.2 mm)+0.2 mm',
                        '('+axle+')+$CarrierFixOffsetX',str(side)+'*$CarrierFixY','$AxleHeight+2.2 mm')
            obj=B.cut(p,raw,B.fuse(p+'_Voids',[bore,lip,screw]))
            register(p,obj,'fdm','removable bearing carrier '+letter+sideid,[0,side*18,-8],fdm,extra={
                'MountInterface':'Top on FrameTop-FrameThickness. M1.6 pilot at X=axle+3.3,Y=±12.8. Frame clearanceØ1.8; screw enters from above after deck removal.',
                'Clearances':'Bearing bore0.05mm DIAMETRAL; flange0.10mm DIAMETRAL; flange depth0.05mm TOTAL. All cured/printed fits NOT RUN.'})

    # A static four-leaf interpretation of the Bruninghaus / BR friction-link
    # family. Leaves are analytic curved solids; their graduated span remains live.
    for axle,letter in axle_positions:
        for side,sideid in [(-1,'L'),(1,'R')]:
            p='RG_Suspension_'+letter+sideid
            yy=ybase(side,'$SpringOuterY','$SpringWidth')
            rr='($SpringSpan*$SpringSpan/(8*$SpringRise)+$SpringRise/2)'
            leaves=[]
            for i in range(4):
                span='$SpringSpan-'+str(3-i)+'*$SpringLeafShortening'
                zz='$SpringBaseZ+'+str(i)+'*$SpringLeafPitch'
                outer=B.cyl(p+'_LeafOuter'+str(i),rr,'$SpringWidth',axle,yy,'('+zz+')+('+rr+')',(0,1,0))
                inner=B.cyl(p+'_LeafInner'+str(i),'('+rr+')-$SpringLeafThickness','$SpringWidth+0.2 mm',axle,'('+yy+')-0.1 mm','('+zz+')+('+rr+')',(0,1,0))
                ring=B.cut(p+'_LeafRing'+str(i),outer,inner)
                clip=B.box(p+'_LeafWindow'+str(i),span,'$SpringWidth','$SpringRise+$SpringLeafThickness+0.2 mm',
                           '('+axle+')-('+span+')/2',yy,'('+zz+')-0.1 mm')
                leaves.append(B.common(p+'_Leaf'+str(i),ring,clip))
            box=B.box(p+'_Axlebox','$AxleboxLength','$AxleboxDepth','$AxleboxHeight','('+axle+')-$AxleboxLength/2',
                      ybase(side,'$SpringOuterY','$AxleboxDepth'),'$AxleHeight-$AxleboxHeight/2')
            seat=B.box(p+'_SpringSeat',2.25,'$SpringWidth','$SpringBaseZ+3*$SpringLeafPitch+$SpringLeafThickness-($AxleHeight+$AxleboxHeight/2)+0.15 mm',
                       '('+axle+')-1.125 mm',yy,'$AxleHeight+$AxleboxHeight/2-0.15 mm')
            cap_y=str(side)+'*($SpringOuterY+$AxleboxDepth)'
            cap=B.cyl(p+'_Cover','$AxleboxCapDiameter/2','$AxleboxCapRelief',axle,cap_y,'$AxleHeight',(0,side,0))
            details=[box,seat,cap]+leaves
            # Upper support ties and circular pins are static details, not a
            # miniature sprung mechanism. The hanger tops meet chassis underside.
            for end in [-1,1]:
                hx='('+axle+')'+('+' if end>0 else '-')+'($SpringSpan/2-0.25 mm)'
                hz='$SpringBaseZ+3*$SpringLeafPitch+$SpringRise'
                hanger_top='$SolebarTop-$SolebarDepth-.15 mm'
                hanger=B.box(p+'_Hanger'+str(end),0.85,'$SpringWidth','('+hanger_top+')-('+hz+')+0.6 mm',
                             '('+hx+')-0.425 mm',yy,'('+hz+')-0.6 mm')
                eye=B.cyl(p+'_Eye'+str(end),0.62,'$SpringWidth',hx,yy,hz,(0,1,0))
                pin=B.cyl(p+'_Pin'+str(end),0.32,0.20,hx,str(side)+'*($SpringOuterY+$SpringWidth)',hz,(0,side,0))
                top_pad=B.box(p+'_MountPad'+str(end),2.0,1.55,0.60,'('+hx+')-1.0 mm',
                              ybase(side,'13.4 mm','1.55 mm'),'('+mount_top+')-0.60 mm')
                neck=B.box(p+'_InboardMountNeck'+str(end),1.0,.37,'('+mount_top+')-('+hz+')+.15 mm',
                            '('+hx+')-.5 mm',ybase(side,'14.58 mm','.37 mm'),'('+hz+')-.15 mm')
                # Friction-link / axleguard silhouette behind the spring pack.
                # Static diagonal guides, based on photographed Shildon examples.
                delta='('+hanger_top+')-5.6 mm'
                guard=B.box(p+'_Guide'+str(end),0.70,0.45,
                            'sqrt((5 mm)*(5 mm)+('+delta+')*('+delta+'))',
                            '('+axle+')+'+str(end)+'*3 mm-0.35 mm',
                            ybase(side,'$SpringOuterY+0.1 mm','0.45 mm'),5.2)
                guard.Placement.Rotation=App.Rotation(App.Vector(0,end,0),27)
                B.ex(guard,'Placement.Rotation.Angle','atan(5 mm/('+delta+'))')
                details += [hanger,eye,pin,top_pad,neck,guard]
            details.append(B.box(p+'_LowerTie',7.5,0.80,0.75,'('+axle+')-3.75 mm',
                                 ybase(side,'$SpringOuterY+0.1 mm','0.8 mm'),4.85))
            # Central clamp bands keep all curved leaves in one printable solid.
            for xx in [-0.85,0.85]:
                details.append(B.box(p+'_Clamp'+str(xx),0.35,'$SpringWidth+0.20 mm','3*$SpringLeafPitch+$SpringLeafThickness+0.35 mm',
                                     '('+axle+')+('+str(xx)+' mm)-0.175 mm','('+yy+')-0.10 mm','$SpringBaseZ-0.15 mm'))
            obj=B.fuse(p,details)
            register(p,obj,'resin','static parabolic spring and roller axlebox '+letter+sideid,[0,side*28,-2],extra={
                'PrototypeBasis':'OB001C identifies BR friction-link suspension. Bruninghaus family supported by photographic references. Four-leaf count and exact leaf/link dimensions remain inferred from preserved110711 views.',
                'GeometryMethod':'Circular analytic curved leaf sections approximate the parabolic spring silhouette; not a claim of exact parabolic thickness law.',
                'MountInterface':'Two hidden flat mounting pads at X=axle±(SpringSpan/2−0.25),Y±13.4…14.95 meet chassis underside. Bond after paint masks; pads do not carry wheel load.',
                'PhysicalFunction':'Cosmetic resin assembly only. Wheelset carried by separate FDM carrier. Suspension movement NOT RUN.'})

    # Two bought wheelsets: complete nominal envelopes, no manufacturing export.
    for axle,letter in axle_positions:
        p='HW_Wheelset_'+letter
        tip_length='$AxleDiameter/2/tan(30 deg)'
        pieces=[B.cyl(p+'_Axle','$AxleDiameter/2','$AxleLength-2*('+tip_length+')',axle,'-$AxleLength/2+('+tip_length+')','$AxleHeight',(0,1,0))]
        for side in [-1,1]:
            pieces.append(cone(p+'_Tip'+str(side),'$AxleDiameter/2',0.0,tip_length,axle,str(side)+'*($AxleLength/2-('+tip_length+'))','$AxleHeight',(0,side,0)))
            inner=str(side)+'*$WheelBackToBack/2'
            pieces.append(B.cyl(p+'_Tread'+str(side),'$WheelDiameter/2','$WheelTreadWidth',axle,inner,'$AxleHeight',(0,side,0)))
            pieces.append(B.cyl(p+'_Flange'+str(side),'$WheelDiameter/2+$WheelFlangeDepth','$WheelFlangeThickness',axle,inner,'$AxleHeight',(0,side,0)))
            pieces.append(B.cyl(p+'_Disc'+str(side),'$WheelDiscDiameter/2','$WheelDiscThickness',axle,str(side)+'*($WheelBackToBack/2+$WheelTreadWidth)','$AxleHeight',(0,side,0)))
        obj=B.fuse(p,pieces)
        register(p,obj,'resin','bought Gibson4013 wheelset envelope '+letter,[0,0,-18],steel,True,{
            'Hardware':'Alan Gibson4013 OO: catalogue12mm tread,26mm pinpoint axle,2mm axle. Actual sample required before final carrier acceptance.',
            'PrototypeAdjustment':'OB001C wheelØ952mm scales to12.49344mm. Catalogue12mm chosen as explicit bought-hardware compromise; this is not exact prototype rolling diameter.',
            'UnverifiedDimensions':'B2B, tread/flange profiles, brake-disc dimensions and60degree axle-tip angle are provisional clearance-envelope assumptions.'})
        for side,sideid in [(-1,'L'),(1,'R')]:
            q='HW_Bearing_'+letter+sideid
            mouth=str(side)+'*$BearingMouthSpacing/2'
            flange=B.cyl(q+'_Flange','$BearingFlangeDiameter/2','$BearingFlangeDepth',axle,mouth,'$AxleHeight',(0,side,0))
            body=B.cyl(q+'_Body','$BearingBodyDiameter/2','$BearingBodyDepth',axle,str(side)+'*($BearingMouthSpacing/2+$BearingFlangeDepth)','$AxleHeight',(0,side,0))
            cavity=cone(q+'_Cone',1.15,0.0,'($AxleLength+$BearingAxialFloat-$BearingMouthSpacing)/2',axle,mouth,'$AxleHeight',(0,side,0))
            obj=B.cut(q,B.fuse(q+'_Blank',[flange,body]),cavity)
            register(q,obj,'resin','bought WPY54 bearing envelope '+letter+sideid,[0,side*23,-12],brass,True,{
                'Hardware':'WPY54 bodyØ2.0×2.25mm; flangeØ3.15×0.25mm. Internal cone is hypothetical and must be replaced from measured sample.',
                'Acceptance':'Outer envelope checked digitally. Cup depth, cones, actual axial float and free-running fit NOT RUN.'})

    # Disc brake calipers/cross-links: independent axle assemblies. Their form is
    # explicitly an inferred serviceable representation, not a recovered brake GA.
    for axle,letter in axle_positions:
        p='RG_DiscBrake_'+letter
        beam=B.box(p+'_Crossbeam',0.75,'2*($BrakeCaliperOutboardY+0.85 mm)',0.7,
                   '('+axle+')+$BrakeCrossbeamOffsetX-0.375 mm','-($BrakeCaliperOutboardY+0.85 mm)','$AxleHeight-0.35 mm')
        pieces=[beam]
        for yy in [-4.0,4.0]:
            pieces.append(B.box(p+'_Hanger'+str(yy),0.85,0.85,'('+mount_top+')-($AxleHeight+0.20 mm)',
                                '('+axle+')+$BrakeCrossbeamOffsetX-0.425 mm',str(yy)+' mm-0.425 mm','$AxleHeight+0.20 mm'))
            pieces.append(B.box(p+'_MountPad'+str(yy),2.0,1.6,0.50,
                                '('+axle+')+$BrakeCrossbeamOffsetX-1 mm',str(yy)+' mm-0.8 mm','('+mount_top+')-0.50 mm'))
        for side in [-1,1]:
            y=ybase(side,'$BrakeCaliperOutboardY','0.85 mm')
            cal=B.box(p+'_Caliper'+str(side),1.5,0.85,2.4,'('+axle+')+3.6 mm',y,'$AxleHeight-1.2 mm')
            cap=B.cyl(p+'_Bolt'+str(side),0.34,0.25,'('+axle+')+4.35 mm',str(side)+'*($BrakeCaliperOutboardY+0.85 mm)','$AxleHeight',(0,side,0))
            rod=B.cyl(p+'_Link'+str(side),0.26,'$BrakeCrossbeamOffsetX-4.7 mm',
                      '('+axle+')+4.7 mm',str(side)+'*($BrakeCaliperOutboardY+0.42 mm)','$AxleHeight',(1,0,0))
            pieces.extend([cal,cap,rod])
        obj=B.fuse(p,pieces)
        register(p,obj,'resin','disc-brake calipers and transverse link '+letter,[0,0,-12],extra={
            'PrototypeBasis':'OB001C AIR DISC and HAND LEVER confirmed. Exact caliper, disc, bridge and mechanical-linkage footprints not established by the diagram.',
            'Manufacturing':'Static resin part. Nominal calipers and bridge are clear of reference wheel envelope; wire replacement for thin links may be preferable after coupon trial.'})

    # Genuine equipment asymmetry is retained by independently located units.
    p='RG_Reservoir'
    cyl=B.cyl(p+'_Tank','$ReservoirDiameter/2','$ReservoirLength','$ReservoirX-$ReservoirLength/2','$ReservoirY','$ReservoirZ',(1,0,0))
    pieces=[cyl]
    for end in [-1,1]:
        pieces.append(sphere(p+'_End'+str(end),'$ReservoirDiameter/2','$ReservoirX'+('+' if end>0 else '-')+'$ReservoirLength/2','$ReservoirY','$ReservoirZ'))
    for dx in [-3.0,3.0]:
        pieces.append(B.box(p+'_Mount'+str(dx),0.8,1.4,'('+mount_top+')-($ReservoirZ+$ReservoirDiameter/2)+0.2 mm',
                            '$ReservoirX+('+str(dx)+' mm)-0.4 mm','$ReservoirY-0.7 mm','$ReservoirZ+$ReservoirDiameter/2-0.2 mm'))
    obj=B.fuse(p,pieces)
    register(p,obj,'resin','air reservoir with independent supports',[0,0,-18],extra={'LayoutEvidence':'Shape and position inferred; a complete OB001C underframe plan was not available.'})

    p='RG_BrakeCylinder'
    pieces=[B.cyl(p+'_Body','$CylinderDiameter/2','$CylinderLength','$CylinderX-$CylinderLength/2','$CylinderY','$CylinderZ',(1,0,0)),
            B.cyl(p+'_FrontFlange','$CylinderDiameter/2+0.2 mm',0.45,'$CylinderX+$CylinderLength/2-0.2 mm','$CylinderY','$CylinderZ',(1,0,0)),
            B.cyl(p+'_Rod',0.32,4.0,'$CylinderX+$CylinderLength/2','$CylinderY','$CylinderZ',(1,0,0))]
    for dx in [-1.8,1.8]:
        pieces.append(B.box(p+'_Mount'+str(dx),0.65,1.2,'('+mount_top+')-($CylinderZ+$CylinderDiameter/2)+0.2 mm',
                            '$CylinderX+('+str(dx)+' mm)-0.325 mm','$CylinderY-0.6 mm','$CylinderZ+$CylinderDiameter/2-0.2 mm'))
    obj=B.fuse(p,pieces)
    register(p,obj,'resin','air brake cylinder and static piston rod',[0,0,-22],extra={'LayoutEvidence':'Independent placement. Exact cylinder model, rod stroke and linkage dimensions not identified.'})

    p='RG_Distributor'
    base=B.box(p+'_Body',3.4,2.2,2.6,'$DistributorX-1.7 mm','$DistributorY-1.1 mm','$DistributorZ')
    mount=B.box(p+'_Mount',2.6,1.4,'('+mount_top+')-($DistributorZ+2.4 mm)','$DistributorX-1.3 mm','$DistributorY-0.7 mm','$DistributorZ+2.4 mm')
    pieces=[base,mount]
    for dx in [-0.9,0.9]:pieces.append(B.cyl(p+'_Port'+str(dx),0.35,0.5,'$DistributorX+('+str(dx)+' mm)','$DistributorY-1.1 mm','$DistributorZ+1.1 mm',(0,-1,0)))
    obj=B.fuse(p,pieces)
    register(p,obj,'resin','air distributor enclosure and ports',[0,-6,-15],extra={'LayoutEvidence':'Generic external representation; selected wagon distributor make/model and hidden pipe routing remain unresolved.'})

    # Both sides have their own parameters. Long levers are static; no machinery
    # is claimed functional at model size.
    for side,sideid in [(1,'A'),(-1,'B')]:
        p='RG_Handbrake_'+sideid
        px='$Handbrake'+sideid+'PivotX'; ln='$Handbrake'+sideid+'Length'; zz='$Handbrake'+sideid+'Z'
        yy=str(side)+'*$HandbrakeFaceY-$HandbrakeThickness/2'
        lever=B.box(p+'_Blade',ln,'$HandbrakeThickness',0.65,px,yy,zz)
        # Rotate the positive-length native box around its pivot. B side is an
        # independent reverse-facing lever, not a mirrored equipment assembly.
        lever.Placement.Rotation=App.Rotation(App.Vector(0,1,0),4 if side>0 else 176)
        B.ex(lever,'Placement.Rotation.Angle','$HandbrakeSlope' if side>0 else '180 deg-$HandbrakeSlope')
        collar=B.cyl(p+'_Pivot',0.85,'$HandbrakeThickness+0.25 mm',px,yy,zz,(0,1,0))
        hb_mount_top='$SolebarTop-$SolebarDepth-.15 mm'
        hanger=B.box(p+'_Hanger',0.85,'$HandbrakeThickness','('+hb_mount_top+')-('+zz+')+0.4 mm','('+px+')-0.425 mm',yy,'('+zz+')-0.4 mm')
        mount=B.box(p+'_MountPad',2.0,'$HandbrakeFaceY-13.8 mm+$HandbrakeThickness/2',0.60,
                    '('+px+')-1 mm',
                    '13.8 mm' if side>0 else '-$HandbrakeFaceY-$HandbrakeThickness/2',
                    '('+hb_mount_top+')-0.60 mm')
        neck=B.box(p+'_InboardMountNeck',2.0,1.25,'('+mount_top+')-('+hb_mount_top+')+.6 mm',
                    '('+px+')-1 mm',ybase(side,'13.8 mm','1.25 mm'),'('+hb_mount_top+')-.6 mm')
        # A small integral handle swell avoids a fragile open loop. Fine wire can
        # replace it after physical validation.
        hx='('+px+')'+('+' if side>0 else '-')+'('+ln+'-0.7 mm)*cos($HandbrakeSlope)'
        hz='('+zz+')-('+ln+'-0.7 mm)*sin($HandbrakeSlope)'
        handle=B.cyl(p+'_Handle',0.46,'$HandbrakeThickness+0.25 mm',hx,yy,hz,(0,1,0))
        obj=B.fuse(p,[lever,collar,hanger,handle,mount,neck])
        register(p,obj,'resin','independent long handbrake lever side '+sideid,[0,side*28,-10],extra={
            'PrototypeBasis':'Hand-lever brake is confirmed by OB001C. Side-specific exact lever disposition and hidden mechanical runs remain inferred, explicitly independent controls.',
            'Function':'Static resin lever. Cosmetic positions only; no moving or operational handbrake claim.'})

    # Self-contained buffers with true spherical convex faces.
    for end,endname in [(-1,'A'),(1,'B')]:
        for side,sideid in [(-1,'L'),(1,'R')]:
            p='RG_Buffer_'+endname+sideid
            beam=str(end)+'*$FrameLength/2'; yy=str(side)+'*$BufferSpacing/2'; zz='$BufferHeight'
            target=str(end)+'*($FrameLength/2+$BufferProjection)'
            start=str(end)+'*($FrameLength/2-$BufferPegLength)'
            peg=B.cyl(p+'_Peg','$BufferPegDiameter/2','$BufferPegLength+0.15 mm',start,yy,zz,(end,0,0))
            flange=B.box(p+'_Base',0.55,2.9,2.9,beam if end>0 else '('+beam+')-0.55 mm','('+yy+')-1.45 mm','('+zz+')-1.45 mm')
            body=B.cyl(p+'_Housing',1.15,2.5,beam,yy,zz,(end,0,0))
            ram=B.cyl(p+'_Ram',0.74,'$BufferProjection-$BufferCapRise-0.10 mm',beam,yy,zz,(end,0,0))
            facebase=B.cyl(p+'_FaceBacking','$BufferHeadDiameter/2','$BufferFaceBaseThickness',
                           str(end)+'*($FrameLength/2+$BufferProjection-$BufferCapRise-$BufferFaceBaseThickness)',yy,zz,(end,0,0))
            sr='($BufferHeadDiameter*$BufferHeadDiameter/(8*$BufferCapRise)+$BufferCapRise/2)'
            dome=sphere(p+'_ConvexFace',sr,'('+target+')-'+str(end)+'*('+sr+')',yy,zz)
            dome.Placement.Rotation=App.Rotation(App.Vector(0,0,1),App.Vector(end,0,0))
            B.ex(dome,'Angle1','asin(1-$BufferCapRise/('+sr+'))')
            dome.Angle2=90;dome.Angle3=360
            details=[peg,flange,body,ram,facebase,dome]
            for a in [-1,1]:
                for b in [-1,1]:details.append(B.cyl(p+'_Bolt'+str(a)+str(b),0.20,0.20,'('+beam+')+'+str(end)+'*0.50 mm','('+yy+')+'+str(a)+'*1.05 mm','('+zz+')+'+str(b)+'*1.05 mm',(end,0,0)))
            obj=B.fuse(p,details)
            register(p,obj,'resin','self-contained convex buffer '+endname+sideid,[end*16,side*3,0],extra={
                'PrototypeBasis':'OB001C self-contained buffers,457mm heads,1050mm height,1714mm spacing,520mm projection.',
                'MountInterface':'Ø1.8×1.3mm inward peg; headstockØ2.10mm mating bore gives0.15mm radial clearance. Fit NOT RUN.',
                'Curvature':'Native sphere clipped to shallow cap; radius driven by head diameter and cap rise.'})

    # NEM cassettes use a separate fixed mounting spacer and replaceable swing
    # housing. No physical centring or operational coupling claim is made.
    for end,endname in [(-1,'A'),(1,'B')]:
        p='RG_NEM_'+endname
        pivot=str(end)+'*($FrameLength/2-$NEMPivotSetback)'
        front=str(end)+'*($FrameLength/2-$NEMPocketFrontSetback)'
        rear=str(end)+'*($FrameLength/2-$NEMPocketFrontSetback-$NEMPocketLength)'
        bot='$NEMApertureRoofZ-$NEMApertureHeight-$NEMWall'
        outerw='$NEMApertureWidth+2*$NEMWall'; outerh='$NEMApertureHeight+2*$NEMWall'
        raw=B.box(p+'_PocketBlank','$NEMPocketLength',outerw,outerh,rear if end>0 else front,'-('+outerw+')/2',bot)
        void=B.box(p+'_Opening','$NEMPocketLength+0.2 mm','$NEMApertureWidth','$NEMApertureHeight',
                   '('+(rear if end>0 else front)+')-0.1 mm','-$NEMApertureWidth/2','$NEMApertureRoofZ-$NEMApertureHeight')
        pocket=B.cut(p+'_Pocket',raw,void)
        plate=B.cyl(p+'_PivotPlate','$NEMPivotRadius','$NEMPivotPlate',pivot,0,bot)
        arm_len='$NEMPivotSetback-$NEMPocketFrontSetback-$NEMPocketLength+0.40 mm'
        arm=B.box(p+'_Arm',arm_len,3.2,'$NEMPivotPlate',pivot if end>0 else '('+rear+')-0.40 mm',-1.6,bot)
        whole=B.fuse(p+'_Blank',[pocket,plate,arm])
        bore=B.cyl(p+'_PivotBore','$MountClearanceDiameter/2','$NEMPivotPlate+0.3 mm',pivot,0,'('+bot+')-0.15 mm')
        obj=B.cut(p,whole,bore)
        register(p,obj,'resin','replaceable NEM362 swing cassette end '+endname,[end*15,0,-13],extra={
            'NEMDatum':'Top of internal opening8.5mm above rail. Opening3.2×1.75mm; length7.1mm. Geometry nominal; printed coupler insertion NOT RUN.',
            'Hardware':'M1.6 pivot throughØ1.8 bore. Bottom-upM1.6×12 bolt, washer and top nut accessible after deck removal; adjust actual length after measurement.',
            'Motion':'Straight presentation position. Allow at least±10degree yaw geometrically. Centring spring, retention and actual coupled running NOT RUN.',
            'CouplingChoice':'Kadee20 nominal11.68mm pulling-face reach from pocket front used for geometric assessment. Physical head envelope and mixed-stock running unverified.'})
        q='RG_NEM_Spacer_'+endname
        bottom='('+bot+')+$NEMPivotPlate+$NEMPivotGap'
        fixed=B.cyl(q+'_Blank','$NEMSpacerDiameter/2','('+mount_top+')-('+bottom+')',pivot,0,bottom)
        through=B.cyl(q+'_Bore','$MountClearanceDiameter/2','('+mount_top+')-('+bottom+')+0.2 mm',pivot,0,'('+bottom+')-0.1 mm')
        spacer=B.cut(q,fixed,through)
        register(q,spacer,'fdm','fixed NEM pivot spacer end '+endname,[end*10,0,-4],fdm,extra={
            'MountInterface':'FrameØ1.8throughhole on X=±(FrameLength/2−10),Y0. Spacer top on frame underside. Bolt retained by nut on accessible top of frame.',
            'Clearance':'0.15mm TOTAL axial gap between swing plate and spacer; physical end float/rotation NOT RUN.'})

    B.d.recompute()
    return parts
