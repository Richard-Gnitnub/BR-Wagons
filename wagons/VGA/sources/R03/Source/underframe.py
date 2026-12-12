"""Native VGA R03 resin-development underframe and provisional running interfaces.

The VG001C dimensional datums govern the envelope. Undimensioned detail is a
photograph/drawing-informed representation, not a surveyed engineering drawing.
Every printable shape is a standard FreeCAD feature. No Python proxy is stored.
R03 reduces selected supported detail allowances for resin trials. Its finer
sections have not been physically qualified on a Form Studio 1.
"""
import math
from native import App, Part, V, Builder, parameter, driven, note, valid


def build_underframe(doc, group):
    b=Builder(doc,group)
    u=doc.addObject('App::DocumentObjectGroup','UFrame')
    u.Label='04 Underframe details - inferred and assembly dimensions'
    values=[
      ('SolebarWeb',0.9,'Retained structural web thickness, inward from deck edge; not reduced for resin.'),
      ('SolebarFlangeWidth',1.35,'Native inward channel flange width; R01 envelope retained.'),
      ('SolebarFlangeThickness',0.42,'Lower channel flange thickness; printing allowance.'),
      ('CrossmemberWeb',0.45,'Retained inward I-section web; R02 printing allowance retained for structural handling.'),
      ('CrossmemberFlange',0.30,'Retained I-section flange thickness; resin support removal still needs a physical trial.'),
      ('SolebarEndBottom',11.1,'Drawing-scaled/inferred ARL; not explicitly dimensioned.'),
      ('SolebarCentreBottom',7.1,'Drawing-scaled/inferred ARL; not explicitly dimensioned.'),
      ('SolebarTaperOuterInset',16.0,'Offset inward from each axle centre to taper start.'),
      ('SolebarTaperInnerInset',29.0,'Offset inward from each axle centre to taper finish.'),
      ('ModuleLength',30.8,'Removable rigid suspension-module upper plate.'),
      ('ModulePlateThickness',1.1,'Retained structural mounting plate thickness; do not infer a thinner section from pixel size.'),
      ('ModuleScrewOffset',13.3,'Two M1.6 screws per module at +/-this axle offset.'),
      ('AxleboxDepth',4.2,'Inboard seat face to cosmetic axlebox face, inferred/adjusted.'),
      ('AxleboxWidth',5.6,'Axlebox main case length in X; inferred.'),
      ('AxleboxHeight',4.6,'Case height centred on axle; inferred.'),
      ('CaseCorner',0.60,'Chamfered axlebox rear casting corners; photographic shape inference.'),
      ('CaseNoseLength',1.20,'Tapered axlebox front casting, within the preserved total depth.'),
      ('CaseNoseRadius',2.05,'Rear radius of tapered front casting; photographic approximation.'),
      ('CaseFaceRadius',1.75,'Front casting radius behind the existing circular cover.'),
      ('AxleboxBoltRadius',0.12,'Six source-derived cover heads: R03 trial diameter0.24mm, reduced from R02 diameter0.32mm. Prototype size remains unresolved.'),
      ('AxleboxBoltRelief',0.10,'R03 exposed cover-head relief above the cap face, with0.05mm native overlap retained. Trial printing allowance, not measured prototype relief.'),
      ('AxleboxBoltCircle',1.42,'Source-derived cover fastener pitch radius; prototype heads not photograph-resolved.'),
      ('HornPlateThickness',0.60,'Cosmetic U-shaped axleguard plate, behind the spring/cover.'),
      ('SpringHalfLength',8.50,'Scaled210550 photo leaf-eye half-span about8.5mm, uncertainty approximately1mm.'),
      ('SpringLeafShortening',1.15,'Progressive leaf half-length reduction; visual inference.'),
      ('SpringRadius',35.0,'Representational circular leaf camber radius.'),
      ('SpringLeafThickness',0.28,'R03 resin trial leaf section, reduced from R02 0.32mm. Five leaves retain native overlaps and a connected rear pack.'),
      ('SpringSeamWidth',0.15,'R03 shallow visible leaf-separation trial width; no detached leaves or functional springing.'),
      ('SpringSeamDepth',0.18,'R03 outer-face relief trial depth; leaves a connected2.12mm rear pack at baseline.'),
      ('SpringWidth',2.3,'Representational leaf pack transverse width.'),
      ('SpringCentreOffset',4.0,'Main leaf bottom above axle; inferred.'),
      ('LinkUpperHalfSpan',8.30,'Scaled photo upper long-link pin offset from axle; approximate.'),
      ('LinkLowerHalfSpan',11.00,'Scaled photo lower pin offset; outward-sloping long links.'),
      ('LinkUpperZ',11.55,'Photo-informed upper pin height; not a drawing dimension.'),
      ('LinkLowerZ',7.50,'Photo-informed lower pin height; not a drawing dimension.'),
      ('LinkFaceWidth',1.15,'Long-link strap face width; printing-adjusted visual estimate.'),
      ('LinkPinLip',0.08,'Small positive boss overlap beyond strap edges; avoids tangent-only Boolean contacts.'),
      ('LinkStrapThickness',0.35,'R03 resin trial thickness, reduced from R02 0.45mm; both straps remain connected by transverse pin bosses.'),
      ('LinkSlotWidth',0.42,'Open slot between the represented pin bosses; printing allowance.'),
      ('HandbrakePivotX',-5.30,'Visible-side photo210550 lever pivot relative to wagon centre; approximate.'),
      ('HandbrakeGripX',12.00,'Visible-side photo210550 lever tip; opposite side remains inferred.'),
      ('HandbrakePivotZ',5.85,'Photo210550/210650 cosmetic lever-root datum ARL, approximate +/-0.8mm; actual pivot pin centre is not resolved.'),
      ('HandbrakeGripZ',11.70,'Photo-scaled visible lever grip centre ARL, approximate; opposite-side layout remains inferred.'),
      ('HandbrakeKeeperX',8.90,'Visible-side scaled photo position of slotted lever keeper.'),
      ('HandbrakeKeeperHeight',5.00,'Photo estimate about5.2mm; retained vertical slot representation.'),
      ('HandbrakeKeeperWidth',1.25,'Keeper outside width; two supported rails around the slot.'),
      ('HandbrakeKeeperSlot',0.45,'Keeper clear slot width; printing-adjusted approximation.'),
      ('ReservoirStrapThickness',0.12,'R03 supported band-relief trial, reduced from R02 0.18mm; band width and reservoir envelope retained.'),
      ('CouplingWall',0.8,'Printed socket wall; coupon/physical clipping still required.'),
      ('CouplingArmThickness',1.2,'Rigid pivoting drawbar thickness.'),
      ('CouplingPostDiameter',4.6,'Chassis pivot spigot outer diameter.'),
      ('CouplingPivotGap',0.2,'Radial clearance; validate fit coupon.'),
      ('CouplingBossRadius',3.6,'Drawbar pivot boss outer radius.'),
      ('BallastWall',1.0,'Separate ballast well wall.'),
      ('BallastLidThickness',1.2,'Removable cover, two M2 screws.'),
      ('BallastScrewOffset',4.0,'Screw beyond nominal ballast pocket end.'),
    ]
    for k,v,t in values:
        parameter(u,k,v,t,typ='App::PropertyDistance' if k=='HandbrakePivotX' else 'App::PropertyLength')
    driven(u,'ChassisLength','D.HeadstockLength - 2 * (Fit.EndWall + Fit.FitGap)')
    driven(u,'ModuleTopZ','Fit.DeckBottom')
    driven(u,'ModuleBottomZ','UFrame.ModuleTopZ - UFrame.ModulePlateThickness')
    driven(u,'CarrierInnerY','Fit.BearingCarrierGap / 2')
    driven(u,'CarrierOuterY','UFrame.CarrierInnerY + UFrame.AxleboxDepth')
    driven(u,'MountInnerY','UFrame.CarrierInnerY - 0.8mm')
    driven(u,'MountOuterY','Fit.DeckWidth / 2 - 1.35mm - Fit.FitGap - 0.2mm')
    driven(u,'MountScrewY','(UFrame.MountInnerY + UFrame.MountOuterY) / 2')
    driven(u,'PivotX','D.HeadstockLength / 2 - Fit.CouplingPivotInset')
    driven(u,'SocketMouthX','D.OverallLength / 2 - Fit.CouplingSetback')
    driven(u,'DrawbarLength','UFrame.SocketMouthX - UFrame.PivotX')
    driven(u,'DrawbarTopZ','Fit.CouplingCeiling + UFrame.CouplingWall - Fit.FitGap')
    driven(u,'DrawbarBottomZ','UFrame.DrawbarTopZ - UFrame.CouplingArmThickness')
    driven(u,'PivotPostBottomZ','UFrame.DrawbarBottomZ - Fit.FitGap')
    note(u,'Evidence','VG001C controls wheelbase, floor, headstocks and wheel datum. R02 suspension span, inclined long links and visible handbrake layout use scaled primary photographs210550/210650. Exact sections, hidden pneumatic fittings and the opposite handbrake arrangement remain inferred. R01 running and mounting datums are preserved.')
    note(u,'R03ManufacturingBasis','Form Studio 1 resin-development candidate. Selected supported relief and link/leaf sections are finer; accepted prototype layout, structural mount plate, wheel/bearing/coupling interfaces and core section thicknesses are retained. Physical washing, curing, support-removal and handling trials are outstanding.')
    note(u,'RunningGear','Rigid cosmetic long-link/leaf suspension, not functional compensation or springing. Bearing and coupling interfaces remain provisional pending actual bought-part measurements and fit coupons.')
    doc.recompute()
    pieces=[];holes=[];parts={};refs={}
    deck=b.box('UF_Deck','UFrame.ChassisLength','Fit.DeckWidth','Fit.DeckThickness','-UFrame.ChassisLength/2','-Fit.DeckWidth/2','Fit.DeckBottom');pieces.append(deck)
    # Proper tapered fishbelly outlines, with native channel web and flange solids.
    for side in [-1,1]:
        tag='L' if side<0 else 'R'
        y='-Fit.DeckWidth/2' if side<0 else 'Fit.DeckWidth/2-UFrame.SolebarWeb'
        outer='D.Wheelbase/2-UFrame.SolebarTaperOuterInset'
        inner='D.Wheelbase/2-UFrame.SolebarTaperInnerInset'
        outline=[('-UFrame.ChassisLength/2',y,'Fit.DeckBottom+0.05mm'),('UFrame.ChassisLength/2',y,'Fit.DeckBottom+0.05mm'),('UFrame.ChassisLength/2',y,'UFrame.SolebarEndBottom'),(outer,y,'UFrame.SolebarEndBottom'),(inner,y,'UFrame.SolebarCentreBottom'),('-('+inner+')',y,'UFrame.SolebarCentreBottom'),('-('+outer+')',y,'UFrame.SolebarEndBottom'),('-UFrame.ChassisLength/2',y,'UFrame.SolebarEndBottom')]
        web=b.extrude('UF_SolebarWeb'+tag,b.poly('UF_SolebarOutline'+tag,outline),(0,1,0),'UFrame.SolebarWeb');pieces.append(web)
        fy='-Fit.DeckWidth/2' if side<0 else 'Fit.DeckWidth/2-UFrame.SolebarFlangeWidth'
        bottom=[('-UFrame.ChassisLength/2',fy,'UFrame.SolebarEndBottom'),('-('+outer+')',fy,'UFrame.SolebarEndBottom'),('-('+inner+')',fy,'UFrame.SolebarCentreBottom'),(inner,fy,'UFrame.SolebarCentreBottom'),(outer,fy,'UFrame.SolebarEndBottom'),('UFrame.ChassisLength/2',fy,'UFrame.SolebarEndBottom'),('UFrame.ChassisLength/2',fy,'UFrame.SolebarEndBottom+UFrame.SolebarFlangeThickness'),(outer,fy,'UFrame.SolebarEndBottom+UFrame.SolebarFlangeThickness'),(inner,fy,'UFrame.SolebarCentreBottom+UFrame.SolebarFlangeThickness'),('-('+inner+')',fy,'UFrame.SolebarCentreBottom+UFrame.SolebarFlangeThickness'),('-('+outer+')',fy,'UFrame.SolebarEndBottom+UFrame.SolebarFlangeThickness'),('-UFrame.ChassisLength/2',fy,'UFrame.SolebarEndBottom+UFrame.SolebarFlangeThickness')]
        pieces.append(b.extrude('UF_SolebarBottomFlange'+tag,b.poly('UF_BottomFlangeOutline'+tag,bottom),(0,1,0),'UFrame.SolebarFlangeWidth'))
        pieces.append(b.box('UF_SolebarTopFlange'+tag,'UFrame.ChassisLength','UFrame.SolebarFlangeWidth',0.45,'-UFrame.ChassisLength/2',fy,'Fit.DeckBottom-0.40mm'))
    for i,x in enumerate(['-D.Wheelbase/2+19mm','0mm','D.Wheelbase/2-19mm','-UFrame.ChassisLength/2+4mm','UFrame.ChassisLength/2-4mm']):
        # An I section replaces the solid rectangular representation, retaining
        # its outer envelope and 0.05mm deck overlap.
        cy='-Fit.DeckWidth/2+UFrame.SolebarWeb'; z0='Fit.DeckBottom-1.45mm'; z1='Fit.DeckBottom+0.05mm'
        ip=[('-0.6mm',z0),('0.6mm',z0),('0.6mm','('+z0+')+UFrame.CrossmemberFlange'),
            ('UFrame.CrossmemberWeb/2','('+z0+')+UFrame.CrossmemberFlange'),('UFrame.CrossmemberWeb/2','('+z1+')-UFrame.CrossmemberFlange'),
            ('0.6mm','('+z1+')-UFrame.CrossmemberFlange'),('0.6mm',z1),('-0.6mm',z1),
            ('-0.6mm','('+z1+')-UFrame.CrossmemberFlange'),('-UFrame.CrossmemberWeb/2','('+z1+')-UFrame.CrossmemberFlange'),
            ('-UFrame.CrossmemberWeb/2','('+z0+')+UFrame.CrossmemberFlange'),('-0.6mm','('+z0+')+UFrame.CrossmemberFlange')]
        section=b.poly('UF_CrossmemberSection'+str(i),[('('+x+')+('+xx+')',cy,zz) for xx,zz in ip])
        pieces.append(b.extrude('UF_Crossmember'+str(i),section,(0,1,0),'Fit.DeckWidth-2*UFrame.SolebarWeb'))
    # Parent end tabs rest on the deck; four clear through-holes retain them.
    for sx in [-1,1]:
        for sy in [-1,1]:
            holes.append(b.cyl('UF_EndMountHole'+str(sx).replace('-','m')+str(sy).replace('-','m'),'Fit.M2Clearance/2','Fit.DeckThickness+6mm',str(sx)+'*(D.HeadstockLength/2-4.5mm)',sy*10,'Fit.DeckBottom-3mm'))
    # Rigid removable suspension modules. Each module is one connected solid.
    for ax in [-1,1]:
        cx=str(ax)+'*D.Wheelbase/2'
        for side in [-1,1]:
            name=('A' if ax>0 else 'B')+('R' if side>0 else 'L')
            yy='UFrame.MountInnerY' if side>0 else '-UFrame.MountOuterY'
            module=[b.box('SM_Plate'+name,'UFrame.ModuleLength','UFrame.MountOuterY-UFrame.MountInnerY','UFrame.ModulePlateThickness','('+cx+')-UFrame.ModuleLength/2',yy,'UFrame.ModuleBottomZ')]
            ycase='UFrame.CarrierInnerY' if side>0 else '-UFrame.CarrierOuterY'
            # A chamfered rear bearing carrier and tapered front casting replace
            # the exposed square block. The inner face and bore remain exact.
            casepts=[('-UFrame.AxleboxWidth/2+UFrame.CaseCorner','-UFrame.AxleboxHeight/2'),
                     ('UFrame.AxleboxWidth/2-UFrame.CaseCorner','-UFrame.AxleboxHeight/2'),
                     ('UFrame.AxleboxWidth/2','-UFrame.AxleboxHeight/2+UFrame.CaseCorner'),
                     ('UFrame.AxleboxWidth/2','UFrame.AxleboxHeight/2-UFrame.CaseCorner'),
                     ('UFrame.AxleboxWidth/2-UFrame.CaseCorner','UFrame.AxleboxHeight/2'),
                     ('-UFrame.AxleboxWidth/2+UFrame.CaseCorner','UFrame.AxleboxHeight/2'),
                     ('-UFrame.AxleboxWidth/2','UFrame.AxleboxHeight/2-UFrame.CaseCorner'),
                     ('-UFrame.AxleboxWidth/2','-UFrame.AxleboxHeight/2+UFrame.CaseCorner')]
            casey='UFrame.CarrierInnerY' if side>0 else '-UFrame.CarrierInnerY'
            casepoly=b.poly('SM_CaseOutline'+name,[('('+cx+')+('+xx+')',casey,'Fit.AxleZ+('+zz+')') for xx,zz in casepts])
            module.append(b.extrude('SM_CaseRear'+name,casepoly,(0,side,0),'UFrame.AxleboxDepth-UFrame.CaseNoseLength+0.05mm'))
            nosey=str(side)+'*(UFrame.CarrierOuterY-UFrame.CaseNoseLength)'
            module.append(b.cone('SM_CaseTaper'+name,'UFrame.CaseNoseRadius','UFrame.CaseFaceRadius','UFrame.CaseNoseLength',cx,nosey,'Fit.AxleZ',(0,side,0)))
            # Photo-based U-shaped horn plate, distinct from the bearing carrier.
            # Its thickness is a printing choice; its top still joins the old plate.
            wy='UFrame.MountOuterY-UFrame.HornPlateThickness' if side>0 else '-UFrame.MountOuterY'
            hp=[('-6.8mm','UFrame.ModuleBottomZ+0.05mm'),('6.8mm','UFrame.ModuleBottomZ+0.05mm'),
                ('3.8mm','Fit.AxleZ-3.2mm'),('-3.8mm','Fit.AxleZ-3.2mm')]
            hi=[('-4.9mm','UFrame.ModuleBottomZ-0.55mm'),('4.9mm','UFrame.ModuleBottomZ-0.55mm'),
                ('2.8mm','Fit.AxleZ-2.55mm'),('-2.8mm','Fit.AxleZ-2.55mm')]
            horn=b.extrude('SM_HornPlateOuter'+name,b.poly('SM_HornOutline'+name,[('('+cx+')+('+xx+')',wy,zz) for xx,zz in hp]),(0,1,0),'UFrame.HornPlateThickness')
            void=b.extrude('SM_HornOpening'+name,b.poly('SM_HornOpeningOutline'+name,[('('+cx+')+('+xx+')','('+wy+')-0.1mm',zz) for xx,zz in hi]),(0,1,0),'UFrame.HornPlateThickness+0.2mm')
            module.append(b.cut('SM_Axleguard'+name,horn,void))
            # Five individual circular-arc leaves with changing lengths.
            spry='UFrame.MountOuterY-UFrame.SpringWidth' if side>0 else '-UFrame.MountOuterY'
            for j in range(5):
                centre='Fit.AxleZ+UFrame.SpringCentreOffset+UFrame.SpringRadius-'+str(j)+'*UFrame.SpringLeafThickness'
                outerc=b.cyl('SM_LeafOuter'+name+str(j),'UFrame.SpringRadius','UFrame.SpringWidth',cx,spry,centre,(0,1,0))
                innerc=b.cyl('SM_LeafInner'+name+str(j),'UFrame.SpringRadius-UFrame.SpringLeafThickness-0.03mm','UFrame.SpringWidth+0.4mm',cx,'('+spry+')-0.2mm',centre,(0,1,0))
                ring=b.cut('SM_LeafRing'+name+str(j),outerc,innerc)
                crop=b.box('SM_LeafClip'+name+str(j),'2*(UFrame.SpringHalfLength-'+str(j)+'*UFrame.SpringLeafShortening)','UFrame.SpringWidth+0.2mm',5.8,'('+cx+')-UFrame.SpringHalfLength+'+str(j)+'*UFrame.SpringLeafShortening','('+spry+')-0.1mm','Fit.AxleZ+1.8mm')
                module.append(b.common('SM_Leaf'+name+str(j),ring,crop))
            module.append(b.box('SM_CentreStrap'+name,1.4,'UFrame.SpringWidth+0.2mm',4.0,'('+cx+')-0.7mm','('+spry+')-0.1mm','Fit.AxleZ+1.8mm'))
            # Outward-sloping long links, traced from the visible suspension.
            # Two thin straps and connecting pins replace the vertical solid bars.
            linkslots=[]
            for q in [-1,1]:
                qs=str(q); tag=name+qs.replace('-','m')
                xt='('+cx+')+'+qs+'*UFrame.LinkUpperHalfSpan'; xb='('+cx+')+'+qs+'*UFrame.LinkLowerHalfSpan'
                module.append(b.box('SM_UpperLinkMount'+tag,'UFrame.LinkFaceWidth','UFrame.SpringWidth',
                    'UFrame.ModuleBottomZ-UFrame.LinkUpperZ+0.15mm','('+xt+')-UFrame.LinkFaceWidth/2',spry,'UFrame.LinkUpperZ-0.1mm'))
                for face,ly in [('Back',spry),('Front','('+spry+')+UFrame.SpringWidth-UFrame.LinkStrapThickness')]:
                    pts=[('('+xt+')-UFrame.LinkFaceWidth/2',ly,'UFrame.LinkUpperZ'),('('+xt+')+UFrame.LinkFaceWidth/2',ly,'UFrame.LinkUpperZ'),
                         ('('+xb+')+UFrame.LinkFaceWidth/2',ly,'UFrame.LinkLowerZ'),('('+xb+')-UFrame.LinkFaceWidth/2',ly,'UFrame.LinkLowerZ')]
                    module.append(b.extrude('SM_LinkStrap'+tag+face,b.poly('SM_LinkStrapOutline'+tag+face,pts),(0,1,0),'UFrame.LinkStrapThickness'))
                for loc,xp,zp in [('Upper',xt,'UFrame.LinkUpperZ'),('Lower',xb,'UFrame.LinkLowerZ')]:
                    module.append(b.cyl('SM_LinkPin'+tag+loc,'UFrame.LinkFaceWidth/2+UFrame.LinkPinLip','UFrame.SpringWidth+0.20mm',xp,'('+spry+')-0.10mm',zp,(0,1,0)))
                # A bounded window keeps both circular pin bosses intact.
                ratio='0.7mm/(UFrame.LinkUpperZ-UFrame.LinkLowerZ)'
                sx1='('+xt+')+(('+xb+')-('+xt+'))*('+ratio+')'
                sx2='('+xb+')-(('+xb+')-('+xt+'))*('+ratio+')'
                ly='('+spry+')-0.2mm'
                pts=[('('+sx1+')-UFrame.LinkSlotWidth/2',ly,'UFrame.LinkUpperZ-0.7mm'),('('+sx1+')+UFrame.LinkSlotWidth/2',ly,'UFrame.LinkUpperZ-0.7mm'),
                     ('('+sx2+')+UFrame.LinkSlotWidth/2',ly,'UFrame.LinkLowerZ+0.7mm'),('('+sx2+')-UFrame.LinkSlotWidth/2',ly,'UFrame.LinkLowerZ+0.7mm')]
                linkslots.append(b.extrude('SM_LinkWindow'+tag,b.poly('SM_LinkWindowOutline'+tag,pts),(0,1,0),'UFrame.SpringWidth+0.4mm'))
            capy='UFrame.CarrierOuterY-0.05mm' if side>0 else '-UFrame.CarrierOuterY+0.05mm'
            module.append(b.cyl('SM_AxleboxCap'+name,1.65,0.55,cx,capy,'Fit.AxleZ',(0,side,0)))
            module.append(b.cyl('SM_AxleboxBoss'+name,1.20,0.72,cx,capy,'Fit.AxleZ',(0,side,0)))
            # Six visible cover heads are present in the supplied source mesh.
            # Retain that useful detail without asserting an exact prototype bolt spec.
            for j in range(6):
                a=math.radians(j*60)
                xx='('+cx+')+UFrame.AxleboxBoltCircle*'+str(math.cos(a))
                zz='Fit.AxleZ+UFrame.AxleboxBoltCircle*'+str(math.sin(a))
                yy='('+capy+')+'+str(side)+'*0.50mm'
                module.append(b.cyl('SM_CoverFastener'+name+str(j),'UFrame.AxleboxBoltRadius','UFrame.AxleboxBoltRelief+0.05mm',xx,yy,zz,(0,side,0)))
            # Refine the connected suspension and cover subassemblies before
            # their final native fuse. This avoids a multi-way coincident-face
            # OCCT ambiguity without a long, slow chain of intermediate fuses.
            core=b.fuse('SM_CastingCore'+name,module[:10])
            leftlink=b.fuse('SM_LinkAssemblyLeft'+name,module[10:15])
            rightlink=b.fuse('SM_LinkAssemblyRight'+name,module[15:20])
            cover=b.fuse('SM_CoverAssembly'+name,module[-8:])
            modbase=core
            for index,addition in enumerate([leftlink,rightlink,cover]):
                joined=b.add('Part::Fuse','SM_Casting'+name+str(index))
                joined.Base=modbase;joined.Tool=addition;joined.Refine=True
                modbase=joined
            mh=list(linkslots)
            # Four shallow arc reliefs retain visible leaf seams after fusion.
            for j in range(1,5):
                seam_y='('+spry+')+UFrame.SpringWidth-UFrame.SpringSeamDepth' if side>0 else '('+spry+')-0.1mm'
                seam_z='Fit.AxleZ+UFrame.SpringCentreOffset+UFrame.SpringRadius-'+str(j-1)+'*UFrame.SpringLeafThickness'
                ringout=b.cyl('SM_SeamOuter'+name+str(j),'UFrame.SpringRadius+UFrame.SpringSeamWidth/2','UFrame.SpringSeamDepth+0.1mm',cx,seam_y,seam_z,(0,1,0))
                ringin=b.cyl('SM_SeamInner'+name+str(j),'UFrame.SpringRadius-UFrame.SpringSeamWidth/2','UFrame.SpringSeamDepth+0.3mm',cx,'('+seam_y+')-0.1mm',seam_z,(0,1,0))
                ring=b.cut('SM_SeamRing'+name+str(j),ringout,ringin)
                crop=b.box('SM_SeamCrop'+name+str(j),'2*(UFrame.SpringHalfLength-'+str(j)+'*UFrame.SpringLeafShortening)',
                           'UFrame.SpringWidth+0.4mm',4.0,'('+cx+')-UFrame.SpringHalfLength+'+str(j)+'*UFrame.SpringLeafShortening','('+spry+')-0.2mm','Fit.AxleZ+1.8mm')
                seam=b.common('SM_LeafSeamRange'+name+str(j),ring,crop)
                clampkeep=b.box('SM_ClampSeamKeepout'+name+str(j),1.6,'UFrame.SpringWidth+0.6mm',4.2,
                                '('+cx+')-0.8mm','('+spry+')-0.3mm','Fit.AxleZ+1.7mm')
                mh.append(b.cut('SM_LeafSeam'+name+str(j),seam,clampkeep))
            borey='UFrame.CarrierInnerY-0.05mm' if side>0 else '-UFrame.CarrierInnerY+0.05mm'
            mh.append(b.cyl('SM_BearingSeat'+name,'Fit.BearingSeatDiameter/2','Fit.BearingSeatDepth+0.05mm',cx,borey,'Fit.AxleZ',(0,side,0)))
            for q in [-1,1]:
                sx='('+cx+')+'+str(q)+'*UFrame.ModuleScrewOffset'
                sy=str(side)+'*UFrame.MountScrewY'
                mh.append(b.cyl('SM_FixHole'+name+str(q).replace('-','m'),'Fit.M16Clearance/2',8,sx,sy,'UFrame.ModuleBottomZ-2mm'))
                holes.append(b.cyl('UF_SuspensionHole'+name+str(q).replace('-','m'),'Fit.M16Clearance/2','Fit.DeckThickness+1mm',sx,sy,'Fit.DeckBottom-0.5mm'))
            mod=b.cut('Suspension_'+name,modbase,b.fuse('SM_AllHoles'+name,mh))
            note(mod,'Interface','Rigid removable cosmetic suspension; original two M1.6 screw and bearing datums retained. Seat nominal2.20x2.60mm; actual bearing/axle seating requires measurement/coupon.')
            note(mod,'DetailEvidence','R02 photo-scaled shorter leaf packs and inclined long links are retained. R03 uses trial diameter0.24mm cover heads,0.10mm exposed relief,0.28mm leaves,0.15x0.18mm shallow seams and0.35mm straps. These are resin manufacturing allowances; native rear material remains connected. Opposite modules repeat common suspension form, not vehicle-specific hidden fittings.')
            parts['suspension_'+name]=mod
    # Eight clasp shoes with true circular tread-facing surfaces, plus hangers.
    for ax in [-1,1]:
        cx=str(ax)+'*D.Wheelbase/2'
        for sy in [-1,1]:
            yy='Fit.BackToBack/2+0.65mm' if sy>0 else '-Fit.BackToBack/2-Fit.WheelWidth+0.35mm'
            width='Fit.WheelWidth-1mm'
            for sx in [-1,1]:
                tag=('A' if ax>0 else 'B')+('R' if sy>0 else 'L')+('O' if sx>0 else 'I')
                r='Fit.WheelDiameter/2+Fit.BrakeGap'
                outer=b.cyl('BrakeOuter'+tag,'('+r+')+0.8mm',width,cx,yy,'Fit.AxleZ',(0,1,0))
                inner=b.cyl('BrakeInner'+tag,r,'('+width+')+0.4mm',cx,'('+yy+')-0.2mm','Fit.AxleZ',(0,1,0))
                ring=b.cut('BrakeRing'+tag,outer,inner)
                cropx=cx if sx>0 else '('+cx+')-12mm'
                crop=b.box('BrakeCrop'+tag,12,'('+width+')+0.2mm',4.6,cropx,'('+yy+')-0.1mm','Fit.AxleZ-2.3mm')
                shoe=b.common('ClaspShoe'+tag,ring,crop);pieces.append(shoe)
                # Approximate narrow vertical brackets, clear of full flange envelope.
                xh='('+cx+')+'+str(sx)+'*(Fit.WheelDiameter/2+Fit.BrakeGap+0.2mm)-0.4mm'
                pieces.append(b.box('BrakeHanger'+tag,0.8,0.75,'Fit.DeckBottom-Fit.AxleZ-1.9mm',xh,'('+yy+')+('+width+')/2-0.375mm','Fit.AxleZ+2mm'))
    # Central pneumatic equipment. Positions are deliberately marked inferred.
    # Refine the retained pneumatic envelopes with dome caps, retaining bands
    # and end flanges. Equipment identity/position is still an inference;
    # no unseen pipe-routing scheme is invented.
    pieces.append(b.cyl('BrakeReservoirBarrel',2.25,16.2,-8.1,5,10.4,(1,0,0)))
    for sx in [-1,1]:
        tag='A' if sx>0 else 'B'
        sphere=b.add('Part::Sphere','ReservoirDomeSphere'+tag);sphere.Radius=3.2625
        sphere.Placement.Base=V(sx*(9-3.2625),5,10.4)
        limit=b.cyl('ReservoirDomeLimit'+tag,2.25,.95,8.05 if sx>0 else -9,5,10.4,(1,0,0))
        pieces.append(b.common('ReservoirDome'+tag,sphere,limit))
    for x in [-6,6]:
        tag=str(x).replace('-','m')
        pieces.append(b.box('ReservoirBracket'+tag,1.3,2.2,'Fit.DeckBottom-11.8mm+0.1mm',x-.65,3.9,11.8))
        bandout=b.cyl('ReservoirStrapOuter'+tag,'2.25mm+UFrame.ReservoirStrapThickness',0.7,x-.35,5,10.4,(1,0,0))
        bandin=b.cyl('ReservoirStrapInner'+tag,2.20,0.9,x-.45,5,10.4,(1,0,0))
        pieces.append(b.cut('ReservoirRetainingStrap'+tag,bandout,bandin))
    pieces.append(b.cyl('ReservoirDrainBoss',0.42,0.65,0,5,7.85))
    pieces.append(b.cyl('BrakeCylinder',1.9,10,-7,-5,10.7,(1,0,0)))
    pieces.append(b.box('BrakeCylinderMount',3.0,2.2,'Fit.DeckBottom-11.6mm+0.1mm',-3,-6.1,11.6))
    pieces.append(b.cyl('BrakeCylinderRearFlange',2.08,.32,-7,-5,10.7,(1,0,0)))
    pieces.append(b.cyl('BrakeCylinderFrontFlange',2.08,.32,2.68,-5,10.7,(1,0,0)))
    pieces.append(b.cyl('BrakePistonCollar',1.0,.50,2.9,-5,10.7,(1,0,0)))
    pieces.append(b.cyl('BrakePiston',0.65,7,2.9,-5,10.7,(1,0,0)))
    # The visible-side layout follows the scaled photograph. The established
    # opposing arrangement on the other side remains an explicitly inferred
    # counterpart rather than a claim of observed vehicle-specific symmetry.
    for sy in [-1,1]:
        tag='R' if sy>0 else 'L'
        y='Fit.DeckWidth/2-0.15mm' if sy>0 else '-Fit.DeckWidth/2-0.45mm'
        xp=str(sy)+'*UFrame.HandbrakePivotX'; xg=str(sy)+'*UFrame.HandbrakeGripX'
        pts=[(xp,y,'UFrame.HandbrakePivotZ-0.3mm'),(xp,y,'UFrame.HandbrakePivotZ+0.3mm'),
             (xg,y,'UFrame.HandbrakeGripZ+0.3mm'),(xg,y,'UFrame.HandbrakeGripZ-0.3mm')]
        pieces.append(b.extrude('HandbrakeLever'+tag,b.poly('HandbrakeLeverOutline'+tag,pts),(0,1,0),0.6))
        pieces.append(b.cyl('HandbrakePivot'+tag,0.8,0.7,xp,y,'UFrame.HandbrakePivotZ',(0,1,0)))
        # The photographs resolve the lever root but not the obscured fulcrum.
        # This narrow backed lug supplies a robust native attachment while its
        # exact prototype bracket outline remains explicitly inferred.
        lug=b.box('HandbrakeRootLug'+tag,1.3,0.6,
                  'UFrame.SolebarCentreBottom+0.55mm-UFrame.HandbrakePivotZ',
                  '('+xp+')-0.65mm',y,'UFrame.HandbrakePivotZ-0.35mm')
        note(lug,'Evidence','Inferred concealed cosmetic lever-root attachment, not a surveyed fulcrum. Root height follows photographs within about0.8mm; running interfaces unchanged.')
        pieces.append(lug)
        # Shallow, backed keeper window: a genuine recess/opening at this
        # external face while the load-bearing solebar remains continuous.
        kx=str(sy)+'*UFrame.HandbrakeKeeperX'; ky='Fit.DeckWidth/2-0.04mm' if sy>0 else '-Fit.DeckWidth/2-0.50mm'
        keeper=b.box('HandbrakeKeeperBlank'+tag,'UFrame.HandbrakeKeeperWidth',0.54,'UFrame.HandbrakeKeeperHeight',
                     '('+kx+')-UFrame.HandbrakeKeeperWidth/2',ky,'UFrame.SolebarCentreBottom+0.5mm')
        slot=b.box('HandbrakeKeeperSlot'+tag,'UFrame.HandbrakeKeeperSlot',0.8,'UFrame.HandbrakeKeeperHeight-0.7mm',
                   '('+kx+')-UFrame.HandbrakeKeeperSlot/2','('+ky+')-0.1mm','UFrame.SolebarCentreBottom+0.85mm')
        pieces.append(b.cut('HandbrakeSlottedKeeper'+tag,keeper,slot))
    # Separate screw-clamped ballast well: chassis retains a flat printing face.
    wellpieces=[];wellholes=[]
    wall=b.box('BallastWellOuter','Fit.BallastLength+2*UFrame.BallastWall','Fit.BallastWidth+2*UFrame.BallastWall','Fit.BallastDepth','-Fit.BallastLength/2-UFrame.BallastWall','-Fit.BallastWidth/2-UFrame.BallastWall','D.FloorZ')
    cavity=b.box('BallastWellVoid','Fit.BallastLength','Fit.BallastWidth','Fit.BallastDepth+0.2mm','-Fit.BallastLength/2','-Fit.BallastWidth/2','D.FloorZ-0.1mm')
    wellpieces.append(b.cut('BallastWell',wall,cavity))
    lid=[b.box('BallastCoverPlate','Fit.BallastLength+2*UFrame.BallastWall','Fit.BallastWidth+2*UFrame.BallastWall','UFrame.BallastLidThickness','-Fit.BallastLength/2-UFrame.BallastWall','-Fit.BallastWidth/2-UFrame.BallastWall','D.FloorZ+Fit.BallastDepth')]
    # Shallow locating lip on lid, open centre to avoid excess material.
    lipout=b.box('BallastLidLipOuter','Fit.BallastLength-2*Fit.FitGap','Fit.BallastWidth-2*Fit.FitGap',0.8,'-Fit.BallastLength/2+Fit.FitGap','-Fit.BallastWidth/2+Fit.FitGap','D.FloorZ+Fit.BallastDepth-0.6mm')
    lipin=b.box('BallastLidLipVoid','Fit.BallastLength-2*Fit.FitGap-1.6mm','Fit.BallastWidth-2*Fit.FitGap-1.6mm',1.0,'-Fit.BallastLength/2+Fit.FitGap+0.8mm','-Fit.BallastWidth/2+Fit.FitGap+0.8mm','D.FloorZ+Fit.BallastDepth-0.7mm')
    lid.append(b.cut('BallastLidLip',lipout,lipin))
    lidh=[]
    for q in [-1,1]:
        x=str(q)+'*(Fit.BallastLength/2+UFrame.BallastScrewOffset)'
        wellpieces.append(b.box('BallastLug'+str(q).replace('-','m'),8,6,'Fit.BallastDepth','('+x+')-4mm',-3,'D.FloorZ'))
        lid.append(b.box('BallastCoverLug'+str(q).replace('-','m'),8,6,'UFrame.BallastLidThickness','('+x+')-4mm',-3,'D.FloorZ+Fit.BallastDepth'))
        wellhole=b.cyl('BallastFixHole'+str(q).replace('-','m'),'Fit.M2Clearance/2','Fit.BallastDepth+Fit.DeckThickness+1mm',x,0,'Fit.DeckBottom-0.3mm')
        holes.append(wellhole);wellholes.append(wellhole)
        lidh.append(b.cyl('BallastLidHole'+str(q).replace('-','m'),'Fit.M2Clearance/2',3,x,0,'D.FloorZ+Fit.BallastDepth-0.2mm'))
    wellpart=b.cut('Ballast_Well',b.fuse('BallastWellUnion',wellpieces),b.fuse('BallastWellHoles',wellholes));parts['ballast_well']=wellpart
    note(wellpart,'Assembly','Separate open-bottom ballast well rests directly on the flat chassis deck; the same two M2 through screws clamp cover, well and deck. No vertical contact clearance. Print well bottom face down.')
    lidpart=b.cut('Ballast_Cover',b.fuse('BallastLidUnion',lid),b.fuse('BallastLidHoles',lidh));parts['ballast_cover']=lidpart
    note(lidpart,'Assembly','Two M2 through screws/nuts secure the lid; ballast must be insulated from screw paths and fixed so it cannot rattle. Pocket nominal52x20x3mm, no mass target claimed.')
    # Chassis pivot collars and hollow locating spigots for pivoting couplings.
    for q in [-1,1]:
        x=str(q)+'*UFrame.PivotX'
        pieces.append(b.cyl('CouplingPivotCollar'+str(q).replace('-','m'),3.6,'Fit.DeckBottom-UFrame.DrawbarTopZ-Fit.FitGap+0.1mm',x,0,'UFrame.DrawbarTopZ+Fit.FitGap'))
        pieces.append(b.cyl('CouplingPivotSpigot'+str(q).replace('-','m'),'UFrame.CouplingPostDiameter/2','UFrame.DrawbarTopZ+Fit.FitGap-UFrame.PivotPostBottomZ+0.1mm',x,0,'UFrame.PivotPostBottomZ'))
        holes.append(b.cyl('CouplingPivotFixHole'+str(q).replace('-','m'),'Fit.M2Clearance/2','D.FloorZ-UFrame.PivotPostBottomZ+0.5mm',x,0,'UFrame.PivotPostBottomZ-0.2mm'))
    chassis=b.cut('Chassis',b.fuse('UF_AllStructure',pieces),b.fuse('UF_AllFixingHoles',holes));parts['chassis']=chassis
    note(chassis,'Assembly','Floor top at D.FloorZ. Four removable suspension modules use8 M1.6 screws/nuts. Endwalls use4 M2 through screws/nuts. Pivoting couplings use2 M2 screws/nuts/printed retainers. Undimensioned solebar and pneumatic detail is inferred.')
    # One local native drawbar definition, referenced by both assembled couplings.
    arm=[b.cyl('CouplingPivotBoss','UFrame.CouplingBossRadius','UFrame.CouplingArmThickness',0,0,'UFrame.DrawbarBottomZ'),b.box('CouplingArm','UFrame.DrawbarLength-Fit.CouplingLength',3.2,'UFrame.CouplingArmThickness',0,-1.6,'UFrame.DrawbarBottomZ')]
    sock=b.box('CouplingSocketOuter','Fit.CouplingLength+UFrame.CouplingWall','Fit.CouplingWidth+2*UFrame.CouplingWall','Fit.CouplingHeight+2*UFrame.CouplingWall','UFrame.DrawbarLength-Fit.CouplingLength-UFrame.CouplingWall','-Fit.CouplingWidth/2-UFrame.CouplingWall','Fit.CouplingCeiling-Fit.CouplingHeight-UFrame.CouplingWall')
    arm.append(sock)
    void=b.box('CouplingSocketVoid','Fit.CouplingLength+0.2mm','Fit.CouplingWidth','Fit.CouplingHeight','UFrame.DrawbarLength-Fit.CouplingLength','-Fit.CouplingWidth/2','Fit.CouplingCeiling-Fit.CouplingHeight')
    pivotvoid=b.cyl('CouplingPivotVoid','UFrame.CouplingPostDiameter/2+UFrame.CouplingPivotGap','UFrame.CouplingArmThickness+0.5mm',0,0,'UFrame.DrawbarBottomZ-0.2mm')
    # Side retention windows are provisional and must be checked with chosen clip.
    latch=b.box('CouplingLatchWindows',1.6,'Fit.CouplingWidth+2*UFrame.CouplingWall+0.2mm',0.8,'UFrame.DrawbarLength-Fit.CouplingLength+1.1mm','-Fit.CouplingWidth/2-UFrame.CouplingWall-0.1mm','Fit.CouplingCeiling-Fit.CouplingHeight/2-0.4mm')
    drawbar=b.cut('Coupling_Drawbar_Definition',b.fuse('CouplingDrawbarUnion',arm),b.fuse('CouplingDrawbarCutters',[void,pivotvoid,latch]))
    note(drawbar,'Interface','Nominal NEM362-style socket3.20x1.75x7.10mm, ceiling8.50mm ARL; retention windows and clip fit provisional. Pivot travel check +/-15deg, no claim of compliance or proven running.')
    refs['coupling_drawbar_definition']=drawbar
    washer=b.cut('Coupling_Retainer_Definition',b.cyl('RetainerOuter',3.6,1.0,0,0,'UFrame.PivotPostBottomZ-1mm'),b.cyl('RetainerBore','Fit.M2Clearance/2',1.4,0,0,'UFrame.PivotPostBottomZ-1.2mm'))
    refs['coupling_retainer_definition']=washer
    for q,tag in [(1,'A'),(-1,'B')]:
        link=b.link('Coupling_Drawbar_'+tag,drawbar,str(q)+'*UFrame.PivotX',0,0,App.Rotation(V(0,0,1),0 if q>0 else 180))
        link.setExpression('LinkPlacement.Rotation.Angle',('AssemblyControls.CouplingAngleA' if q>0 else '180deg + AssemblyControls.CouplingAngleB'))
        parts['coupling_drawbar_'+tag]=link
        parts['coupling_retainer_'+tag]=b.link('Coupling_Retainer_'+tag,washer,str(q)+'*UFrame.PivotX',0,0)
    # Bought-wheelset clearance representations, not printable parts.
    for q,tag in [(1,'A'),(-1,'B')]:
        x=str(q)+'*D.Wheelbase/2'
        ws=[b.cyl('WheelsetAxle'+tag,'Fit.AxleDiameter/2','Fit.AxleLength-2.6mm',x,'-Fit.AxleLength/2+1.3mm','Fit.AxleZ',(0,1,0))]
        ws.append(b.cone('WheelsetTipL'+tag,0,'Fit.AxleDiameter/2',1.3,x,'-Fit.AxleLength/2','Fit.AxleZ',(0,1,0)))
        ws.append(b.cone('WheelsetTipR'+tag,'Fit.AxleDiameter/2',0,1.3,x,'Fit.AxleLength/2-1.3mm','Fit.AxleZ',(0,1,0)))
        for sy in [-1,1]:
            yy='Fit.BackToBack/2' if sy>0 else '-Fit.BackToBack/2-Fit.WheelWidth'
            ws.append(b.cyl('WheelTread'+tag+str(sy).replace('-','m'),'Fit.WheelDiameter/2','Fit.WheelWidth',x,yy,'Fit.AxleZ',(0,1,0)))
            fy='Fit.BackToBack/2' if sy>0 else '-Fit.BackToBack/2-0.45mm'
            ws.append(b.cyl('WheelFlange'+tag+str(sy).replace('-','m'),'Fit.WheelDiameter/2+Fit.FlangeDepth',0.45,x,fy,'Fit.AxleZ',(0,1,0)))
        wheel=b.fuse('Reference_Wheelset_'+tag,ws)
        note(wheel,'Use','BOUGHT PART ENVELOPE ONLY: nominal12mm plain discs,26mm pinpoint axle,2mm axle; wheel/flange widths and back-to-back are assumptions pending measurement. Not a printable wheelset.')
        refs['wheelset_'+tag]=wheel
    doc.recompute()
    for name,o in parts.items():
        o.Label=name.replace('_',' ').title()
        try:o.ViewObject.ShapeColor=(0.18,0.20,0.22);o.ViewObject.LineColor=(0.08,0.08,0.08)
        except Exception:pass
    for n,o in refs.items():
        try:o.Visibility=False
        except Exception:pass
    return {'parts':parts,'references':refs,'notes':[
      'Dimensions explicitly in BR VG001C govern headstocks, wheelbase, floor and reference wheel datum.',
      'Cosmetic long-link leaf suspension is rigid; no functional springing or compensation claimed.',
      'Bearing bores retain the source nominal2.20x2.60mm; actual bearing and pinpoint seating unresolved.',
      'Suspension modules detach using two M1.6 screws each, enabling wheelset insertion without flexing printed axleboxes.',
      'Clasp brake shoes retain native circular faces and the R01 intended0.85mm tread clearance. R02 adds inferred reservoir dome/strap and cylinder flange detail within the established central layout; hidden pipe routing is not modelled.',
      'Couplings use a native shared drawbar definition and two independent pivot links; nominal socket fit and retention require a physical coupon.',
      'FitGap0.2mm is an initial manufacturing allowance, not a measured printer result.',
      'Separate ballast well and removable cover secure a nominal52x20x3mm space, screw-clamped to the flat deck; user must fix ballast and clear screw paths.'
    ]}
