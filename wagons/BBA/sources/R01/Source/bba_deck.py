"""BBA BB001B open, perforated deck; all saved construction is native FreeCAD.

Geometry is new. Craig BB001B drawing (1999, inspected) supports 47 transverse
perforated ribs and mesh between. Pitch ~304.8 mm prototype. Exact channel
section and mesh gauge are not dimensioned; model sections are declared
manufacturing adjustments. Bought mesh is reference geometry, not resin stock.
"""
import math
from pathlib import Path
import FreeCAD as App
from native import note, xz_solid


def parameter_rows():
    return [
        ('DeckRibPitch',4.0,'DRAWING DERIVED','304.8/76.2 = 4 mm. Approximate Craig transverse-member pitch; source uncertainty about 15 mm prototype. Count fixed at 47.'),
        ('DeckActiveLength','=47*DeckRibPitch','DERIVED','Open deck support length, centred about wagon midpoint; four resin segments, 12/12/12/11 ribs.'),
        ('DeckRibTopWidth',1.4,'MANUFACTURING ADJUSTMENT','Top cap width across X. About 1.2 mm traced width enlarged by 0.2 mm to retain lands beside 0.6 mm holes and 0.3 mm webs.'),
        ('DeckRibHeight',1.2,'DRAWING / MANUFACTURING','Rib crest at DeckHeight. Approximate section depth, not a measured BR channel section.'),
        ('DeckRibWall',0.30,'MANUFACTURING PROVISIONAL','Resin cap, vertical webs and feet thickness. Coupon and cured strength NOT RUN.'),
        ('DeckRibFoot',0.25,'INFERENCE / MANUFACTURING','Outward extension of each lower foot beyond the cap; section interpretation is provisional.'),
        ('DeckRibHoleDia',0.60,'DRAWING / MANUFACTURING','Clear top and vertical-web perforation diameter. Exact prototype diameter unresolved; physical clearing NOT RUN.'),
        ('DeckRibHolePitch',1.15,'DRAWING DERIVED','Across-Y hole spacing; 25 holes per face. Approximate tracing, not original hole schedule.'),
        ('DeckEdgeRailWidth',0.65,'MANUFACTURING','Width of each concealed edge stringer measured inward from FrameWidth/2; joins every rib into one printable segment.'),
        ('DeckEdgeRailHeight',0.45,'MANUFACTURING','Edge-stringer vertical thickness above SolebarTop. Carries the thin ribs; not a claimed prototype section.'),
        ('DeckSegmentGap',0.15,'MANUFACTURING PROVISIONAL','TOTAL axial gap between adjacent resin comb segments, divided equally about each split plane.'),
        ('DeckMeshPitch',1.0,'REPRESENTATION ONLY','Indicative square mesh pitch; actual etched/woven metal stock and pitch unselected. Grid topology fixed at baseline count.'),
        ('DeckMeshWeb',0.12,'BOUGHT METAL REFERENCE','Indicative mesh strand width, not a resin minimum-wall recommendation. Metal material/gauge unselected.'),
        ('DeckMeshThickness',0.15,'BOUGHT METAL CANDIDATE','Indicative metal thickness. Mesh top just touches rib-foot underside; buy and measure before fitting.'),
        ('DeckMeshSideGap',0.15,'MANUFACTURING PROVISIONAL','PER SIDE transverse clearance between metal sheet edge and resin edge-stringer inner face.'),
        ('DeckMeshTileEndGap',0.15,'MANUFACTURING PROVISIONAL','PER END material removed from each nominal quarter-length metal sheet; adjacent sheets have twice this total gap.'),
        ('DeckMeshTileLength','=DeckActiveLength/4-2*DeckMeshTileEndGap','DERIVED','Four equal metal mesh cut lengths. Metal seams need not align with the resin splits.'),
        ('DeckMeshTileWidth','=FrameWidth-2*(DeckEdgeRailWidth+DeckMeshSideGap)','DERIVED','Metal-sheet clear width between resin stringers, with explicit per-side gap.'),
    ]


def _record(pid,obj,process,description,explode,colour,reference=False,coupon=False):
    row=dict(id=pid,object=obj,process=process,description=description,
             explode=list(explode),colour=list(colour),group='Deck',reference=reference)
    if coupon:row['coupon']=True
    return row


