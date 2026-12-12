"""Early wooden-door Plasmor OBA conversion, native stock FreeCAD features.

110535, Tom Young photograph, Cricklewood 15 April 1989. End dimensions are
photographic inference; OB001E confirms floor strap loops, not their stations.
No saved custom proxy, mesh geometry, external document or builder dependency.
"""
import FreeCAD as App
from native import note
V=App.Vector
ORANGE=(0.76,0.27,0.065)
OLIVE=(0.28,0.32,0.19)
BLOCK=(0.60,0.61,0.57)

def parameter_rows():
    return [
      ('ExtendedEndHeight','=OverallHeight+5.4 mm','PHOTOGRAPHIC INFERENCE','Converted top above rail. Trace rise5.40mm; uncertainty about +/-1.5mm in OO. NOT a BR drawing dimension.'),
      ('ExtensionWidth',28.0,'PHOTOGRAPHIC INFERENCE','Width of the narrower flat top, inferred from rectified110535 end; about +/-1.5mm. Body face and overall fittings width kept distinct.'),
      ('ExtensionThickness',0.75,'MANUFACTURING','Resin panel web; provisional0.65-1.0mm trial. Prototype plate gauge unknown.'),
      ('ExtensionInnerRibY',7.3,'PHOTOGRAPHIC INFERENCE','Symmetric upper inner channel centres; photograph allows about +/-0.7mm. Original ribs remain at donor stations.'),
      ('ExtensionOuterRibY',12.9,'PHOTOGRAPHIC INFERENCE','Upper outer channel centres, inferred; not later PNA framing.'),
      ('ExtensionInnerOverlap',1.4,'PHOTOGRAPHIC INFERENCE','Upper inner reinforcement overlap below old top; provisional.'),
      ('ExtensionOuterOverlap',3.7,'PHOTOGRAPHIC INFERENCE','Outer reinforcement extends farther below old top; provisional.'),
      ('ExtensionRibWidth',1.30,'MANUFACTURING / INFERENCE','Supported channel cap width. Exact steel section unknown.'),
      ('ExtensionRibDepth',1.20,'MANUFACTURING / INFERENCE','Outer face from original end plate face; overlap clears old rib fasteners.'),
      ('ExtensionJointGap',0.10,'MANUFACTURING','TOTAL vertical seam between separate original end and extension.'),
      ('ExtensionJointClearance',0.15,'MANUFACTURING','RADIAL clearance around extension peg; socket DIA=peg+2*clearance. Cure trial required.'),
      ('ExtensionSpigotDiameter',0.80,'MANUFACTURING','Two vertical positive-location pegs per extension, concealed on inner face.'),
      ('ExtensionSpigotLength',1.50,'MANUFACTURING','Insertion below original top plane; joint gap is additional.'),
      ('ExtensionSocketExtraDepth',0.30,'MANUFACTURING','TOTAL axial clearance below seated peg, not per-side.'),
      ('AnchorWireDiameter',0.25,'MANUFACTURING','Brass wire, independent removable references. Prototype loop gauge unmeasured.'),
      ('AnchorLoopSpacing',1.75,'PROVISIONAL LAYOUT','Leg centre spacing; outside width2.0mm with nominal0.25mm wire.'),
      ('AnchorLoopRise',0.35,'PROVISIONAL LAYOUT','Crown centre above floor; outer height adds wire radius.'),
      ('AnchorInsertion',0.45,'MANUFACTURING','Leg insertion below floor; drill clearance0.10mm DIAMETRAL.'),
      ('AnchorLoopY',13.6,'PROVISIONAL LAYOUT','Four pairs at door centre stations. OB001E gives no count or positions; independently replaceable interpretation.'),
      ('LoadPackLength',15.75,'PROVISIONAL LOAD','Longitudinal pack module. Approximate traffic lead1200mm, NOT established110535 pack size.'),
      ('LoadPackWidth',14.20,'PROVISIONAL LOAD','Half-width pack chosen to clear original stanchions. Do not assert two1200mm packs fit between2284mm posts.'),
      ('LoadPackHeight',11.05,'PHOTOGRAPHIC INFERENCE','One of two notional courses; total load follows visible silhouette. Block orientation and hidden layers unresolved.'),
      ('LoadPackGap',0.20,'MANUFACTURING / INFERENCE','TOTAL gap represented at pack joints.'),
      ('LoadBankLength','=3*LoadPackLength+2*LoadPackGap','DERIVED','Three longitudinal pack stations in each bank; count is provisional.'),
      ('LoadBankWidth','=2*LoadPackWidth+LoadPackGap','DERIVED','Two notional transverse pack stations; provisional.'),
      ('LoadBankCentreX',40.0,'PHOTOGRAPHIC INFERENCE','Bank centres +/-40mm. Two elevated groups and central lower gap visible; hidden packing inferred.'),
      ('LoadShell',0.80,'MANUFACTURING','Open underside shell, no sealed resin cavity. Cured strength NOT RUN.'),
      ('LoadBaseLift',0.80,'MANUFACTURING','Open underside shell starts above floor; four feet transfer load to deck, not doors.'),
      ('LoadPinDiameter',1.20,'MANUFACTURING','Four removable locating pins per bank.'),
      ('LoadLocationClearance',0.15,'MANUFACTURING','RADIAL allowance; deck socket diameter=pin+2*clearance.'),
      ('LoadPinInsertion',0.60,'MANUFACTURING','Vertical insertion below floor; total bottom clearance0.10mm.'),
      ('LoadFootX',20.0,'MANUFACTURING','Four feet at bank localX+/-20mm, Y+/-8mm. Clear stowed bolster stations.'),
      ('LoadFootY',8.0,'MANUFACTURING','Transverse support/locating position.'),
      ('LoadFootSize',2.40,'MANUFACTURING','Square feet supporting shell on deck, independent of fragile side fittings.'),
      ('LoadJointWidth',0.075,'MANUFACTURING','Shallow scored block seams, TOTAL width. No deep artificial texture.'),
      ('LoadJointDepth',0.075,'MANUFACTURING','Scoring only, leaves continuous0.725mm nominal shell.'),
    ]

