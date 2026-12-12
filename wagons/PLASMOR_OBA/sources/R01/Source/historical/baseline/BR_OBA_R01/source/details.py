"""Fine metal fittings and small native OBA components.

Wire geometry is an assembly reference, not a resin manufacturing substitute.
Hidden air-main routing and the small outer-end fittings are explicitly inferred.
All source features remain native and parameter-driven after ordinary reopening.
"""
import math
import FreeCAD as App
from native import note
V=App.Vector

def parameter_rows():
    return [
        ('AirPipeDiameter',.55,'MANUFACTURING','Nominal brass wire or flexible hose; measured fit remains open.'),
        ('AirMainY','=-3 mm','INFERRED ROUTE','Independent underfloor air-main route, not a recovered BR pipe plan.'),
        ('AirMainZ','=FrameTop-FrameThickness-.8 mm','DERIVED','Concealed wire height; clearance bores in structural crossmembers.'),
        ('AirPortY','=-5 mm','INFERRED ROUTE','Both end air ports on the same longitudinal main; exact dated hose positions unresolved.'),
        ('AirPortZ','=BufferHeight-.9 mm','INFERRED ROUTE','Hose root below buffer centreline.'),
        ('LiftingLoopWidth',1.0,'PHOTO / MANUFACTURING','Wire leg-centre spacing; outer width includes wire diameter.'),
        ('LiftingLoopRise',.875,'PHOTO / MANUFACTURING','Centreline height from wire leg bottoms to crossbar.'),
        ('EndHandholdY',12.8,'PHOTO INFERENCE','Pair of end handholds; later Shildon geometry supports this representation.'),
        ('EndHandholdHeight',3.0,'PHOTO INFERENCE','Between wire leg centres.'),
        ('LampAY','=-11.2 mm','INFERRED DETAIL','End A lamp-bracket transverse location, independently editable.'),
        ('LampBY',11.2,'INFERRED DETAIL','End B independent lamp-bracket location; no claim of photographed reverse condition.'),
    ]

