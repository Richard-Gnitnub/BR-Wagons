#!/usr/bin/env python3
"""Read-only native VBA buffer reference extraction for low-memory checks."""
import argparse,hashlib,json,sys,traceback
from pathlib import Path
try:import FreeCAD as App
except ImportError:
    sys.path[:0]=['/usr/lib/freecad-python3/lib','/usr/lib/freecad/lib']
    import FreeCAD as App
import Part


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def extract(donor,output):
    path=Path(donor).resolve();out=Path(output).resolve();out.mkdir(parents=True,exist_ok=True)
    before=sha(path);print('Opening donor only',flush=True)
    d=App.openDocument(str(path));print('Donor opened',flush=True);d.recompute()
    buffers={suffix:d.getObject('HydraulicBuffer'+suffix).Shape for suffix in ['AL','AR','BL','BR']}
    # Combine the independently measured analytic bounds. Some FreeCAD builds
    # terminate inside makeCompound for these accepted historical buffer shapes;
    # no compound is needed to establish their overall length.
    envelope=[shape.optimalBoundingBox() for shape in buffers.values()]
    total_length=max(b.XMax for b in envelope)-min(b.XMin for b in envelope)
    centres=[d.getObject('BearingBlock'+s).Shape.optimalBoundingBox() for s in ['AL','BL']]
    span=abs((centres[1].XMin+centres[1].XMax-centres[0].XMin-centres[0].XMax)/2)
    sides=[buffers[s].optimalBoundingBox() for s in ['AL','AR']]
    spacing=abs((sides[1].YMin+sides[1].YMax-sides[0].YMin-sides[0].YMax)/2)
    model=dict(name='VBA 200586 R01 actual donor',span=span,length=total_length,buffer_spacing=spacing,buffer_radius=max(x.YLength for x in sides)/2)
    parts=[]
    for name,shape in buffers.items():
        file=out/('HydraulicBuffer'+name+'.brep');shape.exportBrep(str(file))
        parts.append(dict(suffix=name,file=file.name,sha256=sha(file),valid=shape.isValid(),solids=len(shape.Solids),volume_mm3=shape.Volume))
    meta=dict(source=str(path),source_sha256=before,preserved=before==sha(path),model=model,parts=parts,
              coupling_interface='NOT APPLICABLE: schematic screw-coupling references, no working NEM interface in donor',
              method='Actual accepted native donor buffer solids, not reconstructed envelopes; donor file never saved')
    (out/'reference.json').write_text(json.dumps(meta,indent=2),encoding='utf-8');print(json.dumps(meta,indent=2),flush=True)
    App.closeDocument(d.Name)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--donor',required=True);p.add_argument('--output',required=True);a=p.parse_args()
    try:extract(a.donor,a.output)
    except BaseException:print(traceback.format_exc(),flush=True);raise