def addpart(parts,ident,obj,process,description,explode,color,**kw):
    note(obj,'PartID',ident);note(obj,'Manufacture',process)
    parts.append(dict(id=ident,object=obj,process=process,description=description,
                      explode=list(explode),color=list(color),**kw))
    return obj

def apply_conversion(B,parts):
    """Retain identified donor features, add removable native conversion modules."""
    d=B.d
    # Colour is not copied as historical evidence from 110678.
    for c in parts:
        if c['id'].startswith(('End_','Headstock_')):c['color']=list(ORANGE)
        elif c['id'].startswith(('Door_','Post_Outer_','Solebar_')):c['color']=list(OLIVE)
        if c.get('paint'):c['paint']='plasmor_door_split'
    # Concealed mounting bosses below original end top, bored vertically.
    old=d.getObject('EndStructureMaster');pads=[];holes=[]
    for sy in (-1,1):
        y=str(sy)+'*$EndTabY';tag=str(sy)
        pads.append(B.box('ExtensionSocketPad'+tag,1.75,2.0,2.10,-1.75,'('+y+')-1 mm','$EndHeight-2.10 mm'))
        holes.append(B.cyl('ExtensionSocketBore'+tag,'$ExtensionSpigotDiameter/2+$ExtensionJointClearance',
            '$ExtensionSpigotLength+$ExtensionSocketExtraDepth+0.20 mm',-.90,y,
            '$EndHeight-$ExtensionSpigotLength-$ExtensionSocketExtraDepth'))
    mounted=B.cut('PlasmorOriginalEndMaster',B.fuse('OriginalEndWithExtensionSeats',[old]+pads),B.fuse('ExtensionSocketBores',holes))
    note(mounted,'Evidence','Original rounded shoulders retained. Inner socket blocks and peg seats are concealed manufacturing additions, not claimed prototype detail.')
    for c in parts:
        if c['id'] in ('End_A','End_B'):
            c['object'].setLink(mounted);c['master']=mounted.Name
            c['description']='Original rounded end retained; concealed extension sockets added'
    # Separate extension: four genuine channels with differing overlap depths.
    bottom='$EndHeight+$ExtensionJointGap'
    top='$ExtendedEndHeight-$DeckHeight'
    plate=B.box('ExtensionPlate','$ExtensionThickness','$ExtensionWidth',
        '('+top+')-('+bottom+')-0.15 mm','-$ExtensionThickness','-$ExtensionWidth/2',bottom)
    bits=[plate]
    for station,ov in [('Inner','$ExtensionInnerOverlap'),('Outer','$ExtensionOuterOverlap')]:
        for sy in (-1,1):
            y=str(sy)+'*$Extension'+station+'RibY';tag=station+str(sy)
            bits.append(B.box('ExtensionUpperWeb'+tag,'$ExtensionRibDepth',.32,
                '('+top+')-('+bottom+')',0,'('+y+')-.16 mm',bottom))
            bits.append(B.box('ExtensionChannelCap'+tag,.25,'$ExtensionRibWidth',
                '('+top+')-$EndHeight+('+ov+')','$ExtensionRibDepth-.25 mm',
                '('+y+')-$ExtensionRibWidth/2','$EndHeight-('+ov+')'))
            # The lower overlap lies outside the donor ribs and their fasteners.
            bits.append(B.box('ExtensionOverlapWeb'+tag,'$ExtensionRibDepth-.85 mm',.32,
                '('+ov+')+$ExtensionJointGap+.15 mm',.85,'('+y+')-.16 mm','$EndHeight-('+ov+')'))
    bits.append(B.box('ExtensionTopCapping','$ExtensionThickness+.25 mm','$ExtensionWidth',.25,
        '-$ExtensionThickness','-$ExtensionWidth/2','('+top+')-.25 mm'))
    # Concealed male pegs locate in the original end's new inner bosses.
    for sy in (-1,1):
        y=str(sy)+'*$EndTabY';tag=str(sy)
        bits.append(B.box('ExtensionMalePad'+tag,1.75,2.0,.75,-1.75,'('+y+')-1 mm',bottom))
        bits.append(B.cyl('ExtensionMalePeg'+tag,'$ExtensionSpigotDiameter/2',
            '$ExtensionSpigotLength+$ExtensionJointGap+.80 mm',-.90,y,'$EndHeight-$ExtensionSpigotLength'))
    master=B.fuse('PlasmorExtensionMaster',bits)
    note(master,'Evidence','110535 rectified end trace: narrow rectangular top, four reinforcement positions, unequal overlap. Inner sections/caps/attachment and sockets inferred. No later PNA part copied.')
    for end in (-1,1):
        tag='A' if end<0 else 'B';o=B.link('PlasmorExtension'+tag,master,rotation=App.Rotation(V(0,0,1),180 if end<0 else 0))
        B.ex(o,'LinkPlacement.Base.x',str(end)+'*$EndPosition');B.ex(o,'LinkPlacement.Base.z','$DeckHeight')
        addpart(parts,'Extension_'+tag,o,'resin','Separate narrower flat-topped extension, four channels, hidden twin pegs',(end*27,0,34),ORANGE,master=master.Name)
    # New floor holes leave original stowed bolsters independently replaceable.
    floorrow=next(c for c in parts if c['id']=='Interior_Deck');cuts=[]
    for side in (-1,1):
        for k in range(4):
            x='('+str(k)+'-1.5)*$DoorPitch';y=str(side)+'*$AnchorLoopY';tag=str(side)+str(k)
            for sx in (-1,1):
                cuts.append(B.cyl('StrapLoopFloorHole'+tag+str(sx),'$AnchorWireDiameter/2+.05 mm',
                    '$AnchorInsertion+.20 mm','('+x+')+('+str(sx)+')*$AnchorLoopSpacing/2',y,'$DeckHeight-$AnchorInsertion-.10 mm'))
            leg=[]
            for sx in (-1,1):
                leg.append(B.cyl('AnchorLeg'+tag+str(sx),'$AnchorWireDiameter/2',
                   '$AnchorInsertion+$AnchorLoopRise','('+x+')+('+str(sx)+')*$AnchorLoopSpacing/2',y,'$DeckHeight-$AnchorInsertion'))
            leg.append(B.cyl('AnchorCrown'+tag,'$AnchorWireDiameter/2','$AnchorLoopSpacing',
                '('+x+')-$AnchorLoopSpacing/2',y,'$DeckHeight+$AnchorLoopRise',(1,0,0)))
            o=B.fuse('SpansetLoop'+tag,leg)
            addpart(parts,'Wire_Spanset_'+('L' if side<0 else 'R')+str(k+1),o,'reference',
                '0.25mm brass floor securing-loop reference; quantity/positions provisional',(0,side*20,28),(.58,.48,.24),reference=True,reference_kind='wire')
    for end in (-1,1):
        for sx in (-1,1):
            for sy in (-1,1):
                x=str(end)+'*$LoadBankCentreX+('+str(sx)+')*$LoadFootX';y=str(sy)+'*$LoadFootY'
                cuts.append(B.cyl('LoadLocationSocket'+str(end)+str(sx)+str(sy),
                   '$LoadPinDiameter/2+$LoadLocationClearance','$LoadPinInsertion+.15 mm',x,y,'$DeckHeight-$LoadPinInsertion-.10 mm'))
    newfloor=B.cut('PlasmorInteriorDeck',floorrow['object'],B.fuse('PlasmorFloorBores',cuts))
    floorrow['object']=newfloor;floorrow['description']='Replaceable provisional timber/bolster floor; separate Spanset loop bores and load locators'
    note(newfloor,'Evidence','Six stowed production bolsters retained as a continuity assumption, not observed on110535. OB001E specifies Spanset securing loops but no station/count; floor bore layout provisional. Load sockets are model-only features.')
    return parts

