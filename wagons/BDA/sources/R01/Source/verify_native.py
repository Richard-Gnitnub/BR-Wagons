"""Reopen the exact master, verify native geometry and exercise live controls."""
import argparse
import hashlib
import json
from math import isclose
from pathlib import Path
from zipfile import ZipFile

import FreeCAD as App
import Part

V=App.Vector
EPS=1e-5


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def checked(shape):
    if shape.isNull() or not shape.Solids or not shape.isValid() or shape.Volume<=0:
        raise ValueError('Invalid native solid')
    return shape


def close(a,b,limit=EPS):
    if not isclose(a,b,rel_tol=0,abs_tol=limit):
        raise ValueError(f'Expected {b:.9f}, got {a:.9f}')


def change(doc,alias,value):
    sheet=doc.Parameters
    sheet.set(sheet.getCellFromAlias(alias),f'={value}')
    doc.recompute()
    problems=[o.Name for o in doc.Objects if 'Invalid' in o.State or 'Error' in o.State]
    if problems:
        raise ValueError(f'Native recompute errors for {alias}: {problems}')


def shape_signature(shape):
    box=shape.optimalBoundingBox()
    return (box.XMin,box.YMin,box.ZMin,box.XMax,box.YMax,box.ZMax,shape.Volume,len(shape.Solids))


def compare_shapes(a,b):
    for x,y in zip(shape_signature(checked(a)),shape_signature(checked(b))):
        close(x,y)