def _rib_master(B):
    z0='$DeckHeight-$DeckRibHeight'
    w='$DeckRibTopWidth/2'
    wall='$DeckRibWall'
    foot='$DeckRibFoot'
    # Closed hat-section, extruded across the wagon. Endpoint coordinates are
    # dimensional sketch expressions, not Block constraints or a frozen polygon.
    pts=[
        ('-('+w+')-('+foot+')',z0),
        ('-('+w+')-('+foot+')','('+z0+')+'+wall),
        ('-('+w+')','('+z0+')+'+wall),
        ('-('+w+')','$DeckHeight'),
        (w,'$DeckHeight'),
        (w,'('+z0+')+'+wall),
        ('('+w+')+('+foot+')','('+z0+')+'+wall),
        ('('+w+')+('+foot+')',z0),
        ('('+w+')-'+wall,z0),
        ('('+w+')-'+wall,'$DeckHeight-$DeckRibWall'),
        ('-('+w+')+'+wall,'$DeckHeight-$DeckRibWall'),
        ('-('+w+')+'+wall,z0),
    ]
    blank=xz_solid(B,'DeckRibHatBlank',pts,'$FrameWidth/2','$FrameWidth')
    holes=[]
    for k in range(-12,13):
        yy=str(k)+'*$DeckRibHolePitch'
        holes.append(B.cyl('DeckRibTopHole_'+str(k),'$DeckRibHoleDia/2',
                           '$DeckRibWall+0.2 mm',0,yy,
                           '$DeckHeight-$DeckRibWall-0.1 mm'))
        # A single transverse cutter perforates both vertical webs. It passes
        # through the open centre of the channel; no frozen face assignment.
        holes.append(B.cyl('DeckRibWebHole_'+str(k),'$DeckRibHoleDia/2',
                           '$DeckRibTopWidth+2*$DeckRibFoot+0.4 mm',
                           '-$DeckRibTopWidth/2-$DeckRibFoot-0.2 mm',yy,
                           '$DeckHeight-$DeckRibHeight/2',(1,0,0)))
    rib=B.cut('DeckRibPerforatedMaster',blank,B.fuse('DeckRibHoleTools',holes))
    note(rib,'Evidence','Craig BB001B drawing: transverse perforated strips with mesh. 47 repeated strips. This channel section, perforation gauge and dimensions are a disclosed reconstruction, not an examined BR detailed section drawing.')
    note(rib,'Manufacturing','0.30 mm resin webs/cap; 1.40 mm cap enlarged from approximate 1.20 mm drawing trace to protect perforation lands. Fine section coupon and physical cleaning NOT RUN.')
    note(rib,'NativeMethod','Fully dimensioned native XZ sketch, extrusion and cylindrical perforations. All 47 physical ribs reference this one definition.')
    return rib


def _mesh_master(B):
    L='$DeckMeshTileLength'; W='$DeckMeshTileWidth'; t='$DeckMeshThickness'
    z='$DeckHeight-$DeckRibHeight-$DeckMeshThickness'
    bars=[]
    # Edge framing gives one coherent cut-sheet reference. Every crossing bar
    # touches this perimeter; the openings remain genuinely see-through.
    for sy in [-1,1]:
        yy='-'+W+'/2' if sy<0 else W+'/2-$DeckMeshWeb'
        bars.append(B.box('DeckMeshEdgeY'+str(sy),L,'$DeckMeshWeb',t,'-'+L+'/2',yy,z))
    for sx in [-1,1]:
        xx='-'+L+'/2' if sx<0 else L+'/2-$DeckMeshWeb'
        bars.append(B.box('DeckMeshEdgeX'+str(sx),'$DeckMeshWeb',W,t,xx,'-'+W+'/2',z))
    # Fixed 45 + 29 baseline grid lines. Pitch remains editable within a local
    # useful range; a different stock/count requires deliberate topology review.
    for i in range(-22,23):
        bars.append(B.box('DeckMeshTransverse_'+str(i),'$DeckMeshWeb',W,t,
                          str(i)+'*$DeckMeshPitch-$DeckMeshWeb/2','-'+W+'/2',z))
    for j in range(-14,15):
        bars.append(B.box('DeckMeshLongitudinal_'+str(j),L,'$DeckMeshWeb',t,
                          '-'+L+'/2',str(j)+'*$DeckMeshPitch-$DeckMeshWeb/2',z))
    mesh=B.fuse('DeckBoughtMeshMaster',bars)
    note(mesh,'Evidence','Mesh shown in Craig BB001B plan; exact opening pattern, strand gauge and material unresolved. This 1 mm square grid is an indicative bought-metal reference and must not be described as exact prototype mesh.')
    note(mesh,'Process','Cut purchased brass/nickel-silver mesh to the supplied dimensions. Do not resin-print the 0.12 mm lattice. Confirm stock, thickness, stiffness and attachment by physical coupon.')
    note(mesh,'Seating','Mesh top contacts rib-foot underside; outer mesh edges clear resin stringers by DeckMeshSideGap PER SIDE. Four sheet seams are independent of the four resin-module seams.')
    return mesh


