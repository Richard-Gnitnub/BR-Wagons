"""Native VGA sliding panels, fixed roof, framed ends and optional buffers.

Profile dimensions follow BR VG001C. Undimensioned curvature, rib sections,
overlaps and small fittings are identified as estimates in the audit.
"""
import json, math
from native import App, Part, Sketcher, V, Builder, note, parameter, valid
from body_detail import add_detail_parameters, make_fastener_definition, rib_fasteners, end_t_upright, end_cross_channel, metal_end_references

def value(doc,expression):
    q=doc.getObject('D').evalExpression(expression)
    return q.Value if hasattr(q,'Value') else float(q)

def profiled_sketch(B):
    s=B.add('Sketcher::SketchObject','WagonEnvelopeSection')
    s.Label='Master body section - fully driven circular bends and roof'
    # Local X is global Y and local Y is global Z.
    s.Placement.Rotation=App.Rotation(V(1,1,1),120)
    s.setExpression('Placement.Base.x','-D.RoofLength/2')
    rp=('Fit.SideSkinHalf','Fit.ShoulderZ')
    ra=('Fit.ShoulderTangentY','Fit.ShoulderTangentZ')
    re=('Fit.FixedRoofWidth/2','Fit.RoofEdgeZ')
    le=('-Fit.FixedRoofWidth/2','Fit.RoofEdgeZ')
    la=('-Fit.ShoulderTangentY','Fit.ShoulderTangentZ')
    lp=('-Fit.SideSkinHalf','Fit.ShoulderZ')
    r0=('Fit.SideSkinHalf','1 mm');l0=('-Fit.SideSkinHalf','1 mm')
    defs=[('line',r0,rp,None),('arc',rp,ra,'Fit.ShoulderRound'),('line',ra,re,None),
          ('arc',re,le,'Fit.RoofRadius'),('line',le,la,None),('arc',la,lp,'Fit.ShoulderRound'),
          ('line',lp,l0,None),('line',l0,r0,None)]
    for idx,(kind,a,b,radius) in enumerate(defs):
        av=V(value(B.d,a[0]),value(B.d,a[1]),0);bv=V(value(B.d,b[0]),value(B.d,b[1]),0)
        if kind=='line':geo=Part.LineSegment(av,bv)
        elif idx==3:geo=Part.Arc(av,V(0,value(B.d,'D.BodyHeight'),0),bv)
        elif idx==1:
            w=value(B.d,'Fit.SideSkinHalf');z=value(B.d,'Fit.ShoulderZ');r=value(B.d,'Fit.ShoulderRound')
            angle=math.atan2(value(B.d,'Fit.ShoulderTangentZ')-z,value(B.d,'Fit.ShoulderTangentY')-(w-r))/2
            geo=Part.Arc(av,V(w-r+r*math.cos(angle),z+r*math.sin(angle),0),bv)
        else:
            w=value(B.d,'Fit.SideSkinHalf');z=value(B.d,'Fit.ShoulderZ');r=value(B.d,'Fit.ShoulderRound')
            angle=math.atan2(value(B.d,'Fit.ShoulderTangentZ')-z,value(B.d,'Fit.ShoulderTangentY')-(w-r))/2
            geo=Part.Arc(av,V(-w+r-r*math.cos(angle),z+r*math.sin(angle),0),bv)
        s.addGeometry(geo,False)
        for pos,point in [(1,a),(2,b)]:
            for dim,exp in [('DistanceX',point[0]),('DistanceY',point[1])]:
                name=f'G{idx}_{pos}_{dim[-1]}'
                ci=s.addConstraint(Sketcher.Constraint(dim,idx,pos,value(B.d,exp)))
                s.renameConstraint(ci,name);s.setExpression('Constraints.'+name,exp)
        if radius:
            ci=s.addConstraint(Sketcher.Constraint('Radius',idx,value(B.d,radius)))
            name=f'G{idx}_Radius';s.renameConstraint(ci,name);s.setExpression('Constraints.'+name,radius)
    note(s,'CurveEvidence','BR principal envelope independently dimensioned. Fixed roof width26.8mm, roof rise4.3mm, shoulder drop3.7mm and shoulder radius2.4mm are inferred from drawings/photographs. The2200mm clear-opening height is not the visible shoulder tangent. Native curves, no source mesh conversion.')
    return s

