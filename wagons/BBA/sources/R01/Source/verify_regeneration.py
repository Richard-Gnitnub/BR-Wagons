#!/usr/bin/env python3
"""Rebuild from an isolated source snapshot and compare actual native geometry.

Each native read and the rebuild uses a fresh process so OpenCascade memory does
not accumulate. Binary FCStd equality is not required: GUI metadata and save
stamps can differ. Definition geometry, dependency edges, expressions, sketch
constraints and source-linked placements are compared.
"""
import argparse, collections, hashlib, json, os, shutil, subprocess, sys, tempfile, time
from pathlib import Path
AUTHORING_MODULES={'build_bba.py','native.py','bba_parameters.py','bba_frame.py','bba_ends.py',
                   'bba_deck.py','bba_equipment.py','fbt6a.py','bogie_coupons.py'}


def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''):h.update(block)
    return h.hexdigest()


def atomic_json(path, value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    temporary=path.with_suffix(path.suffix+'.tmp')
    temporary.write_text(json.dumps(value,indent=2)+'\n');os.replace(temporary,path)


def snapshot(native, manifest, output):
    try:import FreeCAD as A
    except ImportError:
        sys.path.insert(0,'/usr/lib/freecad/lib');import FreeCAD as A
    native=Path(native);before_hash=sha(native)
    rows={};m=json.loads(Path(manifest).read_text())
    d=A.openDocument(str(native));d.recompute()
    for record in m:
        obj=d.getObject(record['object_name']);shape=obj.Shape;box=shape.optimalBoundingBox()
        rows[record['id']]={
          'volume':shape.Volume,'bbox':[box.XMin,box.YMin,box.ZMin,box.XMax,box.YMax,box.ZMax],
          'solids':len(shape.Solids),'faces':len(shape.Faces),'edges':len(shape.Edges),'type':obj.TypeId,
          'instances':[{'role':i['role'],'bogie_end':i.get('bogie_end'),
             'source':d.getObject(i['name']).LinkedObject.Name,
             'placement':list(d.getObject(i['name']).LinkPlacement.toMatrix().A)} for i in record['instances']]}
    object_graph={}
    for obj in d.Objects:
        node={'type':obj.TypeId,'label':obj.Label,
          'dependencies':sorted(x.Name for x in obj.OutList),
          'dependants':sorted(x.Name for x in obj.InList),
          'expressions':sorted([str(prop),str(expression)] for prop,expression in getattr(obj,'ExpressionEngine',[]))}
        if obj.TypeId=='App::Link':
            node['linked_source']=obj.LinkedObject.Name
            node['link_placement']=list(obj.LinkPlacement.toMatrix().A)
        elif 'Placement' in obj.PropertiesList:
            node['placement']=list(obj.Placement.toMatrix().A)
        if 'Group' in obj.PropertiesList:node['group_members']=[member.Name for member in obj.Group]
        if obj.TypeId=='Spreadsheet::Sheet':
            node['cells']={cell:{'contents':obj.getContents(cell),'alias':obj.getAlias(cell)}
                           for cell in sorted(obj.getNonEmptyCells())}
        object_graph[obj.Name]=node
    graph={'objects':len(d.Objects),
      'types':dict(collections.Counter(obj.TypeId for obj in d.Objects)),
      'sketches':{obj.Name:{'geometry_count':obj.GeometryCount,'constraints':obj.ConstraintCount,
             'fully_constrained':obj.FullyConstrained} for obj in d.Objects if obj.TypeId=='Sketcher::SketchObject'},
      'errors':[obj.Name for obj in d.Objects if 'Invalid' in obj.State or 'Error' in obj.State],
      'dependency_graph':object_graph}
    A.closeDocument(d.Name)
    result={'native_sha256':before_hash,'native_preserved':sha(native)==before_hash,
      'manifest_sha256':sha(manifest),'definitions':rows,'graph':graph,'runtime':list(A.Version())}
    atomic_json(output,result)
    print('NATIVE_REGENERATION_SNAPSHOT',str(native),len(rows),len(object_graph),flush=True)
    return result


def invoke_snapshot(script,native,manifest,output,log):
    with Path(log).open('w') as stream:
        subprocess.run([sys.executable,str(script),'--snapshot-native',str(native),
          '--snapshot-manifest',str(manifest),'--snapshot-output',str(output)],
          stdout=stream,stderr=subprocess.STDOUT,check=True)
    return json.loads(Path(output).read_text())


def compare_graphs(before,after):
    """Keep dependencies/expressions exact; allow declared save/reload rounding."""
    b=json.loads(json.dumps(before));a=json.loads(json.dumps(after));rows=[];failures=[]
    for name in sorted(set(b['dependency_graph'])|set(a['dependency_graph'])):
        bn=b['dependency_graph'].get(name,{});an=a['dependency_graph'].get(name,{})
        for key in ('placement','link_placement'):
            bv=bn.pop(key,None);av=an.pop(key,None)
            if bv==av:continue
            if bv is None or av is None or len(bv)!=16 or len(av)!=16:
                failures.append(name+'.'+key);continue
            translation=max(abs(bv[i]-av[i]) for i in (3,7,11))
            rotation=max(abs(bv[i]-av[i]) for i in range(16) if i not in (3,7,11))
            passed=translation<=1e-9 and rotation<=1e-12
            rows.append({'object':name,'property':key,'maximum_translation_difference_mm':translation,
              'maximum_other_matrix_difference':rotation,'status':'PASS' if passed else 'FAIL'})
            if not passed:failures.append(name+'.'+key)
    structural=b==a
    changed=sorted(name for name in set(b['dependency_graph'])|set(a['dependency_graph'])
      if b['dependency_graph'].get(name)!=a['dependency_graph'].get(name))
    return {'status':'PASS' if structural and not failures else 'FAIL',
      'exact_nonplacement_graph_equal':structural,'exact_raw_graph_equal':before==after,
      'translation_tolerance_mm':1e-9,'other_matrix_tolerance':1e-12,
      'rounding_differences':rows,'matrix_failures':failures,'changed_structural_nodes':changed,
      'method':'All types, labels, dependency edges, expressions, groups, spreadsheet contents/aliases and sketch counts/constraint states compare exactly. Placement matrices compare with 1e-9 mm translation and 1e-12 dimensionless tolerances to allow archive decimal save/reload rounding.'}


def compare_components(before,after):
    rows=[]
    for part_id,b in before['definitions'].items():
        a=after['definitions'].get(part_id)
        if a is None:
            rows.append({'id':part_id,'status':'FAIL','reason':'missing definition'});continue
        volume_delta=abs(a['volume']-b['volume'])
        bound_delta=max(abs(x-y) for x,y in zip(a['bbox'],b['bbox']))
        counts=all(a[key]==b[key] for key in ['solids','faces','edges','type'])
        links=a['instances']==b['instances']
        rows.append({'id':part_id,'volume_difference_mm3':volume_delta,
          'maximum_bound_difference_mm':bound_delta,'native_topology_counts_equal':counts,
          'linked_placements_equal':links,
          'status':'PASS' if volume_delta<.00001 and bound_delta<.00001 and counts and links else 'FAIL'})
    return rows


def run(root,work):
    root=Path(root).resolve();work=Path(work).resolve()
    if work.exists() and any(work.iterdir()):raise ValueError('Use a fresh empty private regeneration directory')
    work.mkdir(parents=True,exist_ok=True);start=time.time()
    master=root/'BR_BBA_R01.FCStd';original_hash=sha(master)
    source_hash={str(path.relative_to(root)):sha(path) for path in sorted((root/'source').glob('*.py'))}
    snapshot_dir=work/'source_snapshot';snapshot_dir.mkdir()
    for rel in source_hash:shutil.copy2(root/rel,snapshot_dir/Path(rel).name)
    snapshot_source_hash={str(Path('source')/p.name):sha(p) for p in sorted(snapshot_dir.glob('*.py'))}
    if source_hash!=snapshot_source_hash:raise ValueError('Source copy changed bytes')
    runner=snapshot_dir/'verify_regeneration.py'
    before=invoke_snapshot(runner,master,root/'records/component_manifest.json',work/'baseline_snapshot.json',work/'baseline_read.log')
    generated=work/'generated'
    with (work/'build.log').open('w') as stream:
        subprocess.run([sys.executable,str(snapshot_dir/'build_bba.py'),'--output',str(generated)],
          stdout=stream,stderr=subprocess.STDOUT,check=True)
    after=invoke_snapshot(runner,generated/'BR_BBA_R01.FCStd',generated/'records/component_manifest.json',
      work/'regenerated_snapshot.json',work/'regenerated_read.log')
    comparisons=compare_components(before,after)
    master_unchanged=sha(master)==original_hash and before['native_preserved']
    added_sources=sorted(str(path.relative_to(root)) for path in (root/'source').glob('*.py')
                         if str(path.relative_to(root)) not in source_hash)
    source_changes=sorted([rel for rel,digest in source_hash.items() if not (root/rel).exists() or sha(root/rel)!=digest]+added_sources)
    source_unchanged=not source_changes
    authoring_unchanged=not any(Path(rel).name in AUTHORING_MODULES for rel in source_changes)
    graph_result=compare_graphs(before['graph'],after['graph']);graph_equal=graph_result['status']=='PASS'
    success=(all(row['status']=='PASS' for row in comparisons) and graph_equal and master_unchanged
      and authoring_unchanged and set(before['definitions'])==set(after['definitions']) and after['native_preserved'])
    report={'status':'PASS' if success else 'FAIL','source_master_sha256':original_hash,
      'master_unchanged':master_unchanged,'generated_native_sha256':after['native_sha256'],
      'method':'Copy every delivered Python source file byte-for-byte into a fresh private directory. Fresh processes ordinarily recompute the delivered and regenerated native files. Compare every definition geometry/topology, all native dependency edges and expressions, sketch counts/constraints, groups and all source-linked presentation placements. No custom proxy or imported mesh construction is used.',
      'binary_hash_equality_required':False,'geometry_tolerance_mm':.00001,'volume_tolerance_mm3':.00001,
      'native_graph_equal':graph_equal,'native_graph':before['graph'],
      'changed_native_graph_nodes':graph_result['changed_structural_nodes'],'native_graph_comparison':graph_result,
      'source_script_hashes':source_hash,'comparison_source_sha256':sha(__file__),
      'isolated_source_snapshot_equal':source_hash==snapshot_source_hash,
      'source_scripts_unchanged_during_check':source_unchanged,
      'authoring_sources_unchanged_during_check':authoring_unchanged,
      'source_changes_during_check':source_changes,
      'source_snapshot_scope':'The full source list records the executed snapshot. All nine native-authoring modules must remain identical; independent export/report/replay utility edits are recorded separately and do not modify generated native geometry.',
      'baseline_snapshot_sha256':sha(work/'baseline_snapshot.json'),
      'regenerated_snapshot_sha256':sha(work/'regenerated_snapshot.json'),
      'runtime':before['runtime'],'components':comparisons,'seconds':time.time()-start}
    atomic_json(root/'records/regeneration_verification.json',report)
    print('REGENERATION',report['status'],flush=True)
    return report


def compare_existing(root,work):
    """Re-evaluate retained measured snapshots; do not claim another rebuild."""
    root=Path(root).resolve();work=Path(work).resolve();report_path=root/'records/regeneration_verification.json'
    report=json.loads(report_path.read_text());before_path=work/'baseline_snapshot.json';after_path=work/'regenerated_snapshot.json'
    if sha(before_path)!=report['baseline_snapshot_sha256'] or sha(after_path)!=report['regenerated_snapshot_sha256']:
        raise ValueError('Recorded native measurement snapshot changed')
    if sha(root/'BR_BBA_R01.FCStd')!=report['source_master_sha256'] or sha(work/'generated/BR_BBA_R01.FCStd')!=report['generated_native_sha256']:
        raise ValueError('A measured native file changed')
    if any(sha(work/'source_snapshot'/Path(rel).name)!=digest for rel,digest in report['source_script_hashes'].items()):
        raise ValueError('Executed source snapshot changed')
    if any(sha(root/'source'/name)!=report['source_script_hashes']['source/'+name] for name in AUTHORING_MODULES):
        raise ValueError('Delivered native-authoring source changed')
    previous=work/'strict_float_comparison.json'
    if not previous.exists():atomic_json(previous,report)
    before=json.loads(before_path.read_text());after=json.loads(after_path.read_text())
    components=compare_components(before,after);graph=compare_graphs(before['graph'],after['graph'])
    passed=(all(r['status']=='PASS' for r in components) and graph['status']=='PASS'
      and set(before['definitions'])==set(after['definitions']) and before['native_preserved'] and after['native_preserved'])
    report.update(status='PASS' if passed else 'FAIL',components=components,native_graph_equal=graph['status']=='PASS',
      native_graph_comparison=graph,changed_native_graph_nodes=graph['changed_structural_nodes'],
      comparison_source_sha256=sha(__file__),
      comparison_revision={'reason':'Initial exact construction-placement comparison rejected 4e-14 mm decimal save/reload rounding. Apply explicit numerical matrix tolerances while keeping all other graph fields exact.',
        'retained_initial_comparison_sha256':sha(previous),'fresh_build_repeated':False,
        'raw_measurement_snapshots_changed':False,'actual_native_files_unchanged':True})
    atomic_json(report_path,report);print('REGENERATION_RECOMPARISON',report['status'],flush=True)
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',default=str(Path(__file__).resolve().parents[1]))
    parser.add_argument('--work',default=None)
    parser.add_argument('--compare-existing',action='store_true',help='Re-evaluate hash-bound measurements from --work without rebuilding')
    parser.add_argument('--snapshot-native');parser.add_argument('--snapshot-manifest');parser.add_argument('--snapshot-output')
    args=parser.parse_args()
    if args.snapshot_native:
        if not args.snapshot_manifest or not args.snapshot_output:parser.error('Snapshot manifest and output are required')
        snapshot(args.snapshot_native,args.snapshot_manifest,args.snapshot_output);return
    if args.compare_existing:
        if not args.work:parser.error('--compare-existing requires --work')
        result=compare_existing(args.root,args.work)
    elif args.work:result=run(args.root,args.work)
    else:
        with tempfile.TemporaryDirectory(prefix='BBA_R01_regeneration_') as tmp:result=run(args.root,tmp)
    if result['status']!='PASS':raise SystemExit(2)


if __name__=='__main__':main()
