"""R03 native resin detail, traced proportions and removable metal references.

All manufacturing geometry uses persistent FreeCAD features and expressions.
Photo traces constrain placement; small feature sections are resin trial values.
"""
from native import App, V, parameter, driven, note


def add_detail_parameters(details):
    values = [
        ('EndChannelWall', .25, 'R03 resin trial outer T-flange thickness; supports the drawing-traced broad face. Not a measured prototype gauge.'),
        ('EndChannelWeb', .45, 'R03 resin trial central supporting web; section depth remains inferred.'),
        ('EndUprightCentre', 8.0, 'BR end-elevation trace: broad upright flange centres approximately +/-8.0 mm.'),
        ('EndCrossLowerOffset', 2.27, 'Lowest cross-channel centre above floor; traced18.2 mm ARL at baseline.'),
        ('EndCrossSecondOffset', 7.67, 'Second cross-channel centre above floor; traced23.6 mm ARL.'),
        ('EndCrossThirdOffset', 14.17, 'Third cross-channel centre above floor; traced30.1 mm ARL.'),
        ('EndCrossUpperOffset', 21.27, 'Upper cross-channel centre above floor; traced37.2 mm ARL.'),
        ('EndCrossSmallHeight', .72, 'Drawing-scaled lower cross-channel face height; approximate.'),
        ('EndCrossUpperHeight', 1.60, 'Drawing-scaled upper cross-channel face height; approximate.'),
        ('EndCrossDepth', .70, 'Inferred shallow channel projection behind the broad upright flanges.'),
        ('EndCrossWall', .20, 'R03 resin trial channel edge/web thickness; confirm with comparison coupon and paint.'),
        ('FastenerDiameter', .20, 'Visible photo marks about0.10-0.20 mm at OO; R03 resin trial at upper estimate, not a dimensioned head size.'),
        ('FastenerRelief', .10, 'R03 resin trial relief above rib face; subtracted from face projection to preserve overall width.'),
        ('FastenerEndInset', 1.25, 'Fifteen paired rows distributed between rib ends; photographic pattern, partly obscured.'),
        ('CentreSealWidth', .90, 'Photo-scaled width of each silver centre-edge treatment, approximately0.75-1.0 mm.'),
        ('SealBeadWidth', .18, 'R03 finer raised lip at centre joint; resin trial manufacturing representation.'),
        ('SealProjection', .45, 'Seal face projection from panel skin, within the accepted maximum rib/body width.'),
        ('SealRoofClearance', .20, 'Clearance from the added curved seal/bead to the retained fixed-roof eave lip; concealed assembly allowance.'),
        ('ShoulderBeadRelief', .10, 'Shallow longitudinal shoulder crease; manufacturing representation of photographed fold line.'),
        ('ShoulderBeadHeight', .15, 'R03 resin trial vertical depth of the shoulder crease strip.'),
        ('RunnerFaceHeight', .20, 'R03 finer visible runner edge; printed relief above retained lower rail.'),
        ('RunnerStep', .35, 'R03 spacing of lower runner edges: gives0.15 mm visible recess at baseline; trial allowance for separation after painting.'),
        ('RunnerStopWidth', 1.10, 'Photo-scaled local runner-stop block length; approximate.'),
        ('RunnerStopHeight', .85, 'Photo-scaled local runner-stop block height; approximate.'),
        ('CapRecessWidth', 12.0, 'BR end drawing outline; blind trapezoid retained because photograph does not establish through depth.'),
        ('CapRecessHeight', 3.0, 'Drawing/photo estimate of cap opening/recess height.'),
        ('CapRecessDepth', .70, 'Deeper blind recess, inferred. Maintain material behind it.'),
        ('OperatingRodY', 12.2, 'BR end-elevation trace of long operating rod stations.'),
        ('OperatingRodLowerOffset', 5.1, 'Rod lower point above floor; approximately21.0 mm ARL.'),
        ('OperatingRodUpperDrop', 2.0, 'Rod top below fixed-roof eave; approximately44.5 mm ARL.'),
        ('MetalWireDiameter', .50, 'Chosen bent metal wire, unprinted; validate0.60 mm mounting bores.'),
        ('GrabRailLength', 10.8, 'Photographic approximate vertical grab length; separate wire fitting.'),
        ('GrabRailStandOff', 1.20, 'Wire grab stand-off from outer headstock/end-sheet plane.'),
    ]
    for key, val, desc in values:
        parameter(details, key, val, desc)
    driven(details, 'RibFaceProjection', 'Fit.RibDepth-BodyDetails.FastenerRelief')
    driven(details, 'FastenerRowPitch', '(Fit.ShoulderZ-Fit.PanelBottomZ-2*BodyDetails.FastenerEndInset)/14')
    driven(details, 'OperatingRodBottomZ', 'D.FloorZ+BodyDetails.OperatingRodLowerOffset')
    driven(details, 'OperatingRodTopZ', 'Fit.RoofEdgeZ-BodyDetails.OperatingRodUpperDrop')