def build_details(B):
    parts=[]
    def add(ident,o,description,explode=(0,0,0),reference=False,color=(.18,.18,.17)):
        note(o,'Evidence','Native detailed representation; small fittings and unobserved routes carry the qualifications in Parameters and the source record.')
        parts.append(dict(id=ident,object=o,process='resin',description=description,explode=list(explode),color=list(color),reference=reference))
        return o
    def sphere(name,r,x,y,z):
        o=B.add('Part::Sphere',name)
        for key,val in [('Radius',r),('Placement.Base.x',x),('Placement.Base.y',y),('Placement.Base.z',z)]:B.ex(o,key,val)
        return o
    def link(name,source,xyz,rot=None):
        o=B.link(name,source,rotation=rot)
        for axis,val in zip('xyz',xyz):B.ex(o,'LinkPlacement.Base.'+axis,val)
        return o
    # Loop leg spacing matches the two drillings in each inner-stanchion cap.
    u=[]
    for side in (-1,1):
        x=str(side)+'*$LiftingLoopWidth/2'
        u.append(B.cyl('LoopLeg'+str(side),'$WireDiameter/2','$LiftingLoopRise',x,0,0))
        u.append(sphere('LoopBend'+str(side),'$WireDiameter/2',x,0,'$LiftingLoopRise'))
    u.append(B.cyl('LoopCrossbar','$WireDiameter/2','$LiftingLoopWidth','-$LiftingLoopWidth/2',0,'$LiftingLoopRise',(1,0,0)))
    um=B.fuse('BrassLiftingLoopMaster',u)
    for side,sideid in [(-1,'L'),(1,'R')]:
        for j in (-1,0,1):
            o=link('WireLoop'+sideid+str(j+2),um,[str(j)+'*$DoorPitch',str(side)+'*($BetweenStanchions/2+$StanchionDepth/2)',
                   '$DeckHeight+$DoorHeight+.55 mm+$StanchionExtension'])
            add('Wire_Lifting_Loop_'+sideid+str(j+2),o,'Brass-wire lifting hoop; use bending template',(0,side*38,40),True,(.30,.29,.25))
    # Separate end handholds with two legs entering the end-panel wire bores.
    hand=[]
    for z in (0,'$EndHandholdHeight'):
        hand.append(B.cyl('EndGrabLeg'+str(len(hand)),'$WireDiameter/2',.9,-.4,0,z,(1,0,0)))
        hand.append(sphere('EndGrabBend'+str(len(hand)),'$WireDiameter/2',.5,0,z))
    hand.append(B.cyl('EndGrabBar','$WireDiameter/2','$EndHandholdHeight',.5,0,0))
    hm=B.fuse('EndHandholdMaster',hand)
    for end,ei in [(-1,'A'),(1,'B')]:
        for side,si in [(-1,'L'),(1,'R')]:
            o=link('EndWireGrab'+ei+si,hm,[str(end)+'*$EndPosition',str(side)+'*$EndHandholdY','$DeckHeight+3 mm'],App.Rotation(V(0,0,1),180 if end<0 else 0))
            add('Wire_End_Grab_'+ei+si,o,'Formed brass end handhold; later Shildon comparator',(end*20,side*4,12),True,(.80,.80,.75))
    # Inferred continuous air main with accessible crossmember passages.
    main=[B.cyl('AirMainLongRun','$AirPipeDiameter/2','$FrameLength-8 mm','-$FrameLength/2+4 mm','$AirMainY','$AirMainZ',(1,0,0))]
    for end in (-1,1):
        x=str(end)+'*($FrameLength/2-4 mm)'
        main.append(sphere('AirMainElbowStart'+str(end),'$AirPipeDiameter/2',x,'$AirMainY','$AirMainZ'))
        main.append(B.cyl('AirMainDiagonal'+str(end),'$AirPipeDiameter/2',math.sqrt(8),x,'$AirMainY','$AirMainZ',(end,-1,0)))
        xx=str(end)+'*($FrameLength/2-2 mm)'
        main.append(sphere('AirMainElbowEnd'+str(end),'$AirPipeDiameter/2',xx,'$AirPortY','$AirMainZ'))
        main.append(B.cyl('AirMainDrop'+str(end),'$AirPipeDiameter/2','$AirMainZ-$AirPortZ',xx,'$AirPortY','$AirMainZ',(0,0,-1)))
        main.append(sphere('AirMainPortBend'+str(end),'$AirPipeDiameter/2',xx,'$AirPortY','$AirPortZ'))
        main.append(B.cyl('AirMainHeadstockRun'+str(end),'$AirPipeDiameter/2',2.0,xx,'$AirPortY','$AirPortZ',(end,0,0)))
    add('Wire_Air_Main',B.fuse('AirMainWire',main),'Formed wire air main; inferred hidden routing',(0,-5,-16),True)
    # Air cock mounting pins enter the dedicated headstock ports; hoses are wire.
    cock=[B.cyl('AirCockBody',.65,1.2,-.6,0,0,(1,0,0)),
          B.box('AirCockMount',.3,1.5,1.5,-.15,-.75,-.75),
          B.box('AirCockHandle',1.15,.25,.25,-.3,-.125,.42)]
    cb=B.fuse('AirCockBlank',cock)
    bores=[B.cyl('AirCockLongitudinalSocket','$AirPipeDiameter/2+.05 mm',1.4,-.7,0,0,(1,0,0)),
           B.cyl('AirCockHoseSocket','$AirPipeDiameter/2+.05 mm',1.3,.6,0,-1.0)]
    cm=B.cut('AirCockMaster',cb,B.fuse('AirCockConnectorBores',bores))
    hose=B.add('Part::Torus','HoseLoop')
    hose.Radius1=1.7;B.ex(hose,'Radius2','$AirPipeDiameter/2');hose.Angle3=180
    hose.Placement=App.Placement(V(1.7,0,-3.2),App.Rotation(V(1,0,0),-90))
    hs=B.cyl('HoseStem','$AirPipeDiameter/2',3.2,0,0,-3.2)
    hose_master=B.fuse('HoseWireMaster',[hose,hs,B.cyl('HoseFreeEnd','$AirPipeDiameter/2',.6,3.4,0,-3.2)])
    for end,ei in [(-1,'A'),(1,'B')]:
        rot=App.Rotation(V(0,0,1),180 if end<0 else 0)
        xyz=[str(end)+'*($FrameLength/2+.4 mm)','$AirPortY','$AirPortZ']
        add('Air_Cock_'+ei,link('AirCockDefinition'+ei,cm,xyz,rot),'Separate air cock and mounting pin',(end*17,-5,0))
        xyz=[str(end)+'*($FrameLength/2+1.0 mm)','$AirPortY','$AirPortZ']
        add('Wire_Air_Hose_'+ei,link('HoseDefinition'+ei,hose_master,xyz,rot),'Flexible black wire hose; use former template',(end*20,-7,-4),True,(.08,.08,.08))
    # Dummy drawhooks are separate static parts; bought metal screw couplings can
    # replace them. Functional model coupling uses the NEM cassette below.
    tor=B.add('Part::Torus','DrawhookCurve');tor.Radius1=.85;tor.Radius2=.22;tor.Angle3=270
    tor.Placement=App.Placement(V(1.5,0,-.2),App.Rotation(V(1,0,0),90))
    hook=B.fuse('DrawhookMaster',[tor,B.box('DrawhookShank',2,.5,.7,-1,-.25,-.55)])
    for end,ei in [(-1,'A'),(1,'B')]:
        o=link('DrawhookDefinition'+ei,hook,[str(end)+'*$FrameLength/2',0,'$BufferHeight'],App.Rotation(V(0,0,1),180 if end<0 else 0))
        add('Drawhook_'+ei,o,'Static drawhook; replace with bought metal screw coupling if required',(end*18,0,0))
        plate=B.box('LampBackplate'+ei,.35,1.15,1.7,0,-.575,0)
        lip=B.box('LampBracketLip'+ei,.8,1.15,.35,0,-.575,1.35)
        slot=B.box('LampBracketSlot'+ei,.55,.45,.50,.30,-.225,1.2)
        lm=B.cut('LampBracketMaster'+ei,B.fuse('LampBracketBlank'+ei,[plate,lip]),slot)
        o=link('LampBracketDefinition'+ei,lm,[str(end)+'*$EndPosition','$LampAY' if end<0 else '$LampBY','$DeckHeight+7 mm'],App.Rotation(V(0,0,1),180 if end<0 else 0))
        add('Lamp_Bracket_'+ei,o,'Separate lamp bracket; position remains inferred',(end*18,0,17),False,(.56,.08,.07))
    return parts