def build_loads(B,parts):
    """Open-bottom lightweight banks; same definitions serve loaded presentations."""
    L='$LoadBankLength';W='$LoadBankWidth';z='$DeckHeight+$LoadBaseLift';H='2*$LoadPackHeight-$LoadBaseLift'
    outer=B.box('LoadBankOuter',L,W,H,'-'+L+'/2','-'+W+'/2',z)
    cavity=B.box('LoadBankOpenUnderside',L+'-2*$LoadShell',W+'-2*$LoadShell',
        H+'-$LoadShell+.10 mm','-'+L+'/2+$LoadShell','-'+W+'/2+$LoadShell',z+'-.10 mm')
    shell=B.cut('LoadBankShell',outer,cavity);cuts=[]
    # Eight narrow block divisions per notional longitudinal pack, scored on sides.
    for k in range(1,24):
        x='-'+L+'/2+('+str(k)+')*'+L+'/24'
        for sy in (-1,1):
            yy='-'+W+'/2-.02 mm' if sy<0 else W+'/2-$LoadJointDepth'
            cuts.append(B.box('LoadVerticalJoint'+str(k)+str(sy),'$LoadJointWidth','$LoadJointDepth+.04 mm',H+'+.20 mm',
                 '('+x+')-$LoadJointWidth/2',yy,z+'-.10 mm'))
    for k in range(1,5):
        zz='$DeckHeight+2*$LoadPackHeight*'+str(k)+'/5'
        for sy in (-1,1):
            yy='-'+W+'/2-.02 mm' if sy<0 else W+'/2-$LoadJointDepth'
            cuts.append(B.box('LoadHorizontalJoint'+str(k)+str(sy),L+'+.10 mm','$LoadJointDepth+.04 mm','$LoadJointWidth',
                  '-'+L+'/2-.05 mm',yy,zz))
    for k in (-.5,.5):
        xx=str(k)+'*($LoadPackLength+$LoadPackGap)'
        cuts.append(B.box('LoadPackCrossJoint'+str(k),'$LoadPackGap',W+'+.10 mm',H+'+.10 mm',
            '('+xx+')-$LoadPackGap/2','-'+W+'/2-.05 mm',z+'+$LoadShell'))
    # Keep a joined concealed skirt: pack boundaries do not create loose solids.
    cuts.append(B.box('LoadTopLongJoint',L+'+.10 mm','$LoadPackGap',.11,'-'+L+'/2-.05 mm','-$LoadPackGap/2','$DeckHeight+2*$LoadPackHeight-.10 mm'))
    shell=B.cut('ScoredBlockLoadShell',shell,B.fuse('LoadScoringTools',cuts));bits=[shell]
    for sx in (-1,1):
        for sy in (-1,1):
            x=str(sx)+'*$LoadFootX';y=str(sy)+'*$LoadFootY';tag=str(sx)+str(sy)
            # Side-connected feet: beams span inward from shell wall to locator.
            by='-$LoadBankWidth/2' if sy<0 else '$LoadFootY-$LoadFootSize/2'
            bh='$LoadBankWidth/2-$LoadFootY+$LoadFootSize/2'
            bits.append(B.box('LoadSupportFoot'+tag,'$LoadFootSize',bh,'$LoadBaseLift+.30 mm',
                '('+x+')-$LoadFootSize/2',by,'$DeckHeight'))
            bits.append(B.cyl('LoadLocatingPin'+tag,'$LoadPinDiameter/2','$LoadPinInsertion+$LoadBaseLift+.30 mm',
                x,y,'$DeckHeight-$LoadPinInsertion'))
    master=B.fuse('ExhibitionBlockBankMaster',bits)
    note(master,'Evidence','Visible two raised grey block groups from110535 exhibition image; all hidden block orientation/count, exact packing, top treatment and supports are provisional. Open bottom and feet are manufacture features, not prototype pallets.')
    # Lower option is a separate native crop with a new closing lid, from the same source.
    lowcut=B.box('LowLoadUpperRemoval',L+'+.20 mm',W+'+.20 mm',30,'-'+L+'/2-.10 mm','-'+W+'/2-.10 mm','$DeckHeight+$LoadPackHeight')
    lowbase=B.cut('LowLoadCrop',master,lowcut)
    lowlid=B.box('LowLoadClosingTop',L,W,'$LoadShell','-'+L+'/2','-'+W+'/2','$DeckHeight+$LoadPackHeight-$LoadShell')
    low=B.fuse('RepresentativeLowBankMaster',[lowbase,lowlid])
    for prefix,definition,desc in [('Load_Bank_',master,'Exhibition silhouette interpretation; exact packing provisional'),
                                  ('Load_Low_Bank_',low,'Representative lower block load; not dated110535 consignment')]:
        for end in (-1,1):
            tag='A' if end<0 else 'B';o=B.link(prefix+tag,definition)
            B.ex(o,'LinkPlacement.Base.x',str(end)+'*$LoadBankCentreX')
            addpart(parts,prefix+tag,o,'resin',desc,(0,0,55),BLOCK,option=True,load=True,master=definition.Name)
    return parts

