"""Observed production-comparator details, separate from inferred mechanisms.

Only the photographed Side L and near End B receive these asymmetric fittings.
The 010-8P 1990 photograph establishes visible forms, not their presence on the
uninspected 012-4P photograph in 1988. Dimensions are photo/engineering inference.
"""
from native import note

def parameter_rows():
    return [
      ('GuideRailHeight',.85,'PHOTO / MANUFACTURING','Visible outer longitudinal channel below hood; model section, not original drawing.'),
      ('GuideRodDiameter',.65,'PHOTO / MANUFACTURING','Visible lower round run; inferred representation, not a complete working transmission.'),
      ('GuideMountPeg',.60,'MANUFACTURING','Guide assembly locator diameter; socket adds0.20mm DIAMETRAL.'),
      ('DetailSocketAllowance',.20,'MANUFACTURING','DIAMETRAL locator clearance for added detail pegs.'),
      ('YellowLugPlate',.50,'MANUFACTURING','Visible yellow plate / eye thickness; fine-detail trial.'),
      ('YellowLugAX','=-FrameLength/2+EndWall+HoodEndGap+1.75*((FrameLength/2-EndWall-HoodEndGap-HoodSeamGap/2)/8)','PHOTO INFERENCE','A outer yellow fitting: about70-80percent through A bay2; approximately+/-3mm uncertainty.'),
      ('YellowLoopAX','=-FrameLength/2+EndWall+HoodEndGap+6*((FrameLength/2-EndWall-HoodEndGap-HoodSeamGap/2)/8)','PHOTO INFERENCE','A inner loop at bay6/7 boundary; approximately+/-3mm uncertainty.'),
      ('YellowLoopBX','=HoodSeamGap/2+(7.0/3)*((FrameLength/2-EndWall-HoodEndGap-HoodSeamGap/2)/8)','PHOTO INFERENCE','B inner loop aboutone-third through B bay3 fromcentre; approximately+/-3mm uncertainty.'),
      ('YellowLugBX','=HoodSeamGap/2+6.05*((FrameLength/2-EndWall-HoodEndGap-HoodSeamGap/2)/8)','PHOTO INFERENCE','B outer hooked plate justinto B bay7; approximately+/-3mm uncertainty.'),
      ('EndHandrailWire',.45,'CANDIDATE HARDWARE','Brass or nickel-silver wire diameter; end B observed form, exact stations inferred.'),
      ('EndHandrailBendRadius',.60,'PROVISIONAL FORMED-WIRE CHOICE','Centreline radius of native tangent quarter bends. Bending trial and actual prototype radius unverified; end points and overall envelope remain fixed.'),
      ('EndHandrailY',15.8,'PHOTO INFERENCE','End B side handrail distance from centreline; hand-bending trial.'),
      ('EndHandrailLowZ',15.0,'PHOTO INFERENCE','Lower end B handrail centreline above rail.'),
      ('EndHandrailHighZ',33.0,'PHOTO INFERENCE','Upper end B handrail centreline above rail.'),
    ]

