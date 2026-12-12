"""VGA R03: standard FreeCAD features; no Python proxies in the saved document.

All model dimensions are millimetres. X is longitudinal, Y across the wagon,
and Z=0 is railhead. Positive X is end A. Construction helpers are only needed
to create a fresh file. Normal parameter edits use FreeCAD recompute alone.
"""
import sys, math
try:
    import FreeCAD as App
except ImportError:
    sys.path.append('/usr/lib/freecad/lib')
    import FreeCAD as App
import Part, Sketcher
V=App.Vector

def note(o,key,value,group='Evidence and use'):
    if key not in o.PropertiesList:o.addProperty('App::PropertyString',key,group)
    setattr(o,key,str(value))

def parameter(o,key,value,description='',group='Editable dimensions',typ='App::PropertyLength'):
    o.addProperty(typ,key,group,description)
    setattr(o,key,value)
    return o

def driven(o,key,expression,description='',typ='App::PropertyLength'):
    parameter(o,key,1,description,'Derived dimensions',typ)
    o.setExpression(key,expression)
    o.setEditorMode(key,1)

def parameters(doc):
    d=doc.addObject('App::DocumentObjectGroup','D');d.Label='01 Dimensions - OO millimetres, railhead datum'
    values=[
      ('HeadstockLength',12820/76.2,'BR VG001C: 12820 mm between outer headstock faces.'),
      ('BodyWidth',2730/76.2,'BR VG001C: 2730 mm maximum body width including panel ribs.'),
      ('BodyHeight',3874/76.2,'BR VG001C: 3874 mm crown above railhead.'),
      ('Wheelbase',9000/76.2,'BR VG001C: 9000 mm between axle centres.'),
      ('FloorZ',1214/76.2,'BR VG001C: 1214 mm top of floor above railhead.'),
      ('BufferZ',1048/76.2,'BR VG001C: 1048 mm buffer centre above railhead.'),
      ('BufferSpacing',1750/76.2,'BR VG001C: 1750 mm transverse buffer centres.'),
      ('BufferProjection',620/76.2,'BR VG001C: 620 mm headstock face to buffer face.'),
      ('BufferHeadDiameter',457/76.2,'BR VG001C: 457 mm hydraulic buffer head diameter.'),
      ('RoofOverhang',192/76.2,'(13204 mm roof - 12820 mm headstocks)/2, BR VG001C.'),
      ('InsideLengthDeduction',44/76.2,'12820 - 12776 mm; prototype end sheets differ from inward manufacturing reinforcement.'),
      ('CentrePostWidth',140/76.2,'BR VG001C central 140 mm between two 6318 mm apertures.'),
      ('ClearDoorHeight',2200/76.2,'BR VG001C: 2200 mm vertical opening above floor.'),
    ]
    for key,value,description in values:parameter(d,key,value,description)
    parameter(d,'JournalSpacing',2070/76.2,'BR VG001C: 2070 mm between prototype journals. Evidence only; OO bearing positions use Fit.BearingCarrierGap.','Reference dimensions')
    d.setEditorMode('JournalSpacing',1)
    # The closed panels conceal the prototype's clear-aperture datums. Retain
    # these evidence values without presenting them as editable shape controls.
    d.setEditorMode('InsideLengthDeduction',1)
    d.setEditorMode('CentrePostWidth',1)
    driven(d,'RoofLength','D.HeadstockLength + 2 * D.RoofOverhang')
    driven(d,'OverallLength','D.HeadstockLength + 2 * D.BufferProjection')
    driven(d,'InsideLength','D.HeadstockLength - D.InsideLengthDeduction')
    driven(d,'Aperture','(D.InsideLength - D.CentrePostWidth) / 2')
    note(d,'Source','BR Book 320 VG001C Issue 2, design sheet V1022. General arrangement drawing is not reproduced by this model in every undimensioned detail.')
    note(d,'Identity','Unnumbered production VGA, VG001C clasp-braked arrangement. Late-1980s presentation choice; no specific number/period recovered from the uploaded STL. Not a VKA.')
    f=doc.addObject('App::DocumentObjectGroup','Fit');f.Label='02 Manufacturing and interfaces - editable model values'
    vals=[
      ('PanelWall',1.4,'Inward wall retained for broad-panel stability; deliberate printing adjustment, awaiting resin trials.'),
      ('EndWall',1.4,'Inward end-sheet reinforcement; prototype sheet is thinner.'),
      ('RoofWall',1.4,'Radial roof shell wall.'),
      ('DeckThickness',1.8,'Flat deck; top stays at D.FloorZ.'),
      ('FitGap',0.2,'Clearance per mating face; validate coupon.'),
      ('JointGap',0.25,'Visible panel/roof seam clearance.'),
      ('RibWidth',0.72,'Main rib face width; photographic estimate reduced from source 1.196 mm.'),
      ('RibDepth',0.50,'Maximum rib/fastener projection, included within D.BodyWidth. R02 rib face sits behind the fastener relief.'),
      ('RibLip',0.22,'Hat-section flange extension on each side of the rib face; drives every rib section.'),
      ('PanelSplit',0.0,'Moves centre seam longitudinally; both panel lengths and ribs follow.'),
      ('PanelBottomOffset',0.60,'Panel lower edge below nominal floor, drawing-scaled/inferred.'),
      ('FixedRoofWidth',26.8,'Approximate end drawing scaling (about 26.5-27.6 mm); junction width remains inferred.'),
      ('RoofRise',4.3,'Photo-estimated crown-to-black-roof-eave rise, about3.8-4.8 mm; native circular surface.'),
      ('ShoulderDrop',3.7,'Inferred drop below the clear-opening upper datum to the vertical panel tangent; approximately±0.7 mm. Opening height and visible bend are different features.'),
      ('ShoulderRound',2.4,'Inferred bend radius at vertical-to-sloping panel transition.'),
      ('WheelDiameter',12.0,'Selected 12-mm plain disc wheelset; prototype 920/76.2=12.07349 mm.'),
      ('AxleLength',26.0,'Alan Gibson 4009 OO plain discs: published 26-mm pinpoint axle.'),
      ('AxleDiameter',2.0,'Published Alan Gibson axle diameter.'),
      ('BackToBack',14.5,'OO envelope assumption; verify actual wheelset.'),
      ('WheelWidth',2.4,'Conservative wheel-envelope assumption; measure purchased wheelset.'),
      ('FlangeDepth',0.65,'Conservative flange-envelope assumption; measure purchased wheelset.'),
      ('BearingSeatDiameter',2.20,'Preserved nominal source bore; 4M63F dimensions need measurement, coupon first.'),
      ('BearingSeatDepth',2.60,'Preserved mesh-derived seat depth, awaiting physical bearing measurement.'),
      ('BearingCarrierGap',22.82,'Preserved inboard carrier gap; physical bearing/pinpoint seating unresolved.'),
      ('BufferBore',2.20,'Preserved source buffer-shank bore; measure Lanarkshire BP08 mounting shank.'),
      ('WireBore',0.60,'For nominal0.5 mm lock rods/handrails; drill/ream after printing.'),
      ('M2Clearance',2.20,'Clearance hole; fit coupon and chase after printing.'),
      ('M16Clearance',1.80,'Suspension-module fixing hole; drill after printing.'),
      ('CouplingWidth',3.20,'NEM362 maximum nominal H0 socket clear width; physical clip fit untested.'),
      ('CouplingHeight',1.75,'NEM362 maximum nominal socket clear height.'),
      ('CouplingLength',7.10,'NEM362 nominal socket sleeve length.'),
      ('CouplingCeiling',8.50,'NEM362 socket internal ceiling above railhead.'),
      ('CouplingSetback',7.5,'Nominal buffer-face to socket mouth; adjustable for chosen coupling.'),
      ('CouplingPivotInset',17.0,'Pivot behind headstock; model assembly provision, not a prototype dimension.'),
      ('BrakeGap',0.85,'Minimum intended radial shoe/tread gap; non-functional brake representation.'),
      ('BallastLength',52.0,'Internal secured ballast space length.'),
      ('BallastWidth',20.0,'Internal secured ballast space width.'),
      ('BallastDepth',3.0,'Internal ballast pocket depth.'),
    ]
    for key,value,description in vals:
        # A seam coordinate may lie either side of the wagon origin. Length
        # clamps a negative direct edit; Distance retains the signed position.
        parameter(f,key,value,description,typ='App::PropertyDistance' if key=='PanelSplit' else 'App::PropertyLength')
    parameter(f,'MinimumRadius',571.5,'Chosen fourth-radius CAD comparison, consumed by curve analysis; no physical running claim.','Verification inputs')
    parameter(f,'CouplingSwing',15.0,'Each-way limit consumed by the CAD sweep; actual angle is AssemblyControls.CouplingAngleA/B.','Verification inputs',typ='App::PropertyAngle')
    driven(f,'AxleZ','Fit.WheelDiameter / 2')
    driven(f,'SideSkinHalf','D.BodyWidth / 2 - Fit.RibDepth')
    driven(f,'PanelBottomZ','D.FloorZ - Fit.PanelBottomOffset')
    driven(f,'ShoulderZ','D.FloorZ + D.ClearDoorHeight - Fit.ShoulderDrop')
    driven(f,'RoofEdgeZ','D.BodyHeight - Fit.RoofRise')
    driven(f,'DeckWidth','2 * (Fit.SideSkinHalf - Fit.PanelWall - Fit.FitGap)')
    driven(f,'DeckBottom','D.FloorZ - Fit.DeckThickness')
    driven(f,'RoofRadius','((Fit.FixedRoofWidth / 2) ^ 2 + Fit.RoofRise ^ 2) / (2 * Fit.RoofRise)')
    driven(f,'RoofCircleZ','D.BodyHeight - Fit.RoofRadius')
    driven(f,'ShoulderDeltaY','Fit.FixedRoofWidth/2 - (Fit.SideSkinHalf-Fit.ShoulderRound)')
    driven(f,'ShoulderDeltaZ','Fit.RoofEdgeZ-Fit.ShoulderZ')
    q='(Fit.ShoulderDeltaY^2+Fit.ShoulderDeltaZ^2)'
    driven(f,'ShoulderTangentY','Fit.SideSkinHalf-Fit.ShoulderRound + (Fit.ShoulderRound^2*Fit.ShoulderDeltaY + Fit.ShoulderRound*Fit.ShoulderDeltaZ*sqrt('+q+'-Fit.ShoulderRound^2))/'+q)
    driven(f,'ShoulderTangentZ','Fit.ShoulderZ + (Fit.ShoulderRound^2*Fit.ShoulderDeltaZ-Fit.ShoulderRound*Fit.ShoulderDeltaY*sqrt('+q+'-Fit.ShoulderRound^2))/'+q)
    c=doc.addObject('App::DocumentObjectGroup','AssemblyControls');c.Label='03 Assembly display controls'
    parameter(c,'Explode',1.0,'0 assembles the exploded links; 1 uses normal exploded offsets.',typ='App::PropertyFloat')
    parameter(c,'CouplingAngleA',0.,'Drawbar A rotation; test only within supported clearance range.',typ='App::PropertyAngle')
    parameter(c,'CouplingAngleB',0.,'Drawbar B rotation; test only within supported clearance range.',typ='App::PropertyAngle')
    doc.recompute()
    return d,f,c

