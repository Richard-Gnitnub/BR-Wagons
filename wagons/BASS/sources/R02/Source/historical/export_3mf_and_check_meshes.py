#!/usr/bin/env python3
"""Audit delivered STL bytes and make geometry-only 3MF parts layouts.

Run with Python 3 plus NumPy, SciPy, lib3mf and Matplotlib. No mesh repair or
geometry smoothing is applied. Exact-coordinate deduplication reconstructs
STL connectivity; resource triangles keep their input order and winding.

The output is one or more unsupported geometry layouts, not PreForm print
jobs. Bed packing is a bounding-box check only. No resin, support, slicing
or exposure qualification is implied. Paths are relative to this script's
directory, so the complete pack can be moved to another computer.
"""
from pathlib import Path
import csv, hashlib, io, json, math, struct, sys, zipfile
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape, quoteattr
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
import lib3mf

ROOT=Path(__file__).resolve().parent
NAME='Bass_ZDA_R02'
NS='http://schemas.microsoft.com/3dmanufacturing/core/2015/02'
MANIFEST=ROOT/'build_manifest.json'
BED=(200.0,125.0,235.0)
GAP=3.0
BORDER=3.0


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def read_stl(path):
    data=path.read_bytes()
    if len(data)>=84:
        count=struct.unpack_from('<I',data,80)[0]
        if len(data)==84+50*count:
            dt=np.dtype([('normal','<f4',(3,)),('v','<f4',(3,3)),('attribute','<u2')])
            tri=np.frombuffer(data,dtype=dt,count=count,offset=84)['v'].astype(np.float64)
            fmt='binary'
        else:tri=None
    else:tri=None
    if tri is None:
        lines=data.decode('ascii').splitlines()
        vals=[list(map(float,s.split()[1:])) for s in lines if s.lstrip().startswith('vertex ')]
        tri=np.asarray(vals,dtype=np.float64).reshape(-1,3,3);fmt='ASCII'
    if len(tri)==0 or not np.isfinite(tri).all():raise ValueError('Empty/non-finite STL: '+path.name)
    vertices,inv=np.unique(tri.reshape(-1,3),axis=0,return_inverse=True)
    faces=inv.reshape(-1,3).astype(np.int32)
    return vertices,faces,fmt


def audit(vertices,faces,item,path,fmt):
    n=len(faces);t=vertices[faces]
    normals=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
    cross_norm=np.linalg.norm(normals,axis=1)
    degenerate=int(np.count_nonzero(cross_norm<=2e-12))
    duplicated=int(n-len(np.unique(np.sort(faces,axis=1),axis=0)))
    edges=np.vstack([faces[:,[0,1]],faces[:,[1,2]],faces[:,[2,0]]])
    ids=np.tile(np.arange(n,dtype=np.int32),3)
    _,edge_inv,counts=np.unique(np.sort(edges,axis=1),axis=0,return_inverse=True,return_counts=True)
    sums=np.bincount(edge_inv,weights=np.where(edges[:,0]<edges[:,1],1,-1))
    bad_winding=int(np.count_nonzero((counts==2)&(sums!=0)))
    order=np.argsort(edge_inv,kind='stable');ordered=edge_inv[order]
    same=ordered[1:]==ordered[:-1]
    a=ids[order[:-1]][same];b=ids[order[1:]][same]
    graph=coo_matrix((np.ones(len(a),dtype=np.int8),(a,b)),shape=(n,n)).tocsr()
    comp,labels=connected_components(graph,directed=False)
    bounds=np.array([vertices.min(axis=0),vertices.max(axis=0)])
    extent=bounds[1]-bounds[0]
    # Shift the integration origin for numerical stability; the closed-mesh
    # signed volume is invariant to that translation.
    centered=t-vertices.mean(axis=0)
    volume=float(np.einsum('ij,ij->i',centered[:,0],np.cross(centered[:,1],centered[:,2])).sum()/6)
    nominal=float(item['volume_mm3'])
    delta=volume-nominal
    maxsize=float(np.max(np.abs(extent-np.asarray(item['size_mm']))))
    volume_tolerance=max(.02,.003*nominal)
    checks={
       'triangle_count_matches_manifest':n==item['triangles'],
       'closed_edges':bool(np.all(counts==2)),
       'consistent_winding':bad_winding==0,
       'single_surface_component':int(comp)==1,
       'no_degenerate_faces':degenerate==0,
       'no_duplicate_faces':duplicated==0,
       'positive_volume':volume>0,
       'native_bounds_agreement_0_01_mm':maxsize<=.01,
       'native_volume_agreement_0_3_percent_or_0_02_mm3':abs(delta)<=volume_tolerance,
       'positive_octant_within_float_roundoff':bool((bounds[0]>=-1e-5).all()),
    }
    return {
      'name':item['name'],'stl':path.name,'sha256':sha(path),'format':fmt,
      'status':'PASS' if all(checks.values()) else 'FAIL','checks':checks,
      'vertices':len(vertices),'triangles':n,'surface_components':int(comp),
      'boundary_edges':int(np.count_nonzero(counts==1)),
      'nonmanifold_edges':int(np.count_nonzero(counts>2)),
      'inconsistent_two_face_edges':bad_winding,
      'degenerate_faces':degenerate,'duplicate_faces':duplicated,
      'bounds_mm':bounds.tolist(),'size_mm':extent.tolist(),
      'max_size_difference_from_native_mm':maxsize,
      'mesh_volume_mm3':volume,'native_volume_mm3':nominal,
      'volume_difference_mm3':delta,'volume_difference_percent':100*delta/nominal,
      'volume_acceptance_mm3':volume_tolerance,
      'self_intersection_test':'NOT RUN - separate native solid validation is recorded by the main verification',
    }