def verify(root):
    model=root/'native/BR_BDA_R01.FCStd'
    manifest=json.loads((root/'records/native-manifest.json').read_text())
    doc=App.openDocument(str(model))
    doc.recompute()
    components={}
    for row in manifest['components']:
        obj=doc.getObject(row['name'])
        shape=checked(obj.Shape)
        components[row['id']]=dict(type=obj.TypeId,solids=len(shape.Solids),volume_mm3=shape.Volume,
                                   bounds_mm=list(shape_signature(shape)[:6]))
        if row['process'] in ('FDM','RESIN') and len(shape.Solids)!=1:
            raise ValueError(f'Printable part is disconnected: {row["id"]}')
    checks={}
    sources={r['id']:r['name'] for r in manifest['components']}
    instances={}
    for scene,arrangement in manifest['arrangements'].items():
        for row in arrangement:
            obj=doc.getObject(row['name'])
            if not obj.isDerivedFrom('App::Link') or obj.LinkedObject.Name!=sources[row['id']]:
                raise ValueError(f'{obj.Name} lacks source link')
            checked(obj.Shape)
        instances[scene]=len(arrangement)
    checks['linked_occurrences']=instances

    def links(kind,scene='assembled'):
        return [doc.getObject(row['name']) for row in manifest['arrangements'][scene] if row['id']==kind]

    def box(name):
        return checked(doc.getObject(name).Shape).optimalBoundingBox()

    bogie_defs=links('y25_bolster')
    assembly_bolsters=links('bolster')
    headstock=box('HeadstockPlate')
    bogie_centres=sorted(o.LinkPlacement.Base.x for o in bogie_defs)
    foot=sorted(o.Shape.optimalBoundingBox().Center.x for o in assembly_bolsters)
    close(2*headstock.XMax,208.)
    close(bogie_centres[1]-bogie_centres[0],160.)
    close(len(foot),6)
    spacings=[y-x for x,y in zip(foot,foot[1:])]
    for actual,dimension in zip(spacings,[2565,2540,2540,2540,2565]):
        close(actual,dimension/76.2)
    close(len(links('load_winch')),12)
    close(len(links('stanchion')),12)
    buffer_bounds=[o.Shape.optimalBoundingBox() for o in links('buffer')]
    face_length=max(b.XMax for b in buffer_bounds)-min(b.XMin for b in buffer_bounds)
    close(face_length,208+1040/76.2)
    close(box('DeckTile2').ZMax,1258/76.2)
    checks['geometry']=dict(headstocks_mm=2*headstock.XMax,bogie_centres_mm=160,deck_top_mm=1258/76.2,
                            buffer_faces_mm=face_length,bolster_centre_x_mm=foot,removable_stakes=12,load_winches=12)
    original=shape_signature(doc.DeckTile2.Shape)
    groove_original=doc.DeckTile2.Shape.Volume
    change(doc,'DeckGrooveDepth','0.26 mm')
    close(box('DeckTile2').ZLength,1.22)
    groove_new=doc.DeckTile2.Shape.Volume
    if groove_new >= groove_original:
        raise ValueError('Deck joint edit did not remove material')
    close(links('deck_centre')[0].Shape.Volume,groove_new)
    close(links('deck_centre','exploded')[0].Shape.Volume,groove_new)
    change(doc,'DeckGrooveDepth','0.21 mm')
    restored=shape_signature(doc.DeckTile2.Shape)
    for a,b in zip(original,restored):
        close(a,b)

    pin=doc.StakeSocket0
    close(pin.Radius.Value,.56)
    starting_volume=doc.TimberBolster.Shape.Volume
    change(doc,'StakeClearance','0.23 mm')
    close(pin.Radius.Value,.59)
    if doc.TimberBolster.Shape.Volume>=starting_volume:
        raise ValueError('Stake allowance edit did not enlarge sockets')
    change(doc,'StakeClearance','0.17 mm')
    close(pin.Radius.Value,.56)
    close(doc.TimberBolster.Shape.Volume,starting_volume)

    movable=[]
    for group,prefix,pivot,angle in [('bogie_','Bogie',80,9.117),('coupler_','Coupler',104.5,32.4)]:
        for end,sign in [('A',-1),('B',1)]:
            row=next(x for x in manifest['arrangements']['assembled'] if x['group']==group+end)
            name=row['name']
            alias=prefix+'Yaw'+end
            movable.append((name,alias,sign*pivot,angle,doc.getObject(name).Shape.copy()))
    for direction in (-1,1):
        for _,alias,_,angle,_ in movable:
            doc.Parameters.set(doc.Parameters.getCellFromAlias(alias),f'={direction*angle} deg')
        doc.recompute()
        for name,_,x,angle,original_shape in movable:
            rotated=original_shape.copy()
            rotated.rotate(V(x,0,0),V(0,0,1),direction*angle)
            compare_shapes(doc.getObject(name).Shape,rotated)
    for _,alias,_,_,_ in movable:
        doc.Parameters.set(doc.Parameters.getCellFromAlias(alias),'0 deg')
    doc.recompute()
    checks['ordinary_native_edits']=dict(DeckGrooveDepth=[.21,.26,.21],StakeClearance=[.17,.23,.17],
                                         articulated_bogies_deg=[-9.117,9.117],
                                         articulated_couplers_deg=[-32.4,32.4],
                                         source_and_assembly_follow='PASS',restored='PASS')
    doc_name=doc.Name
    App.closeDocument(doc_name)
    doc=App.openDocument(str(model))
    doc.recompute()
    for a,b in zip(shape_signature(checked(doc.DeckTile2.Shape)),original):
        close(a,b)
    App.closeDocument(doc.Name)
    with ZipFile(model) as archive:
        if archive.testzip():
            raise ValueError('FCStd CRC failed')
        gui=archive.read('GuiDocument.xml').decode() if 'GuiDocument.xml' in archive.namelist() else ''
        data=archive.read('Document.xml').decode()
        if 'FeaturePython' in data:
            raise ValueError('The model has an external Python proxy type')
    checks['reopen_recompute']='PASS'
    checks['saved_gui']={'recorded':bool(gui),'finescale_view_setting': '0.01' in gui and 'AngularDeflection' in gui}
    checks['external_python_proxy_count']=0
    return dict(status='PASS',freecad_version='.'.join(App.Version()[:3]),native_sha256=sha(model),
                checks=checks,components=components,physical_trials='NOT RUN')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    args=parser.parse_args()
    result=verify(args.root.resolve())
    output=args.root/'records/native-verification.json'
    output.write_text(json.dumps(result,indent=2)+'\n')
    print(output,flush=True)