class Builder:
    def __init__(self,doc,group):self.d=doc;self.g=group
    def add(self,typ,name):
        o=self.d.addObject(typ,name);self.g.addObject(o)
        try:o.Visibility=False
        except Exception:pass
        return o
    def ex(self,o,p,value):o.setExpression(p,value)
    def set(self,o,p,value):
        if isinstance(value,str):o.setExpression(p,value)
        elif p.startswith('Placement.Base.'):
            v=o.Placement.Base;setattr(v,p[-1],float(value));o.Placement.Base=v
        else:setattr(o,p,value)
    def box(self,n,l,w,h,x=0,y=0,z=0):
        o=self.add('Part::Box',n)
        for p,v in [('Length',l),('Width',w),('Height',h),('Placement.Base.x',x),('Placement.Base.y',y),('Placement.Base.z',z)]:self.set(o,p,v)
        return o
    def cyl(self,n,r,h,x=0,y=0,z=0,axis=(0,0,1)):
        o=self.add('Part::Cylinder',n)
        o.Placement.Rotation=App.Rotation(V(0,0,1),V(*axis))
        for p,v in [('Radius',r),('Height',h),('Placement.Base.x',x),('Placement.Base.y',y),('Placement.Base.z',z)]:self.set(o,p,v)
        return o
    def cone(self,n,r1,r2,h,x=0,y=0,z=0,axis=(0,0,1)):
        o=self.add('Part::Cone',n);o.Placement.Rotation=App.Rotation(V(0,0,1),V(*axis))
        for p,v in [('Radius1',r1),('Radius2',r2),('Height',h),('Placement.Base.x',x),('Placement.Base.y',y),('Placement.Base.z',z)]:self.set(o,p,v)
        return o
    def fuse(self,n,items):
        if len(items)==1:return items[0]
        o=self.add('Part::MultiFuse',n);o.Shapes=items;o.Refine=True;return o
    def cut(self,n,base,tool):
        o=self.add('Part::Cut',n);o.Base=base;o.Tool=tool;o.Refine=True;return o
    def common(self,n,base,tool):
        o=self.add('Part::Common',n);o.Base=base;o.Tool=tool;o.Refine=True;return o
    def poly(self,n,points):
        """Native expression-driven closed polygon. Points are xyz expressions."""
        o=self.add('Part::Polygon',n);o.Close=True
        def s(v):return v if isinstance(v,str) else f'{v:.12g} mm'
        o.setExpression('Nodes','list('+';'.join('vector('+ ';'.join(s(v) for v in p)+')' for p in points)+')')
        return o
    def extrude(self,n,base,direction,length):
        o=self.add('Part::Extrusion',n);o.Base=base;o.DirMode='Custom';o.Dir=V(*direction);o.Solid=True
        self.set(o,'LengthFwd',length);return o
    def offset(self,n,base,amount,fill=False):
        o=self.add('Part::Offset2D',n);o.Source=base;o.Join=0;o.Fill=fill;o.Intersection=False
        self.set(o,'Value',amount);return o
    def link(self,n,base,x=0,y=0,z=0,rotation=None):
        o=self.add('App::Link',n);o.setLink(base);o.LinkTransform=True
        if rotation:o.LinkPlacement.Rotation=rotation
        for a,v in zip('xyz',[x,y,z]):self.set(o,'LinkPlacement.Base.'+a,v) if isinstance(v,str) else o.setExpression('LinkPlacement.Base.'+a,str(v)+' mm')
        return o

def valid(o):
    sh=Part.getShape(o)
    return not sh.isNull() and sh.isValid() and sh.isClosed() and len(sh.Solids)==1 and sh.Volume>0