def overlaps(a,b,tol=1e-9):
    return a[0]<b[0]+b[2]-tol and a[0]+a[2]>b[0]+tol and a[1]<b[1]+b[3]-tol and a[1]+a[3]>b[1]+tol


def contains(a,b,tol=1e-9):
    return b[0]>=a[0]-tol and b[1]>=a[1]-tol and b[0]+b[2]<=a[0]+a[2]+tol and b[1]+b[3]<=a[1]+a[3]+tol


def pack_once(meshes,key,heuristic):
    free=[(BORDER,BORDER,BED[0]-2*BORDER+GAP,BED[1]-2*BORDER+GAP)]
    placements={}
    for mesh in sorted(meshes,key=key,reverse=True):
        w,h=mesh['extent'][:2]
        options=[]
        for fi,r in enumerate(free):
            for rot in (0,90):
                pw,ph=(w,h) if rot==0 else (h,w)
                aw,ah=pw+GAP,ph+GAP
                if aw<=r[2]+1e-8 and ah<=r[3]+1e-8:
                    short=min(r[2]-aw,r[3]-ah);long=max(r[2]-aw,r[3]-ah)
                    if heuristic=='short':score=(short,long,r[1],r[0],rot)
                    elif heuristic=='bottom':score=(r[1]+ah,r[0],short,long,rot)
                    else:score=(r[2]*r[3]-aw*ah,short,r[1],r[0],rot)
                    options.append((score,fi,rot,pw,ph))
        if not options:return None
        _,fi,rot,pw,ph=min(options)
        r=free[fi];used=(r[0],r[1],pw+GAP,ph+GAP)
        placements[mesh['name']]={'x':r[0],'y':r[1],'rotation':rot,'width':pw,'depth':ph}
        nf=[]
        for f in free:
            if not overlaps(f,used):nf.append(f);continue
            fx,fy,fw,fh=f;ux,uy,uw,uh=used
            if ux>fx+1e-9:nf.append((fx,fy,ux-fx,fh))
            if ux+uw<fx+fw-1e-9:nf.append((ux+uw,fy,fx+fw-ux-uw,fh))
            if uy>fy+1e-9:nf.append((fx,fy,fw,uy-fy))
            if uy+uh<fy+fh-1e-9:nf.append((fx,uy+uh,fw,fy+fh-uy-uh))
        free=[f for i,f in enumerate(nf) if f[2]>1e-8 and f[3]>1e-8 and not any(i!=j and contains(g,f) and (g!=f or j<i) for j,g in enumerate(nf))]
    return placements