def build_deck(B):
    parts=[]
    rib=_rib_master(B)
    # k = -23..23 gives 47 centres at -92..92 mm in the baseline.
    ranges=[(-23,-12),(-11,0),(1,12),(13,23)]
    steel=(0.21,0.205,0.19);metal=(0.32,0.315,0.29)
    for i,(lo,hi) in enumerate(ranges):
        lower='('+str(lo)+'-0.5)*$DeckRibPitch'
        upper='('+str(hi)+'+0.5)*$DeckRibPitch'
        x0=lower+('+$DeckSegmentGap/2' if i else '')
        x1=upper+('-$DeckSegmentGap/2' if i<len(ranges)-1 else '')
        strips=[]
        for k in range(lo,hi+1):
            link=B.link('DeckRibOccurrence_'+str(k),rib)
            B.ex(link,'LinkPlacement.Base.x',str(k)+'*$DeckRibPitch')
            strips.append(link)
        for sy in [-1,1]:
            yy='-$FrameWidth/2' if sy<0 else '$FrameWidth/2-$DeckEdgeRailWidth'
            strips.append(B.box('DeckEdgeStringer_%s_%s'%(i+1,sy),
                                '('+x1+')-('+x0+')','$DeckEdgeRailWidth','$DeckEdgeRailHeight',
                                x0,yy,'$SolebarTop'))
        obj=B.fuse('DeckCombSegment_'+str(i+1),strips)
        note(obj,'RibCentres','Native rib master occurs at pitch multiples %d..%d. Segment seams lie midway between ribs.'%(lo,hi))
        note(obj,'Assembly','Seat two longitudinal edge rails on the solebar top. Adhesive contact faces are concealed; preserve 0.15 mm TOTAL module seam gap. Mesh and fixing access remain separate. No solid slab deck.')
        note(obj,'PrintOrientation','Resin candidate: incline 25 degrees about X; support stringer undersides and rib-foot edges. Do not place supports in perforations. Supports, islands, wash/cure and fit NOT RUN.')
        parts.append(_record('Deck_Comb_%02d'%(i+1),obj,'resin',
                             'Perforated open-deck segment, %d transverse hat ribs and two edge stringers'%(hi-lo+1),
                             (0,0,12+4*i),steel))
    mesh=_mesh_master(B)
    for i in range(4):
        obj=B.link('DeckBoughtMeshQuarter_'+str(i+1),mesh)
        B.ex(obj,'LinkPlacement.Base.x',str(i-1.5)+'*$DeckActiveLength/4')
        note(obj,'CutSize','DeckMeshTileLength x DeckMeshTileWidth; four equal metal sheets; SVG template 1:1 in model millimetres.')
        parts.append(_record('REF_Deck_Mesh_%02d'%(i+1),obj,'metal',
                             'Bought metal mesh cut sheet; indicative square lattice, actual stock unselected',
                             (0,0,5+2*i),metal,True))
    # Thin-section/perforation coupon: actual cut of the rib master, plus three
    # upright section ladders (0.30 / 0.40 / 0.50 mm) on a connected base.
    window=B.box('DeckRibCouponWindow',4,9.2,4,-2,-4.6,'$DeckHeight-$DeckRibHeight-1 mm')
    sample=B.common('DeckRibCouponCut',rib,window)
    sample_link=B.link('DeckRibCouponPosition',sample)
    B.ex(sample_link,'LinkPlacement.Base.z','-($DeckHeight-$DeckRibHeight)+0.8 mm')
    couponpieces=[B.box('DeckCouponBase',8,12,.8,-2,-6,0),sample_link]
    for i,th in enumerate([.30,.40,.50]):
        xx=2.2+i*1.25
        couponpieces.append(B.box('DeckWallCoupon_'+str(i),th,8,3,xx,-4,.8))
        for dot in range(i+1):couponpieces.append(B.cyl('DeckCouponMark_%s_%s'%(i,dot),.22,.3,xx,-5+dot*.65,.7))
    coupon=B.fuse('DeckThinSectionCoupon',couponpieces)
    note(coupon,'Trial','Actual rib/perforation segment plus 0.30/0.40/0.50 mm walls identified by 1/2/3 dots. Test clearing, wash/cure, handling, primer and paint. Physical result NOT RUN.')
    parts.append(_record('Coupon_Deck_Sections',coupon,'resin','Actual perforated rib and thin-section ladder',(0,0,0),(.34,.50,.62),False,True))
    # Three thin-stock insertion channels. Their total height clearance is
    # 0.05 / 0.10 / 0.15 mm above the provisional sheet thickness.
    block=B.box('DeckMeshFitBlank',12,11,2.4,0,0,0);tools=[]
    for i,clearance in enumerate([.05,.10,.15]):
        tools.append(B.box('DeckMeshFitChannel_'+str(i),9.5,2.3,
                           '$DeckMeshThickness+'+str(clearance)+' mm',-.1,1+i*3,1.0))
    fit=B.cut('DeckMeshFitCouponChannels',block,B.fuse('DeckMeshFitTools',tools))
    marks=[]
    for i in range(3):
        for j in range(i+1):marks.append(B.cyl('DeckMeshFitMark_%s_%s'%(i,j),.25,.25,10.1+j*.6,2.15+i*3,2.3))
    fit=B.fuse('DeckMeshFitCoupon', [fit]+marks)
    note(fit,'Trial','Three blind 2.30 mm-wide metal-stock insertion channels, 9.4 mm usable length. From Y low to high: height = stock thickness + 0.05/0.10/0.15 mm TOTAL. Dots 1/2/3 identify channels. Physical stock and resin fit NOT RUN.')
    parts.append(_record('Coupon_Deck_Mesh_Fit',fit,'resin','Metal-sheet insertion-clearance ladder',(0,0,0),(.34,.50,.62),False,True))
    return parts