def build_new_coupons(B):
    parts=[]
    def coupon(i,o,desc):return addpart(parts,i,o,'resin',desc,(0,0,0),(.28,.45,.54),coupon=True)
    base=B.box('ExtensionFitCouponBase',28,8,3.2,0,0,0);holes=[]
    for k,c in enumerate((.10,.15,.20)):
        holes.append(B.cyl('ExtensionFitTrial'+str(k),'$ExtensionSpigotDiameter/2+'+str(c)+' mm',2.0,5+9*k,4,1.3))
    coupon('Coupon_Extension_Sockets',B.cut('ExtensionFitCoupon',base,B.fuse('ExtensionFitTools',holes)),
            'Extension peg socket RADIAL clearances0.10/0.15/0.20mm; use actual male peg')
    bits=[B.box('ExtensionMaleCouponBase',23,8,1.2,0,0,0)]
    for k in range(3):bits.append(B.cyl('ExtensionTrialPeg'+str(k),'$ExtensionSpigotDiameter/2','$ExtensionSpigotLength+.10 mm',4+7*k,4,1.1))
    coupon('Coupon_Extension_Pegs',B.fuse('ExtensionMaleCoupon',bits),'Actual extension peg diameter and insertion length; same resin orientation comparison')
    base=B.box('LoadFitCouponBase',28,9,3.0,0,0,0);holes=[]
    for k,c in enumerate((.10,.15,.20)):
        holes.append(B.cyl('LoadFitTrial'+str(k),'$LoadPinDiameter/2+'+str(c)+' mm',1.0,5+9*k,4.5,2.1))
    coupon('Coupon_Load_Locators',B.cut('LoadFitCoupon',base,B.fuse('LoadFitTools',holes)),
            'Load pin sockets0.10/0.15/0.20mm RADIAL; support and retention fit requires actual cured load')
    bits=[B.box('ExtensionDetailCouponBase',28,9,1.2,0,0,0)]
    for k,t in enumerate((.25,.30,.40,.65,.75)):
        bits.append(B.box('ExtensionDetailFin'+str(k),3.5,t,5.0,1+5.3*k,3,1.1))
    coupon('Coupon_Extension_Sections',B.fuse('ExtensionDetailCoupon',bits),
            'Extension channel/web fin comparison0.25/0.30/0.40/0.65/0.75mm; handling and paint trial')
    return parts

