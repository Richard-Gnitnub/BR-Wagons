"""BB001B end structures, buffer assemblies and small fittings."""
import FreeCAD as App
from native import xz_solid,yz_solid,note
RED=(0.67,0.12,0.08);BLACK=(0.11,0.12,0.13)

def build_ends(B):
    out=[]
    def reg(id,o,proc,desc,expl,colour=BLACK,group='End structures',reference=False):
        note(o,'Evidence','BR BB001B issue2 and ColinCraig1999 end/plan profiles. Local plate sections and opposite-end accessories inferred.9105701980photo;1987–89 individualconditionnotconfirmed.')
        out.append(dict(id=id,object=o,process=proc,description=desc,explode=list(expl),colour=list(colour),group=group,reference=reference))
        return o
    def cut(n,o,tools):return B.cut(n,o,B.fuse(n+'Tools',tools)) if tools else o
    for end in [-1,1]:
        tag='A' if end<0 else 'B';head=str(end)+'*$FrameLength/2'
        # The load face is vertical and304mm inboard of each headstock.
        # The outboard upright face tapers inward towards the top. The earlier
        # outward U-plate/reversed taper was rejected in final reference review.
        xplate='-$FrameLength/2+$EndBaseDepth-$EndWall' if end<0 else '$FrameLength/2-$EndBaseDepth'
        def outer_at(z):
            drift='($EndBaseDepth-$EndPostTopDepth)*(('+z+')-$SolebarTop)/($OverallHeight-$SolebarTop)'
            return '-$FrameLength/2+'+drift if end<0 else '$FrameLength/2-'+drift
        # Inboard U-profile load plate, with the documented centre opening.
        yz=[('-$FrameWidth/2','$SolebarTop'),('$FrameWidth/2','$SolebarTop'),('$FrameWidth/2','$OverallHeight'),('$EndNotchWidth/2','$OverallHeight'),('$EndNotchWidth/2','$OverallHeight-$EndNotchDepth'),('-$EndNotchWidth/2','$OverallHeight-$EndNotchDepth'),('-$EndNotchWidth/2','$OverallHeight'),('-$FrameWidth/2','$OverallHeight')]
        pp=[yz_solid(B,'EndUPlate'+tag,yz,xplate,'$EndWall')]
        base_x='-$FrameLength/2' if end<0 else '$FrameLength/2-$EndBaseDepth'
        pp.append(B.box('EndBottomSill'+tag,'$EndBaseDepth','$FrameWidth',0.5,base_x,'-$FrameWidth/2','$SolebarTop'))
        for j,yr in enumerate([-0.447,-0.13,0.13,0.447]):
            yy=str(yr)+'*$FrameWidth';width='$EndPostWidth'
            if end>0:
                poly=[('$FrameLength/2-$EndBaseDepth','$SolebarTop'),('$FrameLength/2','$SolebarTop'),('$FrameLength/2-$EndBaseDepth+$EndPostTopDepth','$OverallHeight'),('$FrameLength/2-$EndBaseDepth','$OverallHeight')]
                web=[('$FrameLength/2-0.45 mm','$SolebarTop'),('$FrameLength/2','$SolebarTop'),('$FrameLength/2-$EndBaseDepth+$EndPostTopDepth','$OverallHeight'),('$FrameLength/2-$EndBaseDepth+$EndPostTopDepth-0.45 mm','$OverallHeight')]
            else:
                poly=[('-$FrameLength/2','$SolebarTop'),('-$FrameLength/2+$EndBaseDepth','$SolebarTop'),('-$FrameLength/2+$EndBaseDepth','$OverallHeight'),('-$FrameLength/2+$EndBaseDepth-$EndPostTopDepth','$OverallHeight')]
                web=[('-$FrameLength/2','$SolebarTop'),('-$FrameLength/2+0.45 mm','$SolebarTop'),('-$FrameLength/2+$EndBaseDepth-$EndPostTopDepth+0.45 mm','$OverallHeight'),('-$FrameLength/2+$EndBaseDepth-$EndPostTopDepth','$OverallHeight')]
            pp.append(xz_solid(B,'EndPostWeb'+tag+str(j),web,yy+'+'+width+'/2',width))
            for si in [-1,1]:
                y=yy+'+'+width+'/2' if si>0 else yy+'-'+width+'/2+0.35 mm'
                pp.append(xz_solid(B,'EndPostFlange'+tag+str(j)+str(si),poly,y,0.35))
        # The exterior lower band covers the two inner upright bases in the
        # examined end elevation. It follows the same outward taper; exact
        # closed/open section gauges remain reconstructed, not works evidence.
        low='$SolebarTop';high='$SolebarTop+$EndLowerPanelHeight'
        lo=outer_at(low);hi=outer_at(high)
        inward='+$EndWall' if end<0 else '-$EndWall'
        band=[(lo,low),(lo+inward,low),(hi+inward,high),(hi,high)]
        pp.append(xz_solid(B,'EndOuterLowerBand'+tag,band,'0.447*$FrameWidth','0.894*$FrameWidth'))
        for yy in [-9,9]:
            xi='-$FrameLength/2+$HeadstockThickness+0.6 mm' if end<0 else '$FrameLength/2-$HeadstockThickness-2.2 mm'
            pp.append(B.box('EndLocationTab'+tag+str(yy),'$EndJointTabDepth','$EndJointTabWidth',1.3,xi,str(yy)+' mm-$EndJointTabWidth/2','$SolebarTop-1.1 mm'))
        tools=[]
        # Separate formedwire handholduses drilledseats; inaccessible rear detailsarelabelled.
        yhold=11.3 if end<0 else -11.3
        for zz in ['$SolebarTop+1.4 mm','$SolebarTop+4.1 mm']:
            start=outer_at(zz)+('-$EndWall-0.2 mm' if end>0 else '-0.2 mm')
            tools.append(B.cyl('HandrailHole'+tag+str(len(tools)),0.25,'$EndWall+0.4 mm',start,yhold,zz,(1,0,0)))
        reg('EN01_End_Frame_'+tag,cut('DetailedEnd'+tag,B.fuse('EndMembers'+tag,pp),tools),'RESIN','Vertical notched inboard load plate, four outward tapered uprights, exterior lower band and hidden locating tabs',(end*15,0,5),RED)
        # Vertical wire handhold, with unequal legs seating in the tapered band.
        xo=outer_at('$SolebarTop+1.4 mm')+(' +0.55 mm' if end>0 else ' -0.55 mm')
        hp=[B.cyl('HandrailVertical'+tag,'$WireDiameter/2',2.7,xo,yhold,'$SolebarTop+1.4 mm')]
        for zz in ['$SolebarTop+1.4 mm','$SolebarTop+4.1 mm']:
            seat=outer_at(zz)+('-0.2 mm' if end>0 else '+0.2 mm')
            start=seat if end>0 else xo
            length='('+xo+')-('+seat+')' if end>0 else '('+seat+')-('+xo+')'
            hp.append(B.cyl('HandrailLeg'+tag+str(len(hp)),'$WireDiameter/2',length,start,yhold,zz,(1,0,0)))
        reg('EN02_Handrail_'+tag,B.fuse('EndHandrail'+tag,hp),'WIRE','0.35mm formedwire handhold; bend centres2.7mm',(end*20,0,5),(0.85,0.86,0.82),'Small fittings',True)
        # Perforatedstep outsideend atleft when viewed head-on; physicalmetalpreferred.
        yy=-14.0 if end>0 else 14.0
        sx=head+(' + 0.25 mm' if end>0 else ' - 3.15 mm')
        steps=[B.box('StepTread'+tag,2.9,3.0,0.35,sx,str(yy)+' mm-1.5 mm','$SolebarEndBottom-3.0 mm'),
               B.box('StepHanger'+tag,0.4,0.8,'$SolebarTop-$HeadstockDepth-$SolebarEndBottom+3 mm',head+(' -0.15 mm' if end>0 else ' -0.25 mm'),str(yy)+' mm-0.4 mm','$SolebarEndBottom-3 mm')]
        holes=[]
        for i in range(3):
          for j in range(3):holes.append(B.cyl('StepDrain'+tag+str(i)+str(j),0.22,0.7,sx+'+'+str(.5+.85*i)+' mm',yy-1.0+j,'$SolebarEndBottom-3.1 mm'))
        reg('EN03_Access_Step_'+tag,cut('EndStep'+tag,B.fuse('StepBlank'+tag,steps),holes),'RESIN','Perforated accessstep; can substitute0.3mm etchedmetal',(end*18,0,-1),BLACK,'Small fittings')
        # Smalllampbracket: side independentlylocated fromgenericdrawings, no fictitiouslamp.
        ly=-5.5 if end>0 else 5.5
        lamp=[B.box('LampFoot'+tag,0.6,1.1,0.45,head+(' +0 mm' if end>0 else ' -0.6 mm'),ly-.55,'$BufferHeight+1.2 mm'),
              B.box('LampSocket'+tag,0.35,0.55,1.0,head+(' +0.2 mm' if end>0 else ' -0.55 mm'),ly-.275,'$BufferHeight+1.45 mm')]
        reg('EN04_Lamp_Bracket_'+tag,B.fuse('LampBracket'+tag,lamp),'RESIN','Lampbracket at independent end station; inferred mounting',(end*18,0,0),BLACK,'Small fittings')
        # Fourstaticbuffers supplied separately, with workingheight and projection.
        for side in [-1,1]:
            bt=tag+('L' if side<0 else 'R');yy=str(side)+'*$BufferSpacing/2'
            base=head;face=head+('+$BufferProjection' if end>0 else '-$BufferProjection')
            start=head if end>0 else head+'-$BufferProjection+$BufferHeadThickness'
            axis=(end,0,0)
            # Rounded rectangular mounting flange follows Craig's alternative
            # round-head buffer end view; local gauges and radii are provisional.
            bx=base if end>0 else base+'-0.6 mm'
            mounting=[B.box('BufferBaseCentreY'+bt,0.6,'$BufferBaseWidth-2*$BufferBaseCornerRadius','$BufferBaseHeight',bx,yy+'-$BufferBaseWidth/2+$BufferBaseCornerRadius','$BufferHeight-$BufferBaseHeight/2'),
                      B.box('BufferBaseCentreZ'+bt,0.6,'$BufferBaseWidth','$BufferBaseHeight-2*$BufferBaseCornerRadius',bx,yy+'-$BufferBaseWidth/2','$BufferHeight-$BufferBaseHeight/2+$BufferBaseCornerRadius')]
            for u in [-1,1]:
                for v in [-1,1]:
                    mounting.append(B.cyl('BufferBaseCorner'+bt+str(u)+str(v),'$BufferBaseCornerRadius',0.6,bx,
                        yy+str(u)+'*($BufferBaseWidth/2-$BufferBaseCornerRadius)' if u<0 else yy+'+($BufferBaseWidth/2-$BufferBaseCornerRadius)',
                        '$BufferHeight'+('-' if v<0 else '+')+'($BufferBaseHeight/2-$BufferBaseCornerRadius)',(1,0,0)))
            pp=[B.fuse('BufferRectangularBase'+bt,mounting),
                B.cyl('BufferBarrel'+bt,'$BufferBarrelDiameter/2','$BufferProjection*0.48',base,yy,'$BufferHeight',axis),
                B.cyl('BufferCollar'+bt,'$BufferBarrelDiameter/2+0.15 mm',0.40,base+('+$BufferProjection*0.45' if end>0 else '-$BufferProjection*0.45'),yy,'$BufferHeight',axis),
                B.cyl('BufferStem'+bt,'$BufferStemDiameter/2','$BufferProjection-$BufferHeadThickness',base,yy,'$BufferHeight',axis),
                B.cyl('BufferHead'+bt,'$BufferHeadDiameter/2','$BufferHeadThickness',face+('-$BufferHeadThickness' if end>0 else '+$BufferHeadThickness'),yy,'$BufferHeight',axis),
                B.cyl('BufferRearSpigot'+bt,'$BufferMountPilot/2',0.85,base,yy,'$BufferHeight',(-end,0,0))]
            # Fourmountingbolts0.45dia are supportedappearance detail.
            for u in [-1,1]:
              for v in [-1,1]:pp.append(B.cyl('BufferBolt'+bt+str(u)+str(v),0.23,0.20,base+(' +0.55 mm' if end>0 else ' -0.55 mm'),yy+('+$BufferBoltHalfWidth' if u>0 else '-$BufferBoltHalfWidth'),'$BufferHeight'+('+$BufferBoltHalfHeight' if v>0 else '-$BufferBoltHalfHeight'),axis))
            reg('BC01_Buffer_'+bt,B.fuse('BufferAssembly'+bt,pp),'RESIN','Static round buffer;620mmprototypeprojection, inferred steppedbarrel',(end*23,side*3,0),(0.16,0.17,0.18),'Buffers and couplings')
    # Tenremovable-stake sockets eachside are fixed fittings in theoriginal diagram.
    full_x=[-6253,-5033,-3508,-2288,-763,762,2287,3507,5032,6252]
    for side in [-1,1]:
        tag='L' if side<0 else 'R'
        yinner='$FrameWidth/2' if side>0 else '-$ExtremeWidth/2'
        depth='($ExtremeWidth-$FrameWidth)/2'
        socket=B.box('StakeSocketBlank'+tag,1.55,depth,2.65,-.775,yinner,'$SolebarTop-1.65 mm')
        socket=B.cut('StakeSocket'+tag,socket,B.cyl('StakeSocketBore'+tag,'$StanchionSocketBore/2',3.1,0,
            '($FrameWidth+$ExtremeWidth)/4' if side>0 else '-($FrameWidth+$ExtremeWidth)/4','$SolebarTop-1.85 mm'))
        # Alltwentyinstalledinstances shareonlytwo mirrorednative definitions.
        for i,xx in enumerate(full_x):
            o=B.link('StakeSocket'+tag+str(i),socket)
            B.ex(o,'LinkPlacement.Base.x',str(xx/15240)+'*$FrameLength')
            reg('SF01_Stake_Socket_'+tag+str(i+1).zfill(2),o,'RESIN','Originalstake socket; separatewirestake omitted until datedcondition confirmed',(0,side*12,5),BLACK,'Small fittings')
    # Prominentfinalbatchliftinglugs, usingtheknown910570photographaslimitedevidence.
    for side in [-1,1]:
      for xx in [-55,55]:
        tag=str(side)+'_'+str(xx)
        yy='$FrameWidth/2+0.35 mm' if side>0 else '-$FrameWidth/2'
        plate=xz_solid(B,'LiftLugProfileSolid'+tag,[(xx-1.2,'$SolebarTop-3.0 mm'),(xx+1.2,'$SolebarTop-3.0 mm'),(xx+1.2,'$SolebarTop-0.7 mm'),(xx+.6,'$SolebarTop+0.1 mm'),(xx-.6,'$SolebarTop+0.1 mm'),(xx-1.2,'$SolebarTop-0.7 mm')],yy,0.35)
        bore=B.cyl('LiftLugBore'+tag,0.50,0.8,xx,'$FrameWidth/2-0.1 mm' if side>0 else '-$FrameWidth/2-0.45 mm','$SolebarTop-0.75 mm',(0,1,0))
        reg('SF02_Lifting_Lug_'+tag,B.cut('LiftingLug'+tag,plate,bore),'RESIN','910570 finalbatchlug; station estimate±4mm until largerphoto',(0,side*13,2),BLACK,'Small fittings')
    return out