def pack(meshes):
    keys=[lambda m:max(m['extent'][:2]),lambda m:float(np.prod(m['extent'][:2])),lambda m:min(m['extent'][:2])]
    for key in keys:
        for heuristic in ('short','area','bottom'):
            result=pack_once(meshes,key,heuristic)
            if result is not None:return result
    raise RuntimeError('Bounding rectangles did not fit one 200 x125 mm bed with3 mm gaps; no out-of-bed layout was published.')


def pack_plates(meshes):
    """Deterministic multi-plate bounding layouts; never scale the model.

    Repeatedly try the full set of MaxRects order/score combinations while
    filling each plate. Parts that do not fit the current plate move to a
    later plate. This is a practical layout, not a minimum-plate proof.
    """
    if not meshes:
        raise ValueError('The build manifest contains no manufactured parts.')
    for m in meshes:
        size=m['extent']
        if size[2]>BED[2]+1e-7 or pack_once([m],lambda x:0,'short') is None:
            raise ValueError(m['name']+' does not fit the declared envelope in either in-plane orientation.')
    remaining=sorted(meshes,key=lambda m:(float(np.prod(m['extent'][:2])),max(m['extent'][:2]),m['name']),reverse=True)
    plates=[]
    while remaining:
        accepted=[];deferred=[];layout=None
        for m in remaining:
            try:
                trial=pack(accepted+[m])
            except RuntimeError:
                deferred.append(m)
            else:
                accepted.append(m);layout=trial
        if not accepted:
            raise RuntimeError('No part could be placed on an empty geometry plate.')
        plates.append((accepted,layout));remaining=deferred
    return plates