def build_display_support(B):
    """Separate FDM trestle for the inherited non-working lowered-door study."""
    x='-.5*$DoorPitch';y='-$BodyWidth/2-.03 mm-$DoorHeight*sin($LoadingDoorAngle)+1 mm'
    height='$DeckHeight+$JointClearance+.12 mm+$DoorHeight*cos($LoadingDoorAngle)-.35 mm'
    foot=B.box('DisplayTrestleFoot',23,7,1.2,'('+x+')-11.5 mm','('+y+')-3.5 mm',0)
    tower=B.box('DisplayTrestleTower',18,3,'('+height+')-1.1 mm','('+x+')-9 mm','('+y+')-1.5 mm',1.1)
    o=B.fuse('StaticDoorDisplayTrestle',[foot,tower]);parts=[]
    addpart(parts,'Optional_Static_Door_Trestle',o,'fdm',
        'Removable display support; add soft packing to meet lowered door, no operating mechanism',(0,0,0),(.28,.36,.40),optional=True,jig=True)
    note(o,'Use','Static assembly study only, not a photographed110535 unloading scene. Adjust soft top packing after physical trial. Do not leave on running wagon.')
    return parts

def add_trestle_presentation(doc,parts,configs):
    cfg=next(c for c in configs if c['name']=='StaticLoading')
    group=doc.getObject(cfg['group']);group.Label='08 Static unloading study | unobserved pose, separate support'
    part=next(c for c in parts if c.get('jig'))
    q=doc.addObject('App::Link','L_DisplayTrestle');q.setLink(part['object']);q.LinkTransform=True;group.addObject(q)
    note(q,'SourcePart',part['id']);m=q.LinkPlacement.toMatrix()
    cfg['items'].append(dict(id=part['id'],source_id=part['id'],link=q.Name,
        matrix_row_major=[getattr(m,'A'+str(i)+str(j)) for i in range(1,5) for j in range(1,5)]))
    cfg['acceptance']='Geometrically supported non-working door study; no specific110535 unloading photograph. Trestle and soft packing required; physical trial NOT RUN.'