def make_fastener_definition(B):
    c = B.cyl('R02_RibFastenerDefinition', 'BodyDetails.FastenerDiameter/2',
              'BodyDetails.FastenerRelief+.03 mm', 0, 0, 0, (0, 1, 0))
    note(c, 'Evidence', 'Paired marks traced on210550;15 rows are a representative repetition. R03 uses0.20 mm diameter and0.10 mm relief as resin trial allowances. Native cylinder with linked instances; no physical print qualification.')
    return c


def rib_fasteners(B, master, name, centre_x, side):
    rows=[]
    for j in range(15):
        for column in [-1, 1]:
            x=f'({centre_x})+{column}*(Fit.RibWidth/2-BodyDetails.FastenerDiameter/2-.02 mm)'
            y=f'{side}*(Fit.SideSkinHalf+BodyDetails.RibFaceProjection-.03 mm)'
            z=f'Fit.PanelBottomZ+BodyDetails.FastenerEndInset+{j}*BodyDetails.FastenerRowPitch'
            rows.append(B.link(name+f'_Head_{j:02}_{"L" if column<0 else "R"}', master, x, y, z,
                               App.Rotation(V(1,0,0),0 if side>0 else 180)))
    return rows


def end_t_upright(B, name, end, side):
    centre=f'{side}*BodyDetails.EndUprightCentre'
    # Back web attached to the sheet; broad outer flange gives the drawing's
    # visible blank vertical strip and the photographed lateral shadow.
    cross=[('-.06 mm','-BodyDetails.EndChannelWeb/2'),
           ('BodyDetails.EndChannelDepth-BodyDetails.EndChannelWall','-BodyDetails.EndChannelWeb/2'),
           ('BodyDetails.EndChannelDepth-BodyDetails.EndChannelWall','-BodyDetails.EndChannelWidth/2'),
           ('BodyDetails.EndChannelDepth','-BodyDetails.EndChannelWidth/2'),
           ('BodyDetails.EndChannelDepth','BodyDetails.EndChannelWidth/2'),
           ('BodyDetails.EndChannelDepth-BodyDetails.EndChannelWall','BodyDetails.EndChannelWidth/2'),
           ('BodyDetails.EndChannelDepth-BodyDetails.EndChannelWall','BodyDetails.EndChannelWeb/2'),
           ('-.06 mm','BodyDetails.EndChannelWeb/2')]
    points=[(f'{end}*(D.HeadstockLength/2+({u}))',f'({centre})+({y})','11.6 mm') for u,y in cross]
    p=B.poly(name+'_TSection',points)
    return B.extrude(name,p,(0,0,1),'Fit.RoofEdgeZ-12.8 mm')


def end_cross_channel(B, name, end, centre_z, height):
    # Thin return lips at top and bottom, face recessed behind upright flanges.
    u='BodyDetails.EndCrossDepth'; w='BodyDetails.EndCrossWall'
    coords=[('-.05 mm',f'-({height})/2'),(u,f'-({height})/2'),
            (u,f'-({height})/2+({w})'),(w,f'-({height})/2+({w})'),
            (w,f'({height})/2-({w})'),(u,f'({height})/2-({w})'),
            (u,f'({height})/2'),('-.05 mm',f'({height})/2')]
    points=[(f'{end}*(D.HeadstockLength/2+({a}))','-Fit.DeckWidth/2',f'({centre_z})+({b})') for a,b in coords]
    return B.extrude(name,B.poly(name+'_Section',points),(0,1,0),'Fit.DeckWidth')


def metal_end_references(B, end, endname):
    """Separate native, non-printable wire representations and length controls."""
    result={}
    for side in [-1,1]:
        tag=f'{endname}_{"L" if side<0 else "R"}'
        x=f'{end}*(D.HeadstockLength/2+.65 mm)';y=f'{side}*BodyDetails.OperatingRodY'
        rod=B.cyl('Metal_OperatingRod_'+tag,'BodyDetails.MetalWireDiameter/2',
                  'BodyDetails.OperatingRodTopZ-BodyDetails.OperatingRodBottomZ',x,y,
                  'BodyDetails.OperatingRodBottomZ')
        note(rod,'BuyOrMake','0.5 mm metal rod; nominal baseline length about23.5 mm. Representation only, not a printable or working-door part.')
        result[rod.Name]=rod
        gy=f'{side}*(Fit.DeckWidth/2-.6 mm)'
        gx=f'{end}*(D.HeadstockLength/2+BodyDetails.GrabRailStandOff)'
        z='D.FloorZ+1.5 mm'
        sticks=[B.cyl('Metal_GrabStem_'+tag,'BodyDetails.MetalWireDiameter/2','BodyDetails.GrabRailLength',gx,gy,z)]
        for j,zz in enumerate([z,'D.FloorZ+1.5 mm+BodyDetails.GrabRailLength']):
            sticks.append(B.cyl('Metal_GrabReturn_'+tag+'_'+str(j),'BodyDetails.MetalWireDiameter/2',
                                'BodyDetails.GrabRailStandOff+.35 mm',
                                f'{end}*(D.HeadstockLength/2-.25 mm)',gy,zz,(end,0,0)))
        grab=B.fuse('Metal_GrabRail_'+tag,sticks)
        note(grab,'BuyOrMake','Bent0.5 mm metal wire; depicted with square centreline bends. Form bends to the chosen prototype photograph, using the supplied mounting centres. Not included in printable exports.')
        result[grab.Name]=grab
    return result