def make_3mf(meshes,layout,path,plate_number,plate_count):
    # Resources retain the exact input STL float coordinates and triangle order.
    b=io.StringIO();b.write('<?xml version="1.0" encoding="UTF-8"?>\n')
    b.write(f'<model unit="millimeter" xml:lang="en-GB" xmlns="{NS}">\n')
    b.write(f'<metadata name="Title">{escape(NAME)} - unsupported geometry-only plate {plate_number} of {plate_count}</metadata>\n')
    b.write('<metadata name="Application">BR 3D Modelling Reference Pack R01 export; no further mesh repairs during packaging</metadata>\n')
    b.write('<metadata name="Description">Individual parts, 200 x125 mm bounding layout, 3 mm nominal gaps. No supports, resin or printer settings. Not a PreForm job.</metadata>\n<resources>\n')
    for index,m in enumerate(meshes,1):
        b.write(f'<object id="{index}" type="model" name={quoteattr(m["name"])} partnumber={quoteattr(f"{index:02d}_"+m["name"])}><mesh><vertices>\n')
        for v in m['v']:b.write('<vertex x="%.17g" y="%.17g" z="%.17g"/>\n'%tuple(v))
        b.write('</vertices><triangles>\n')
        for f in m['f']:b.write('<triangle v1="%d" v2="%d" v3="%d"/>\n'%tuple(f))
        b.write('</triangles></mesh></object>\n')
    b.write('</resources><build>\n')
    for index,m in enumerate(meshes,1):
        l=layout[m['name']]
        R=np.eye(3) if l['rotation']==0 else np.array([[0,1,0],[-1,0,0],[0,0,1]])
        rotated=m['v']@R
        translation=np.array([l['x'],l['y'],0.])-rotated.min(axis=0)
        matrix=np.r_[R.flatten(),translation]
        transform=' '.join('%.17g'%x for x in matrix)
        b.write(f'<item objectid="{index}" transform="{transform}" partnumber={quoteattr(m["name"])}/>\n')
        l['matrix']=matrix.tolist(); l['bounds_mm']=[(rotated.min(axis=0)+translation).tolist(),(rotated.max(axis=0)+translation).tolist()]
    b.write('</build></model>\n')
    with zipfile.ZipFile(path,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        z.writestr('[Content_Types].xml','<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
        z.writestr('_rels/.rels','<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
        z.writestr('3D/3dmodel.model',b.getvalue())


def readback_3mf(path,meshes,layout):
    wrapper=lib3mf.get_wrapper();model=wrapper.CreateModel();reader=model.QueryReader('3mf')
    reader.SetStrictModeActive(True);reader.ReadFromFile(str(path))
    warnings=[reader.GetWarning(i) for i in range(reader.GetWarningCount())]
    iterator=model.GetMeshObjects(); results=[]; index=0
    while iterator.MoveNext():
        obj=iterator.GetCurrentMeshObject()
        if index>=len(meshes):
            raise ValueError('3MF readback contains an unexpected extra mesh object.')
        m=meshes[index]
        # lib3mf independently parses the actual saved ZIP/XML.
        vs=obj.GetVertices();fs=obj.GetTriangleIndices()
        vertices=np.array([list(v.Coordinates) for v in vs],dtype=np.float64)
        faces=np.array([list(f.Indices) for f in fs],dtype=np.int32)
        samev=np.array_equal(vertices,m['v']);samef=np.array_equal(faces,m['f'])
        result={'name':obj.GetName(),'vertices':obj.GetVertexCount(),'triangles':obj.GetTriangleCount(),
          'input_vertex_coordinates_exact':bool(samev),'input_faces_and_winding_exact':bool(samef),
          'lib3mf_manifold_and_oriented':obj.IsManifoldAndOriented(),
          'lib3mf_valid_object':obj.IsValid()}
        result['status']='PASS' if samev and samef and result['lib3mf_manifold_and_oriented'] and result['lib3mf_valid_object'] and result['name']==m['name'] else 'FAIL'
        results.append(result);index+=1
    with zipfile.ZipFile(path) as z:root=ET.fromstring(z.read('3D/3dmodel.model'))
    build=root.find('{'+NS+'}build');resources=root.find('{'+NS+'}resources')
    transformed=[]
    for item in build:
        idx=int(item.attrib['objectid'])-1;mt=np.array(list(map(float,item.attrib['transform'].split()))).reshape(4,3)
        pts=meshes[idx]['v']@mt[:3]+mt[3]
        transformed.append(np.array([pts.min(axis=0),pts.max(axis=0)]))
    allbounds=np.array([np.min([b[0] for b in transformed],axis=0),np.max([b[1] for b in transformed],axis=0)])
    mingap=1e30;collisions=[]
    for i,a in enumerate(transformed):
        for j,b in enumerate(transformed[i+1:],i+1):
            dx=max(a[0,0]-b[1,0],b[0,0]-a[1,0],0.)
            dy=max(a[0,1]-b[1,1],b[0,1]-a[1,1],0.)
            sep=math.hypot(dx,dy);mingap=min(mingap,sep)
            if sep<GAP-1e-6:collisions.append([meshes[i]['name'],meshes[j]['name'],sep])
    checks={'unit_millimeter':root.attrib['unit']=='millimeter',
      'mesh_resource_count':len(resources)==len(meshes),'build_item_count':len(build)==len(meshes),
      'lib3mf_mesh_object_count':index==len(meshes),
      'all_input_geometry_preserved':len(results)==len(meshes) and all(r['status']=='PASS' for r in results),
      'strict_reader_no_warnings':len(warnings)==0,
      'all_within_200x125x235':bool((allbounds[0]>=-1e-7).all() and (allbounds[1]<=np.array(BED)+1e-7).all()),
      'minimum_3_mm_xy_bbox_gap':len(collisions)==0}
    return {'status':'PASS' if all(checks.values()) else 'FAIL','file':path.name,'sha256':sha(path),
      'lib3mf_version':wrapper.GetLibraryVersion(),'units_xml':root.attrib['unit'],'checks':checks,'warnings':warnings,
      'objects':results,'build_bounds_mm':allbounds.tolist(),'nominal_printer_envelope_mm':list(BED),
      'minimum_xy_bbox_gap_mm':mingap if len(meshes)>1 else None,'gap_violations':collisions,
      'layout':layout,'not_qualified':['Support generation','Part orientation for resin printing','PreForm slicing','Material settings','Actual cured fit or running']}


def plot_layout(layout,meshes,path,plate_number,plate_count):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    fig=plt.figure(figsize=(13,9),facecolor='#f8fafb')
    ax=fig.add_axes([.06,.34,.70,.56]);ax.set_facecolor('white')
    ax.add_patch(Rectangle((0,0),BED[0],BED[1],fill=False,lw=1.7,ec='#284b5c'))
    for i,m in enumerate(meshes,1):
        l=layout[m['name']];ax.add_patch(Rectangle((l['x'],l['y']),l['width'],l['depth'],facecolor='#b8cfd8',edgecolor='#254b5d',lw=.7))
        ax.text(l['x']+l['width']/2,l['y']+l['depth']/2,str(i),ha='center',va='center',fontsize=8,color='#0c3549')
    ax.set_xlim(-2,202);ax.set_ylim(-2,127);ax.set_aspect('equal');ax.set_xlabel('X / mm');ax.set_ylabel('Y / mm');ax.grid(alpha=.13)
    fig.text(.06,.965,f'BASS ZDA R02 · GEOMETRY PLATE {plate_number} OF {plate_count}',fontsize=19,fontweight='bold',color='#183b4b')
    fig.text(.06,.935,'200 × 125 mm envelope · 3 mm bounding-box gaps · units: millimetres',fontsize=11,color='#234754')
    rows=max(1,math.ceil(len(meshes)/2))
    text_step=min(.0165,.235/max(1,rows-1))
    for i,m in enumerate(meshes,1):
        col=(i-1)//rows;row=(i-1)%rows
        fig.text(.06+col*.36,.260-row*text_step,f'{i:02d}  {m["name"]}',fontsize=7.8,color='#183b4b')
    fig.text(.79,.84,'UNSUPPORTED\nGEOMETRY',fontsize=13,fontweight='bold',color='#6d4c16',linespacing=1.5,va='top')
    fig.text(.79,.73,'Bounding layout only.\n\nChoose resin, orientation\nand supports in PreForm.\n\nFunctional parts may\nuse the retained FDM\nmanufacturing route.\n\nThis file contains no\nprinter or cure settings.',fontsize=10,color='#36525e',linespacing=1.5,va='top')
    fig.savefig(path,dpi=160)
    plt.close(fig)


def main():
    global NAME
    if not MANIFEST.exists():raise SystemExit('build_manifest.json is required before this check.')
    manifest=json.loads(MANIFEST.read_text());meshes=[];reports=[]
    NAME=manifest.get('model',NAME)
    items=manifest['parts'];names=[p['name'] for p in items]
    if not names or len(set(names))!=len(names):
        raise ValueError('Manifest requires a non-empty list of uniquely named manufactured parts.')
    if 'printed_parts' in manifest and set(names)!=set(manifest['printed_parts']):
        raise ValueError('Manifest parts and printed_parts disagree.')
    for item in manifest['parts']:
        path=ROOT/'STL'/item['stl'];v,f,fmt=read_stl(path)
        report=audit(v,f,item,path,fmt);reports.append(report)
        meshes.append({'name':item['name'],'v':v,'f':f,'extent':v.max(axis=0)-v.min(axis=0)})
        print('STL',item['name'],report['status'],len(f),flush=True)
    if any(r['status']!='PASS' for r in reports):
        result={'model':NAME,'manifest_sha256':sha(MANIFEST),'status':'FAIL','stl':reports,
                'method':'Actual STL readback; exact-coordinate topology; no repairs in this audit.',
                'three_mf':None,'three_mf_plates':[],'plate_count':0,'layout_images':[],
                'reason':'3MF generation withheld because at least one input STL failed the topology audit.'}
        (ROOT/'mesh_and_3mf_verification.json').write_text(json.dumps(result,indent=2)+'\n')
        (ROOT/'mesh_and_3mf_verification.txt').write_text(NAME+' — FAIL\n3MF withheld: input STL topology failure.\n'+'\n'.join(r['name']+': '+r['status'] for r in reports)+'\n')
        raise SystemExit(1)
    plates=pack_plates(meshes);readbacks=[];layout_files=[]
    for number,(plate_meshes,layout) in enumerate(plates,1):
        suffix='_Parts' if len(plates)==1 else f'_Parts_Plate_{number:02d}'
        out=ROOT/(NAME+suffix+'.3mf')
        make_3mf(plate_meshes,layout,out,number,len(plates))
        readback=readback_3mf(out,plate_meshes,layout)
        readback['plate_number']=number
        readback['part_names']=[m['name'] for m in plate_meshes]
        readbacks.append(readback)
        image=ROOT/('Bass_Parts_Layout.png' if len(plates)==1 else f'Bass_Parts_Layout_{number:02d}.png')
        plot_layout(layout,plate_meshes,image,number,len(plates));layout_files.append(image.name)
    placed=[n for p in readbacks for n in p['part_names']]
    all_parts_once=len(placed)==len(names) and len(set(placed))==len(names) and set(placed)==set(names)
    result={'model':NAME,'manifest_sha256':sha(MANIFEST),'status':'PASS' if all(r['status']=='PASS' for r in reports) and all(r['status']=='PASS' for r in readbacks) and all_parts_once else 'FAIL',
      'method':'Actual STL readback; exact-coordinate topology; no further repairs in this audit. Prior representation cleanup is recorded separately in stl_rounding_cleanup.json and stl_boundary_seam_cleanup.json. Geometry-only 3MF with named resources. Independent lib3mf strict readback plus XML transform/bounds check.',
      'mesh_settings_from_manifest':manifest['mesh_settings'],'stl':reports,
      'three_mf':readbacks[0] if len(readbacks)==1 else None,'three_mf_plates':readbacks,
      'plate_count':len(plates),'layout_images':layout_files,'all_manufactured_parts_present_once':all_parts_once,
      'limits':'No slicer/support or physical trial. Bounds and volume compare tessellated meshes with native manifest; no independent maximum surface error measurement.'}
    (ROOT/'mesh_and_3mf_verification.json').write_text(json.dumps(result,indent=2)+'\n')
    lines=[NAME+' - STL AND GEOMETRY-ONLY 3MF VERIFICATION','',f'Overall: {result["status"]}',f'STL parts: {len(reports)}',f'Triangles: {sum(r["triangles"] for r in reports):,}',f'Geometry plates: {len(plates)}',f'All manufactured parts present exactly once: {all_parts_once}']
    for rb in readbacks:
        gap=rb['minimum_xy_bbox_gap_mm']
        gap_text=f'{gap:.6f} mm' if gap is not None else 'not applicable (one part)'
        lines += [f'Plate {rb["plate_number"]}: {rb["status"]}; {rb["file"]}; lib3mf '+'.'.join(map(str,rb['lib3mf_version'])),f'Geometry bounds (mm): {rb["build_bounds_mm"]}',f'Minimum XY bounding-box gap: {gap_text}']
    lines += ['', 'Further mesh repairs during this audit: NONE. Prior representation cleanup is recorded in stl_rounding_cleanup.json and stl_boundary_seam_cleanup.json.','Reconstructed shared vertices only when their coordinates matched exactly.','3MF resources preserve final STL coordinates, triangle order and winding.','Build transforms apply in-plane orientation and placement only.','No geometry is scaled to make the layout fit.','','PARTS']
    for r in reports:lines.append(f'{r["name"]}: {r["status"]}; {r["triangles"]:,} triangles; {r["surface_components"]} surface component; {r["volume_difference_percent"]:+.5f}% native-volume difference')
    lines+=['','NOT RUN: PreForm slicing, supports, cure/shrinkage, physical fits and running.','This geometry layout is not a supported printer job.','Requested meshing deflection is not a measured maximum surface-error bound.']
    (ROOT/'mesh_and_3mf_verification.txt').write_text('\n'.join(lines)+'\n')
    print(json.dumps({'status':result['status'],'stl_parts':len(reports),'triangles':sum(r['triangles'] for r in reports),'plate_count':len(plates),'plates':[{'file':r['file'],'status':r['status'],'bounds_mm':r['build_bounds_mm'],'minimum_xy_gap_mm':r['minimum_xy_bbox_gap_mm']} for r in readbacks]}),flush=True)
    if result['status']!='PASS':raise SystemExit(1)

if __name__=='__main__':main()