def printing(o,rotation,note_text):
    note(o,'PrintRotation',json.dumps(rotation),'Printing')
    note(o,'PrintNote',note_text,'Printing')

def build_body(doc,group):
    B=Builder(doc,group);parts={};references={};metal={}
    details=doc.addObject('App::DocumentObjectGroup','BodyDetails');details.Label='04 Body detail and joint controls'
    for k,v,desc in [('EndChannelDepth',1.05,'Photographic estimate; external framing depth.'),
                     ('EndChannelWidth',3.4,'BR end-elevation trace of broad outer upright flange, about3.4-3.5 mm OO.'),
                     ('EndCapThickness',1.2,'Inward print thickness of arched end cap; cap outer face defines roof extremity.'),
                     ('EndCapHeight',5.6,'Photo/drawing-estimated arched cap height including its bottom framing; separate from roof skin rise.'),
                     ('RoofKeySize',1.8,'Square roof locator size.'),
                     ('PanelFootWidth',4.0,'Internal panel assembly foot length.'),
                     ('PanelFootDepth',2.2,'Internal panel assembly foot inward reach.'),
                     ('PanelFootHeight',1.2,'Assembly feet rest on chassis floor; glue fixed closed.')]:
        parameter(details,k,v,desc)
    add_detail_parameters(details)
    doc.recompute()
    profile=profiled_sketch(B)
    outer=B.extrude('EnvelopeSolid',profile,(1,0,0),'D.RoofLength')
    band=B.offset('PanelWallBand',profile,'-Fit.PanelWall',True)
    tube=B.extrude('PanelEnvelopeWall',band,(1,0,0),'D.RoofLength')
    roofband=B.offset('RoofWallBand',profile,'-Fit.RoofWall',True)
    rooftube=B.extrude('RoofEnvelopeWall',roofband,(1,0,0),'D.RoofLength')
    inside=B.offset('EndInsetSection',profile,'-(Fit.PanelWall + Fit.FitGap)')
    endenv=B.extrude('EndInsetEnvelope',inside,(1,0,0),'D.RoofLength')
    references.update({'Envelope':outer,'NativePanelTube':tube})
    # Positive native offset bands follow the complete curved panel profile.
    # Their clipped strips form actual seals and creases, not shading effects.
    sealband=B.offset('R02_CentreSealBand',profile,'BodyDetails.SealProjection',True)
    sealtube=B.extrude('R02_CentreSealEnvelope',sealband,(1,0,0),'D.RoofLength')
    beadband=B.offset('R02_SealBeadBand',profile,'Fit.RibDepth',True)
    beadtube=B.extrude('R02_SealBeadEnvelope',beadband,(1,0,0),'D.RoofLength')
    creaseband=B.offset('R02_ShoulderCreaseBand',profile,'BodyDetails.ShoulderBeadRelief',True)
    creasetube=B.extrude('R02_ShoulderCreaseEnvelope',creaseband,(1,0,0),'D.RoofLength')
    fastener=make_fastener_definition(B)
    # Two independent closed panels per side; the centre split drives the rib stations.
    for side,side_name in [(1,'Right'),(-1,'Left')]:
        for half,half_name in [(-1,'B'),(1,'A')]:
            n=f'Panel_{side_name}_{half_name}'
            x0='-D.HeadstockLength/2 + Fit.FitGap' if half<0 else 'Fit.PanelSplit + Fit.JointGap/2'
            x1='Fit.PanelSplit - Fit.JointGap/2' if half<0 else 'D.HeadstockLength/2 - Fit.FitGap'
            length=f'({x1}) - ({x0})'
            yy='Fit.FixedRoofWidth/2 + Fit.JointGap' if side>0 else '-D.BodyWidth'
            ww='D.BodyWidth - (Fit.FixedRoofWidth/2 + Fit.JointGap)'
            clip=B.box(n+'_Range',length,ww,'D.BodyHeight',x0,yy,'Fit.PanelBottomZ')
            panel=B.common(n+'_Skin',tube,clip)
            ribs=[]
            for j in range(1,6):
                xx=f'({x0}) + ({length})*{j}/6'
                # Hat-section outer face, flange and neck, all attached to native panel.
                xys=[('-Fit.RibWidth/2-Fit.RibLip','-.06 mm'),('-Fit.RibWidth/2-Fit.RibLip','.10 mm'),('-Fit.RibWidth/2','.10 mm'),
                     ('-Fit.RibWidth/2','BodyDetails.RibFaceProjection'),('Fit.RibWidth/2','BodyDetails.RibFaceProjection'),
                     ('Fit.RibWidth/2','.10 mm'),('Fit.RibWidth/2+Fit.RibLip','.10 mm'),('Fit.RibWidth/2+Fit.RibLip','-.06 mm')]
                pts=[(f'({xx}) + ({x})',f'{side}*(Fit.SideSkinHalf + ({y}))','Fit.PanelBottomZ+.6 mm') for x,y in xys]
                ribsk=B.poly(n+f'_Rib{j}_Section',pts)
                rib=B.extrude(n+f'_Rib{j}_Core',ribsk,(0,0,1),'Fit.ShoulderZ-Fit.PanelBottomZ-.6 mm')
                heads=rib_fasteners(B,fastener,n+f'_Rib{j}',xx,side)
                ribs.append(B.fuse(n+f'_Rib{j}',[rib]+heads))
            for endtag in ['First','Last']:
                centre_end=(half<0 and endtag=='Last') or (half>0 and endtag=='First')
                edgewidth='BodyDetails.CentreSealWidth' if centre_end else '.75 mm'
                xx=x0 if endtag=='First' else f'({x1})-({edgewidth})'
                yy='Fit.SideSkinHalf-.08 mm' if side>0 else '-Fit.SideSkinHalf-BodyDetails.RibFaceProjection'
                ribs.append(B.box(n+'_Edge_'+endtag,edgewidth,'BodyDetails.RibFaceProjection+.08 mm','Fit.ShoulderZ-Fit.PanelBottomZ',xx,yy,'Fit.PanelBottomZ'))
            # Bottom guide/running rail and fine fold line below the bent shoulder.
            yy='Fit.SideSkinHalf-.08 mm' if side>0 else '-Fit.SideSkinHalf-BodyDetails.RibFaceProjection'
            ribs.append(B.box(n+'_LowerRail',length,'BodyDetails.RibFaceProjection+.08 mm',.6,x0,yy,'Fit.PanelBottomZ'))
            for rr in range(2):
                yface='Fit.SideSkinHalf+BodyDetails.RibFaceProjection-.03 mm' if side>0 else '-Fit.SideSkinHalf-Fit.RibDepth'
                ribs.append(B.box(n+f'_RunnerEdge_{rr}',length,'BodyDetails.FastenerRelief+.03 mm','BodyDetails.RunnerFaceHeight',x0,yface,
                                  f'Fit.PanelBottomZ+{rr}*BodyDetails.RunnerStep'))
            for rr,stopx in enumerate([f'({x0})+2 mm',f'({x1})-2 mm-BodyDetails.RunnerStopWidth']):
                sy='Fit.SideSkinHalf-.03 mm' if side>0 else '-Fit.SideSkinHalf-Fit.RibDepth'
                ribs.append(B.box(n+f'_RunnerStop_{rr}','BodyDetails.RunnerStopWidth','Fit.RibDepth+.03 mm','BodyDetails.RunnerStopHeight',stopx,sy,'Fit.PanelBottomZ'))
            ribs.append(B.box(n+'_ShoulderFold',length,.28,.28,x0,'Fit.SideSkinHalf-.04 mm' if side>0 else '-Fit.SideSkinHalf-.24 mm','Fit.ShoulderZ-.28 mm'))
            creaseclip=B.box(n+'_CreaseRange',length,ww,'BodyDetails.ShoulderBeadHeight',x0,
                             'Fit.FixedRoofWidth/2+Fit.JointGap' if side>0 else '-D.BodyWidth',
                             'Fit.ShoulderZ+(Fit.RoofEdgeZ-Fit.ShoulderZ)*.55')
            ribs.append(B.common(n+'_ShoulderCrease',creasetube,creaseclip))
            # Model assembly feet provide repeatable height and access without full-height webs.
            for j in [1,3,5]:
                xx=f'({x0}) + ({length})*{j}/6 - BodyDetails.PanelFootWidth/2'
                yy='Fit.SideSkinHalf-Fit.PanelWall-BodyDetails.PanelFootDepth' if side>0 else '-Fit.SideSkinHalf+Fit.PanelWall-.15 mm'
                ribs.append(B.box(n+f'_InternalFoot{j}','BodyDetails.PanelFootWidth','BodyDetails.PanelFootDepth+.15 mm','BodyDetails.PanelFootHeight',xx,yy,'D.FloorZ'))
            # Raised closed-door seam. It stays on its own panel so neither side acquires a hidden clash.
            xx=f'({x1})-BodyDetails.CentreSealWidth' if half<0 else x0
            # New raised returns stop clear of the accepted fixed-roof locating
            # lip. The bare panel and its established mating geometry remain.
            seal_limit='Fit.FixedRoofWidth/2+.45 mm+BodyDetails.SealRoofClearance'
            seal_width=f'D.BodyWidth-({seal_limit})'
            sealclip=B.box(n+'_CentreSealRange','BodyDetails.CentreSealWidth',seal_width,'D.BodyHeight',xx,
                           seal_limit if side>0 else '-D.BodyWidth','Fit.PanelBottomZ')
            ribs.append(B.common(n+'_CentreSeal',sealtube,sealclip))
            bx=f'({x1})-BodyDetails.SealBeadWidth-.04 mm' if half<0 else f'({x0})+.04 mm'
            beadclip=B.box(n+'_CentreBeadRange','BodyDetails.SealBeadWidth',seal_width,'D.BodyHeight',bx,
                           seal_limit if side>0 else '-D.BodyWidth','Fit.PanelBottomZ')
            ribs.append(B.common(n+'_CentreBead',beadtube,beadclip))
            panel=B.fuse(n,[panel]+ribs)
            note(panel,'Construction','R03 independent closed panel. Five native hat-section ribs retain photographed width and pitch; fifteen paired fastener rows per rib. Curved centre seals follow the shoulder, with a separate narrow lip, shoulder crease, lower runner edges and stops. Small head sizes are provisional resin manufacturing allowances; no working-door or physical print claim.')
            printing(panel,[90 if side>0 else -90,-25,0],'R03 candidate: external face up, length tilted25 degrees; support the hidden face. Final placements are applied by resin_coupons.apply_resin_orientations.')
            parts[n]=panel
    # Fixed roof is the central continuous strip. Its ends and camber remain shared with the master.
    roof_skin_length='D.RoofLength-2*(BodyDetails.EndCapThickness+Fit.FitGap)'
    roof_skin_start='-D.RoofLength/2+BodyDetails.EndCapThickness+Fit.FitGap'
    roofclip=B.box('Roof_CentralRange',roof_skin_length,'Fit.FixedRoofWidth','D.BodyHeight',
                   roof_skin_start,'-Fit.FixedRoofWidth/2','Fit.ShoulderZ')
    roof=B.common('FixedRoofShell',rooftube,roofclip)
    roofadds=[]
    for side in [-1,1]:
        yy='Fit.FixedRoofWidth/2-.15 mm' if side>0 else '-Fit.FixedRoofWidth/2-.45 mm'
        roofadds.append(B.box('Roof_EaveLip_'+str(side),roof_skin_length,.6,.22,roof_skin_start,yy,'Fit.RoofEdgeZ-.12 mm'))
    for end in [-1,1]:
        for side in [-1,1]:
            xx=f'{end}*(D.HeadstockLength/2-4.6 mm)-BodyDetails.RoofKeySize/2'
            yy=f'{side}*8 mm-BodyDetails.RoofKeySize/2'
            rawkey=B.box(f'Roof_LocatorBlank_{end}_{side}','BodyDetails.RoofKeySize','BodyDetails.RoofKeySize','Fit.RoofRise+2.2 mm',
                                  xx,yy,'Fit.RoofEdgeZ-2.2 mm')
            roofadds.append(B.common(f'Roof_Locator_{end}_{side}',rawkey,outer))
    roof=B.fuse('Fixed_Roof',[roof]+roofadds)
    note(roof,'Construction','Continuous circular-arc roof skin between integral end-frame caps, separate from bent sliding-panel shoulders. Roof length datum includes the arched end caps. Four integral locator keys fit the end headers; outer envelope clips each key to prevent crown protrusion.')
    printing(roof,[0,-30,0],'R03 candidate: crown up, length tilted30 degrees; support the hidden underside. Inspect access and cupping in PreForm.')
    parts['Fixed_Roof']=roof
    # Separate framed ends. Both are independently constructed, avoiding a frozen mirrored detail mesh.
    for end,endname in [(1,'A'),(-1,'B')]:
        n='End_'+endname
        xx='D.HeadstockLength/2-Fit.EndWall' if end>0 else '-D.HeadstockLength/2'
        clip=B.box(n+'_Slice','Fit.EndWall','D.BodyWidth','D.BodyHeight',xx,'-D.BodyWidth/2','Fit.PanelBottomZ-.8 mm')
        panel=B.common(n+'_Sheet',endenv,clip)
        adds=[];cuts=[]
        beamheight='Fit.PanelBottomZ-Fit.JointGap-11.25 mm'
        adds.append(B.box(n+'_Headstock','Fit.EndWall','D.BodyWidth',beamheight,xx,'-D.BodyWidth/2',11.25))
        # BR end drawing: four cross-channel levels behind two broad T flanges.
        front='D.HeadstockLength/2-.06 mm' if end>0 else '-D.HeadstockLength/2-BodyDetails.EndChannelDepth'
        for j,key in enumerate(['EndCrossLowerOffset','EndCrossSecondOffset','EndCrossThirdOffset','EndCrossUpperOffset']):
            zz=f'D.FloorZ+BodyDetails.{key}'
            height='BodyDetails.EndCrossUpperHeight' if j==3 else 'BodyDetails.EndCrossSmallHeight'
            adds.append(end_cross_channel(B,n+f'_CrossChannel{j+1}',end,zz,height))
        for side in [-1,1]:
            adds.append(end_t_upright(B,n+'_Upright_'+str(side),end,side))
            yy=f'{side}*(Fit.DeckWidth/2-.48 mm)-.4 mm'
            post=B.box(n+'_OuterPostBlank_'+str(side),.7,.8,'Fit.RoofEdgeZ-D.FloorZ-1.0 mm',
                               'D.HeadstockLength/2-.06 mm' if end>0 else '-D.HeadstockLength/2-.64 mm',yy,'D.FloorZ')
            adds.append(B.common(n+'_OuterPost_'+str(side),post,endenv))
        # Prominent arched cap retained from source and supported by end photographs.
        # It belongs to the fixed end frame, at the roof extremity. The roof skin
        # fits between the two caps with a concealed end gap.
        capx='D.RoofLength/2-BodyDetails.EndCapThickness' if end>0 else '-D.RoofLength/2'
        capblank=B.box(n+'_CapRange','BodyDetails.EndCapThickness','Fit.FixedRoofWidth','BodyDetails.EndCapHeight',
                       capx,'-Fit.FixedRoofWidth/2','D.BodyHeight-BodyDetails.EndCapHeight')
        adds.append(B.common(n+'_ArchedCap',outer,capblank))
        for side in [-1,1]:
            adds.append(B.box(n+'_CapBridge_'+str(side),'D.RoofOverhang+.06 mm','BodyDetails.EndChannelWidth',1.4,
                               'D.HeadstockLength/2-.06 mm' if end>0 else '-D.RoofLength/2',
                               f'{side}*BodyDetails.EndUprightCentre-BodyDetails.EndChannelWidth/2','D.BodyHeight-BodyDetails.EndCapHeight-.6 mm'))
        # Blind trapezoid recess: depth is inferred, so no through-opening claim.
        cutx='D.RoofLength/2-BodyDetails.CapRecessDepth' if end>0 else '-D.RoofLength/2-.1 mm'
        bottom='D.BodyHeight-BodyDetails.EndCapHeight+.55 mm'
        top=f'({bottom})+BodyDetails.CapRecessHeight'
        trap=B.poly(n+'_CapRecessProfile',[(cutx,'-BodyDetails.CapRecessWidth/2',bottom),(cutx,'BodyDetails.CapRecessWidth/2',bottom),
                                         (cutx,'BodyDetails.CapRecessWidth*.4333333333',top),(cutx,'-BodyDetails.CapRecessWidth*.4333333333',top)])
        cuts.append(B.extrude(n+'_CapRecess',trap,(1,0,0),'BodyDetails.CapRecessDepth+.1 mm'))
        # M2 assembly tabs: deck contacts are intentional zero-gap faces.
        for side in [-1,1]:
            tx='D.HeadstockLength/2-7 mm' if end>0 else '-D.HeadstockLength/2+Fit.EndWall-.05 mm'
            adds.append(B.box(n+'_DeckTab_'+str(side),'7.05 mm-Fit.EndWall',4,2.2,tx,f'{side}*10 mm-2 mm','D.FloorZ'))
            cuts.append(B.cyl(n+'_DeckScrew_'+str(side),'Fit.M2Clearance/2',5,
                               f'{end}*(D.HeadstockLength/2-4.5 mm)',f'{side}*10 mm','D.FloorZ-.5 mm'))
        # End header with clearance pockets receiving the fixed-roof keys.
        hx='D.HeadstockLength/2-7 mm' if end>0 else '-D.HeadstockLength/2'
        adds.append(B.box(n+'_RoofHeader',7,23.6,1.2,hx,-11.8,'Fit.RoofEdgeZ-2.6 mm'))
        for side in [-1,1]:
            cuts.append(B.box(n+'_RoofSocket_'+str(side),'BodyDetails.RoofKeySize+2*Fit.FitGap',
                               'BodyDetails.RoofKeySize+2*Fit.FitGap',4,
                               f'{end}*(D.HeadstockLength/2-4.6 mm)-BodyDetails.RoofKeySize/2-Fit.FitGap',
                               f'{side}*8 mm-BodyDetails.RoofKeySize/2-Fit.FitGap','Fit.RoofEdgeZ-3 mm'))
        # Slender locking rods and handrails are metal; integral supported brackets are printed.
        for side in [-1,1]:
            for j,zz in enumerate(['BodyDetails.OperatingRodBottomZ','D.FloorZ+16.4 mm','BodyDetails.OperatingRodTopZ-1.6 mm']):
                fx='D.HeadstockLength/2-.05 mm' if end>0 else '-D.HeadstockLength/2-1.2 mm'
                adds.append(B.box(n+f'_WireBracket_{side}_{j}',1.25,1.2,1.0,fx,
                                   f'{side}*BodyDetails.OperatingRodY-.6 mm',zz))
                cuts.append(B.cyl(n+f'_WireHole_{side}_{j}','Fit.WireBore/2',1.6,
                                   f'{end}*(D.HeadstockLength/2+.65 mm)',f'{side}*BodyDetails.OperatingRodY',f'({zz})-.15 mm'))
            # Continuous clearance through intervening cross-channel lips.
            cuts.append(B.cyl(n+'_OperatingRodClearance_'+str(side),'Fit.WireBore/2',
                               'BodyDetails.OperatingRodTopZ-BodyDetails.OperatingRodBottomZ+.4 mm',
                               f'{end}*(D.HeadstockLength/2+.65 mm)',f'{side}*BodyDetails.OperatingRodY','BodyDetails.OperatingRodBottomZ-.2 mm'))
            # Short operating-lever support, distinct from the long metal rod.
            lever_y=f'{side}*BodyDetails.OperatingRodY-2.5 mm' if side>0 else f'{side}*BodyDetails.OperatingRodY-.5 mm'
            adds.append(B.box(n+'_OperatingLever_'+str(side),1.15,3.0,.65,
                               'D.HeadstockLength/2-.05 mm' if end>0 else '-D.HeadstockLength/2-1.1 mm',lever_y,'BodyDetails.OperatingRodBottomZ-.35 mm'))
            for j,zz in enumerate(['D.FloorZ+1.5 mm','D.FloorZ+1.5 mm+BodyDetails.GrabRailLength']):
                gy=f'{side}*(Fit.DeckWidth/2-.6 mm)'
                adds.append(B.box(n+f'_GrabLug_{side}_{j}',.7,1.1,1.1,
                                   'D.HeadstockLength/2-.05 mm' if end>0 else '-D.HeadstockLength/2-.65 mm',f'({gy})-.55 mm',f'({zz})-.55 mm'))
                cuts.append(B.cyl(n+f'_GrabBore_{side}_{j}','Fit.WireBore/2','Fit.EndWall+1.5 mm',
                                   '-D.HeadstockLength/2-1 mm' if end<0 else 'D.HeadstockLength/2-Fit.EndWall-.5 mm',gy,zz,(1,0,0)))
        for side in [-1,1]:
            cuts.append(B.cyl(n+'_BufferHole_'+str(side),'Fit.BufferBore/2','Fit.EndWall+3 mm',
                               '-D.HeadstockLength/2-1 mm' if end<0 else 'D.HeadstockLength/2-Fit.EndWall-1 mm',
                               f'{side}*D.BufferSpacing/2','D.BufferZ',(1,0,0)))
        cuts.append(B.cyl(n+'_HookHole',1.1,'Fit.EndWall+3 mm',
                           '-D.HeadstockLength/2-1 mm' if end<0 else 'D.HeadstockLength/2-Fit.EndWall-1 mm',0,'D.BufferZ',(1,0,0)))
        cuts.append(B.cyl(n+'_HoseMount',.4,'Fit.EndWall+2 mm',
                           '-D.HeadstockLength/2-.5 mm' if end<0 else 'D.HeadstockLength/2-Fit.EndWall-.5 mm',-3.8,'D.BufferZ-.9 mm',(1,0,0)))
        endpart=B.cut(n+'_Framed',B.fuse(n+'_Structure',[panel]+adds),B.fuse(n+'_BoresAndPockets',cuts))
        note(endpart,'DetailEvidence','R02 BR end-elevation trace: broad3.4 mm upright flanges centred+/-8 mm, four cross-channel levels about18.2/23.6/30.1/37.2 mm ARL. T/web depth and small operating supports remain inferred. End A and B are independent; both use the common diagram, not an invented numbered-vehicle asymmetry. Separate metal rods/grabs use supplied bores.')
        printing(endpart,[0,-65 if end>0 else 65,0],'R03 candidate: outer detail face up; support concealed inner faces. Final support design requires PreForm.')
        parts[n]=endpart
        metal.update(metal_end_references(B,end,endname))
    # Optional printable hydraulic buffer, with analytic shallow domed circular head.
    buf=[]
    buf.append(B.cyl('Buffer_Pin','(Fit.BufferBore-.2 mm)/2',1.5,-1.5,0,0,(1,0,0)))
    buf.append(B.box('Buffer_BaseFlange',.65,4.2,4.2,0,-2.1,-2.1))
    buf.append(B.cyl('Buffer_Barrel',1.35,4.6,.55,0,0,(1,0,0)))
    buf.append(B.cyl('Buffer_Plunger',.88,'D.BufferProjection-5 mm',4.7,0,0,(1,0,0)))
    buf.append(B.cyl('Buffer_HeadBack','D.BufferHeadDiameter/2',.58,'D.BufferProjection-.7 mm',0,0,(1,0,0)))
    sphere=B.add('Part::Sphere','Buffer_HeadSphere');sphere.Radius=30
    sphere.setExpression('Placement.Base.x','D.BufferProjection-30 mm')
    cap=B.cyl('Buffer_CapLimit','D.BufferHeadDiameter/2',.4,'D.BufferProjection-.3 mm',0,0,(1,0,0))
    buf.append(B.common('Buffer_AnalyticDomedFace',sphere,cap))
    for y in [-1.45,1.45]:
        for z in [-1.45,1.45]:buf.append(B.cyl('Buffer_FlangeBolt_'+str(y)+'_'+str(z),.18,.15,.60,y,z,(1,0,0)))
    master=B.fuse('Buffer_NativeDefinition',buf);references['BufferDefinition']=master
    for end,endname in [(1,'A'),(-1,'B')]:
        for side,sname in [(-1,'L'),(1,'R')]:
            obj=B.link('Buffer_'+endname+'_'+sname,master,f'{end}*D.HeadstockLength/2',f'{side}*D.BufferSpacing/2','D.BufferZ',
                       App.Rotation(V(0,0,1),0 if end>0 else 180))
            note(obj,'MeshQuality','fine');note(obj,'OptionalPart','Printable stand-in. Lanarkshire BP08 metal buffers remain the source-design alternative; shank/projection needs measurement before substitution.')
            printing(obj,[0,-90 if end>0 else 90,0],'Shank down; support the underside of the head. Metal hydraulic buffers are preferable for impact resistance.')
            parts[obj.Name]=obj
    doc.recompute()
    return {'parts':parts,'references':references,'profile':profile,'metal_references':metal}

if __name__=='__main__':
    from native import parameters
    doc=App.newDocument('BodyTest');parameters(doc)
    grp=doc.addObject('App::DocumentObjectGroup','Construction')
    result=build_body(doc,grp);doc.recompute()
    for name,o in result['parts'].items():
        s=Part.getShape(o);print(name,valid(o),len(s.Solids),s.Volume,flush=True)
    print('STATES',[(o.Name,list(o.State)) for o in doc.Objects if 'Invalid' in o.State or 'Error' in o.State],flush=True)
    from pathlib import Path
    test_output=Path(__file__).resolve().parents[1]/'validation'
    test_output.mkdir(parents=True,exist_ok=True)
    doc.saveAs(str(test_output/'Body_test.FCStd'))
