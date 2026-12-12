#!/usr/bin/env python3
"""Consolidate completed native trials after an interrupted validation process.

No uncompleted trial is accepted. Both source native hashes, baseline geometry,
completed/restored trial records and the fresh session's final gates must agree.
This script changes reports only; it never opens or saves the CAD document.
"""
import argparse
import hashlib
import json
from pathlib import Path

EXPECTED={
 'body_width','panel_wall','wheelbase','panel_split_negative',
 'detail_fastener_diameter','detail_end_channel_wall','detail_seal_roof_clearance',
 'detail_spring_seam','detail_link_span','detail_crossmember_web',
 'detail_brake_keeper_slot','detail_brake_pivot_height',
}


def read(path):return json.loads(Path(path).read_text())
def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1])
    args=parser.parse_args();root=args.root.resolve();folder=root/'validation/r02_sessions'
    initial_path=folder/'session_01_partial.json'
    checkpoint_path=folder/'session_01_nine_mutations.json'
    final_path=folder/'session_02_remaining_three.json'
    initial,checkpoint,final=[read(p) for p in [initial_path,checkpoint_path,final_path]]
    actual=digest(root/'CAD/VGA_Native_R02.FCStd')
    if not actual==initial['source_sha256']==final['source_sha256']:
        raise RuntimeError('Sessions did not inspect the same unchanged native file')
    if not initial['baseline']['pass'] or not initial['link_checks']['pass'] or not final['pass'] or not final['source_unchanged']:
        raise RuntimeError('One baseline, linked-view or final gate did not pass')
    a=initial['baseline']['components']; b=final['baseline']['components']
    if set(a)!=set(b):raise RuntimeError('Session component identities differ')
    bound=max(abs(x-y) for n in a for al,bl in zip(a[n]['bounds_mm'],b[n]['bounds_mm']) for x,y in zip(al,bl))
    volume=max(abs(a[n]['volume_mm3']-b[n]['volume_mm3']) for n in a)
    if bound>1e-5 or volume>.001:raise RuntimeError('Session baseline shapes differ')
    trials=checkpoint['experiments']+final['parameter_experiments']['experiments']
    names=[t['name'] for t in trials]
    if len(names)!=len(set(names)) or set(names)!=EXPECTED:
        raise RuntimeError('Completed trials are duplicated, missing or unexpected')
    if not all(t['pass'] and t['restoration_pass'] for t in trials):
        raise RuntimeError('An unpassed or unrestored trial cannot be consolidated')
    final['parameter_experiments']={
      'experiments':trials,'complete':True,'pass':True,
      'final_restore_difference':final['parameter_experiments']['final_restore_difference'],
      'execution_basis':'Twelve completed parameter families across two processes reading identical native bytes. The interrupted crossmember attempt is excluded; it was completed afresh in session02.',
    }
    final['validation_session_consolidation']={
      'method':'Checked exact native source hashes and independent baseline metrics, then concatenated only completed passing/restored trial records. Final coupling and save/reopen gates come from the completed fresh session.',
      'initial_session_completion':'Interrupted/lost subprocess after nine completed trials; no uncompleted result counted.',
      'initial_completed_trials':len(checkpoint['experiments']),
      'fresh_completed_trials':len(trials)-len(checkpoint['experiments']),
      'native_sha256':actual,'maximum_baseline_bounds_difference_mm':bound,
      'maximum_baseline_volume_difference_mm3':volume,
      'evidence_files':[{'file':str(p.relative_to(root)),'sha256':digest(p)} for p in [initial_path,checkpoint_path,final_path]],
      'pass':True,
    }
    final['completed_fresh_session_elapsed_seconds']=final.pop('elapsed_seconds',None)
    final['elapsed_seconds']=None
    final['timing_note']='No continuous-run duration claimed: the initial process was interrupted. The fresh completed remainder session duration is recorded separately.'
    out=root/'validation/independent_native_final.json'
    out.write_text(json.dumps(final,indent=2)+'\n')
    (root/'validation/native_mutations_progress.json').write_text(json.dumps({
      'experiments':trials,'complete':True,'pass':True,'execution_sessions':2,
      'note':'Only completed and restored trials accepted; interrupted attempt excluded. See r02_sessions.'
    },indent=2)+'\n')
    # Use the validator's own summary formatter in FreeCAD's Python runtime.
    from validate_native import concise_summary
    summary=concise_summary(final)
    summary['execution_sessions']=2
    summary['interrupted_attempt_excluded']=True
    out.with_name(out.stem+'_summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps({'pass':final['pass'],'families':len(trials),'source_sha256':actual,'baseline_bounds_difference_mm':bound,'baseline_volume_difference_mm3':volume},indent=2))


if __name__=='__main__':main()