def make_load_presentations(doc,parts):
    configs=[]
    empty=[c for c in parts if not any(c.get(k) for k in ('coupon','optional','option'))]
    for name,prefix,loadprefix,label in [
        ('ExhibitionLoad','X_','Load_Bank_','10 Exhibition load | observed silhouette, inferred packing'),
        ('RepresentativeLowLoad','Q_','Load_Low_Bank_','11 Lower block load | representative provisional option')]:
        group=doc.addObject('App::DocumentObjectGroup',name);group.Label=label
        note(group,'Evidence','Share actual component definitions. Hide other presentation groups first. Pack dimensions and hidden packing provisional; load weight/physical trials NOT RUN.')
        rows=[]
        for c in empty+[c for c in parts if c['id'].startswith(loadprefix)]:
            q=doc.addObject('App::Link',prefix+c['id']);q.setLink(c['object']);q.LinkTransform=True;group.addObject(q)
            note(q,'SourcePart',c['id']);rows.append(dict(id=c['id'],source_id=c['id'],link=q.Name))
        configs.append(dict(name=name,group=group.Name,prefix=prefix,items=rows,acceptance='Photographic silhouette interpretation; physical and complete historical acceptance NOT RUN'))
    doc.recompute()
    for cfg in configs:
        for row in cfg['items']:
            m=doc.getObject(row['link']).LinkPlacement.toMatrix()
            row['matrix_row_major']=[getattr(m,'A'+str(i)+str(j)) for i in range(1,5) for j in range(1,5)]
    return configs
