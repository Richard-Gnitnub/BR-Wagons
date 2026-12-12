"""R02 frame-detail helper: photographic handbrake lever and pierced guide.

Root integration: remove the R01 `for sy ... Hand_Brake_Lever` three-feature
loop, then append `build_handbrake_details(doc, params, construction)` to
frameparts before forming Underframe_Structure. No other frame edit is made.

Evidence: Steve Jones, VEA230038, Duddeston March1983; Bluebell's preserved
WGB4228 /230380 photograph. Both show a broad flat lever rising towards a long
vertical guide. The 8.8..13.5mm lever heights and approximately4..14mm guide
range are photo proportions, not labelled BR dimensions. The opposite-side
longitudinal orientation is retained from R01 because no decisive underside
or both-sides survey has been recovered. Fine perforations are unprinted.
"""
import FreeCAD as App
import Part
import Sketcher
from FreeCAD import Vector


def build_handbrake_details(doc, params, construction):
    created=[]
    def add(kind,name):
        o=doc.addObject(kind,'FD_R02_'+name);created.append(o);return o
    def expr(o,name,v):
        if isinstance(v,str):o.setExpression(name,v)
        elif name.startswith('Placement.Base.'):
            p=o.Placement;setattr(p.Base,name[-1],v);o.Placement=p
        else:setattr(o,name,v)
    def place(o,x,y,z):
        for axis,v in zip('xyz',(x,y,z)):expr(o,'Placement.Base.'+axis,v)
    def box(name,l,w,h,x,y,z):
        o=add('Part::Box',name)
        for prop,v in [('Length',l),('Width',w),('Height',h)]:expr(o,prop,v)
        place(o,x,y,z);return o
    def cyl(name,r,h,x,y,z,side):
        o=add('Part::Cylinder',name);o.Radius=r;o.Height=h
        o.Placement.Rotation=App.Rotation(Vector(0,0,1),Vector(0,side,0));place(o,x,y,z);return o
    def plate(name,points,thickness,y,side):
        s=add('Sketcher::SketchObject',name+'_Profile')
        for i,(x,z) in enumerate(points):
            nx,nz=points[(i+1)%len(points)]
            s.addGeometry(Part.LineSegment(Vector(x,z,0),Vector(nx,nz,0)),False)
        for i in range(len(points)):
            s.addConstraint(Sketcher.Constraint('Coincident',i,2,(i+1)%len(points),1))
        for i,(x,z) in enumerate(points):
            for axis,v in [('X',x),('Y',z)]:
                c=s.addConstraint(Sketcher.Constraint('Distance'+axis,i,1,float(v)))
                s.renameConstraint(c,'Vertex%d_%s'%(i,axis))
        s.Placement.Rotation=App.Rotation(Vector(1,0,0),90)
        place(s,0,y,'Parameters.FloorZ - 16 mm')
        e=add('Part::Extrusion',name);e.Base=s;e.DirMode='Custom';e.Dir=Vector(0,side,0);e.LengthFwd=thickness;e.Solid=True
        return e
    def fuse(name,objs):
        o=add('Part::MultiFuse',name);o.Shapes=objs;o.Refine=True;return o
    def cut(name,base,tool):
        o=add('Part::Cut',name);o.Base=base;o.Tool=tool;o.Refine=True;return o
    assemblies=[]
    for side,label in [(1,'RH'),(-1,'LH')]:
        sg='' if side>0 else '-'
        # The centre-line rises towards the guide; the R01 round rod fell.
        lever_outline=[(-1.95,8.62),(-1.2,8.47),(3.85,9.77),(9.35,11.72),
                       (13.7,13.22),(15.15,13.22),(15.15,13.87),(13.55,13.98),
                       (9.15,12.48),(3.65,10.52),(-1.95,9.35)]
        lever=plate(label+'_Flat_Handbrake_Lever',lever_outline,0.40,
                    sg+'(Parameters.BodyWidth/2 + 0.25 mm)',side)
        # Narrow drop strap and a relief pin connect the blade to the solebar.
        strap=box(label+'_Pivot_Drop_Strap',0.70,1.25,5.25,-1.85,
                  'Parameters.BodyWidth/2 - 0.70 mm' if side>0 else '-Parameters.BodyWidth/2 - 0.55 mm',
                  'Parameters.FloorZ - 7.1 mm')
        pin=cyl(label+'_Pivot_Pin',0.43,0.9,-1.5,
                sg+'(Parameters.BodyWidth/2 - 0.15 mm)','Parameters.FloorZ - 7.1 mm',side)
        guide_outline=[(13.55,3.9),(14.55,3.9),(14.55,13.9),(13.55,13.9)]
        guideblank=plate(label+'_Handbrake_Guide_Blank',guide_outline,0.60,
                         sg+'(Parameters.BodyWidth/2 + 0.25 mm)',side)
        holes=[]
        for i,z in enumerate([5.0,6.1,7.2,8.3,9.4,10.5,11.6,12.7]):
            holes.append(cyl(label+'_Guide_Hole_%02d'%i,0.20,0.9,14.05,
                             sg+'(Parameters.BodyWidth/2 + 0.10 mm)',
                             'Parameters.FloorZ - '+str(16-z)+' mm',side))
        guide=cut(label+'_Pierced_Handbrake_Guide',guideblank,fuse(label+'_Guide_Holes',holes))
        mount=box(label+'_Guide_Top_Mount',1.5,1.60,0.8,13.30,
                  'Parameters.BodyWidth/2 - 1.15 mm' if side>0 else '-Parameters.BodyWidth/2 - 0.45 mm',
                  'Parameters.FloorZ - 2.6 mm')
        assembly=fuse(label+'_Handbrake_Detail',[lever,strap,pin,guide,mount])
        # OCCT7.8's optional same-domain refinement invalidates this thin,
        # pierced union; the ordinary unrefined boolean is a valid one-solid
        # shape. Keep the exact native features rather than heal a mesh.
        assembly.Refine=False
        assembly.Label='R02 '+label+' handbrake — flat rising lever and pierced guide'
        assembly.addProperty('App::PropertyString','EvidenceNote','Verification')
        assembly.EvidenceNote='Photographic shape refinement; absolute positions approximately traced, opposite-side orientation retained from R01. Perforations and fine blade not physically printed.'
        assemblies.append(assembly)
    doc.recompute()
    for o in assemblies:
        if o.Shape.isNull() or not o.Shape.isValid() or len(o.Shape.Solids)!=1:
            raise RuntimeError(o.Name+' must remain one connected valid handbrake detail')
    construction.extend(created)
    return assemblies


if __name__=='__main__':
    from pathlib import Path
    import json
    doc=App.newDocument('R02_Handbrake_Probe')
    p=doc.addObject('Spreadsheet::Sheet','Parameters')
    for i,(a,v) in enumerate([('BodyWidth','31.496063 mm'),('FloorZ','16 mm')],1):
        p.set('A'+str(i),a);p.set('B'+str(i),v);p.setAlias('B'+str(i),a)
    doc.recompute();history=[];parts=build_handbrake_details(doc,p,history)
    out=Path(__file__).parent/'frame_detail_probe';out.mkdir(exist_ok=True)
    doc.saveAs(str(out/'R02_Handbrake_Probe.FCStd'))
    print(json.dumps({o.Name:{'valid':o.Shape.isValid(),'solids':len(o.Shape.Solids),'volume_mm3':o.Shape.Volume} for o in parts},indent=2))