def write_mesh_templates(path, tile_length=46.7, tile_width=30.420997375328084,
                         side_clearance=.15, end_clearance=.15):
    """Write true-size cut outlines; does not claim a particular mesh stock."""
    from xml.sax.saxutils import escape
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    boxes=[]
    for i in range(4):
        x=12+(i%2)*90;y=28+(i//2)*76
        boxes.append('<g><rect x="%.6f" y="%.6f" width="%.6f" height="%.6f" fill="none" stroke="#111" stroke-width="0.15"/>'%(x,y,tile_length,tile_width))
        boxes.append('<text x="%s" y="%s" font-size="3.6">METAL MESH %s - %.3f x %.3f mm</text>'%(x,y-3,i+1,tile_length,tile_width))
        boxes.append('<text x="%s" y="%s" font-size="3">Cut on line centre; deburr. Stock unselected.</text></g>'%(x,y+tile_width+5))
    s='''<svg xmlns="http://www.w3.org/2000/svg" width="210mm" height="210mm" viewBox="0 0 210 210">
<rect width="210" height="210" fill="white"/><g font-family="DejaVu Sans,sans-serif" fill="#111">
<text x="12" y="12" font-size="5.2" font-weight="bold">BR BBA R01 - deck mesh cut templates</text>
<text x="12" y="19" font-size="3.3">1:1 model millimetres. Print at 100%; disable fit-to-page.</text>
'''+''.join(boxes)+'''
<text x="12" y="161" font-size="3.4">Mesh gauge and pattern are provisional; do not print the CAD lattice in resin.</text>
<text x="12" y="168" font-size="3.4">Use the insertion coupon with the actual purchased metal mesh.</text>
<text x="12" y="175" font-size="3.4">Four equal sheets; resin-comb seams use a separate 12/12/12/11-rib arrangement.</text>
<path d="M12 188h50m-50 -2v4m50 -4v4" stroke="#111" stroke-width="0.25" fill="none"/>
<text x="12" y="198" font-size="3.6">Check bar: 50.00 mm</text></g></svg>'''
    path.write_text(s,encoding='utf-8')
    return str(path)