def build(B,parts):
    """Add locator cuts to the actual returned source definitions, then details."""
    byid={r['id']:r for r in parts};new=[];cuts={}
    def socket(id,obj):cuts.setdefault(id,[]).append(obj)
    def add(id,obj,description,off,reference=False):
        note(obj,'Evidence','Observed comparative production detail on010-8P,13October1990. Dimensions and selected012-4P1988 applicability remain inferred. Opposite-side counterpart not invented.')
        note(obj,'Service','Separate replacement fitting. Locator clearance0.20mm DIAMETRAL; retention adhesive/wire fit is untested. No working miniature hood transmission is claimed.')
        new.append(dict(id=id,object=obj,description=description,process='metal' if reference else 'resin',reference=reference,provenance='new',explode=off))
    fb='$FloorHeight-$FloorThickness'
    # Two linked-to-hood-station but separate, replaceable visible channel/rod
    # assemblies. Local supports hold the printed run; brass replacement is
    # allowed by its explicit section dimension after a physical trial.
    for sign,tag in [(-1,'A'),(1,'B')]:
        xa='-$FrameLength/2+3.0 mm' if sign<0 else '.30 mm'
        xb='-.30 mm' if sign<0 else '$FrameLength/2-3.0 mm'
        length=f'({xb})-({xa})';y='-$BodyWidth/2-.15 mm';z=fb+'+.25 mm'
        pegs=[]
        pieces=[B.box('Guide'+tag+'ChannelBack',length,.35,'$GuideRailHeight',xa,y,z),
          B.box('Guide'+tag+'ChannelTop',length,.80,.30,xa,y,z+'+$GuideRailHeight-.30 mm'),
          B.box('Guide'+tag+'ChannelBottom',length,.80,.30,xa,y,z),
          B.cyl('Guide'+tag+'LowerRoundRun','$GuideRodDiameter/2',length,xa,'-$BodyWidth/2-.36 mm',fb+'-.20 mm',(1,0,0))]
        for j in range(5):
            xx=f'({xa})+1.5 mm+(({length})-3 mm)*{j}/4'
            pieces.append(B.box(f'Guide{tag}Support{j}',.65,1.10,'$GuideRailHeight+.70 mm',xx,'-$BodyWidth/2-.38 mm',fb+'-.38 mm'))
        for j,frac in enumerate((.20,.43)):
            xx=f'{sign}*{frac}*$FrameLength';yy='-$BodyWidth/2+.72 mm'
            pieces.append(B.box(f'Guide{tag}LocatorFoot{j}',2.0,1.15,'$GuideRailHeight+.25 mm',f'({xx})-1 mm',y,fb))
            pegs.append(B.cyl(f'Guide{tag}LocatorPeg{j}','$GuideMountPeg/2',.90,xx,yy,fb+'-.70 mm'))
            socket('12_Solebar_L_'+tag,B.cyl(f'Guide{tag}LocatorSocket{j}','($GuideMountPeg+$DetailSocketAllowance)/2',1.1,xx,yy,fb+'-.95 mm'))
        # The five rod supports extend below the flange only outside its face;
        # trim their hidden inside overlap against an explicit clearance plane.
        rail=B.fuse('SideLGuideAssembly'+tag,pieces)
        # Cut only the flange's own envelope from the accessory, with 0.05 mm
        # gap. This keeps a clear serviceable interface, not intersecting solids.
        clearance=B.box('Guide'+tag+'FlangeClearance',length+'+.2 mm',1.3,.48,xa,'-$BodyWidth/2+.15 mm',fb+'-.43 mm')
        rail=B.cut('SideLGuideFinished'+tag,rail,clearance)
        rail=B.fuse('SideLGuideWithLocators'+tag,[rail]+pegs)
        add('SideL_Guide_Rail_'+tag,rail,'Visible hood guide channel and lower round run; inferred sections',[sign*5,-12,4])
    # Two outer hooked plate silhouettes and two smaller loops. Their functions
    # cannot all be separated into ferry securing/lifting from this photograph.
    stations=[('Yellow_Lug_A','$YellowLugAX',14.0,1.02,True,-1,'A'),
              ('Yellow_Loop_A','$YellowLoopAX',12.5,.84,False,-1,'A'),
              ('Yellow_Loop_B','$YellowLoopBX',12.5,.84,False,1,'B'),
              ('Yellow_Lug_B','$YellowLugBX',14.0,1.02,True,1,'B')]
    for id,x,z,r,hook,sign,tag in stations:
        y='-$BodyWidth/2-.65 mm';face='-$BodyWidth/2+.20 mm'
        ring=B.cyl(id+'Outer',r,'$YellowLugPlate',x,y,z,(0,1,0))
        hole=B.cyl(id+'Eye',r-.43,'$YellowLugPlate+.4 mm',x,'('+y+')-.2 mm',z,(0,1,0))
        piece=B.cut(id+'Ring',ring,hole)
        pieces=[piece,B.box(id+'MountPlate',1.55,'$YellowLugPlate',1.0,f'({x})-.775 mm',y,z+.30),
          B.cyl(id+'Locator',.30,1.10,x,y,z+.92,(0,1,0))]
        obj=B.fuse(id+'Blank',pieces)
        if hook:
            mouthx=f'({x})+.12 mm' if sign>0 else f'({x})-1.15 mm'
            obj=B.cut(id+'HookMouth',obj,B.box(id+'Mouth',1.03,'$YellowLugPlate+.4 mm',.55,mouthx,'('+y+')-.2 mm',z+.05))
        socket('12_Solebar_L_'+tag,B.cyl(id+'Socket',.40,1.25,x,'-$BodyWidth/2-.30 mm',z+.92,(0,1,0)))
        add(id,obj,'Yellow visible '+('hooked plate' if hook else 'loop')+'; securing/lifting function inferred',[0,-16,-2])
    # Near end B only: two bought bent-wire handrail references. Their ends
    # enter native Ø0.65 sockets. Tangent quarter-torus bends replace the
    # sharp joined-cylinder envelope that produced crossing mesh facets.
    # The0.60mm centreline bend radius is a provisional formed-wire choice.
    for side,tag in [(-1,'L'),(1,'R')]:
        x='$FrameLength/2+2.25 mm';y=f'{side}*$EndHandrailY';lo='$EndHandrailLowZ';hi='$EndHandrailHighZ'
        pieces=[B.cyl('HandrailB'+tag+'Upright','$EndHandrailWire/2',hi+'-'+lo+'-2*$EndHandrailBendRadius',x,y,lo+'+$EndHandrailBendRadius')]
        for end,z in [('Lower',lo),('Upper',hi)]:
            pieces.append(B.cyl('HandrailB'+tag+end,'$EndHandrailWire/2','2.90 mm-$EndHandrailBendRadius','$FrameLength/2-.65 mm',y,z,(1,0,0)))
            socket('Fixed_End_B',B.cyl('HandrailB'+tag+end+'Socket','($EndHandrailWire+$DetailSocketAllowance)/2','$EndWall+.4 mm','$FrameLength/2-$EndWall-.1 mm',y,z,(1,0,0)))
        for end,bend_z,axis in [('Lower',lo+'+$EndHandrailBendRadius',(0,1,0)),('Upper',hi+'-$EndHandrailBendRadius',(0,-1,0))]:
            bend=B.torus('HandrailB'+tag+end+'Bend','$EndHandrailBendRadius','$EndHandrailWire/2','('+x+')-$EndHandrailBendRadius',y,bend_z,axis)
            bend.Angle3=90
            pieces.append(bend)
        add('REF_EndB_Handrail_'+tag,B.fuse('BentWireHandrailB'+tag,pieces),'Bought0.45mm formed wire; provisional0.60mm tangent bend radius',[10,side*5,5],True)
    # A small ladder-like upper catch seen at the photographed near-side corner.
    x='$FrameLength/2-3.0 mm';y='-$BodyWidth/2-.65 mm';z='$ShoulderZ-.45 mm'
    pieces=[B.box('CornerCatchLeft',.40,.40,2.6,x,y,z),B.box('CornerCatchRight',.40,.40,2.6,x+'+2.5 mm',y,z)]
    for j,zz in enumerate((0.,1.25,2.20)):
        pieces.append(B.box('CornerCatchRung'+str(j),2.90,.40,.40,x,y,z+f'+{zz} mm'))
    for j,zz in enumerate((.35,1.45)):
        # Keep a0.30mm end-sheet ligament around each bore. The former centre
        # at+2.70 made theØ0.60 hole exactly tangent to the outer end plane,
        # producing an extended-BRep self-intersection despite isValid=True.
        pieces.append(B.cyl('CornerCatchPeg'+str(j),.20,1.50,x+'+2.40 mm',y,z+f'+{zz} mm',(0,1,0)))
        socket('Fixed_End_B',B.cyl('CornerCatchSocket'+str(j),.30,2.00,x+'+2.40 mm',y+'-.1 mm',z+f'+{zz} mm',(0,1,0)))
    add('EndB_SideL_Upper_Catch',B.fuse('NearCornerCatch',pieces),'Visible ladder-like upper catch; working mechanism unresolved',[5,-10,12])
    for id,tools in cuts.items():
        r=byid[id];r['object']=B.cut(r['object'].Name+'_DetailSockets',r['object'],B.fuse(r['object'].Name+'_DetailTools',tools))
        r['description']+='; matching detail sockets'
        note(r['object'],'InterfaceChange','New native locators for separately replaceable comparative fittings. See holdall_details.py. Donor solids were not altered.')
    return parts+new
