"""Render a compact verification report from the final recorded test results."""
from pathlib import Path
import hashlib
import json
from make_guide import CSS, page, table, read, esc, ROOT


def main():
    n=read('records/native_verification.json')
    e=read('records/independent_exports.json')
    m=read('records/build_manifest.json')
    x=read('records/mesh_self_intersection_check.json')
    pairs=read('records/mesh_pair_evidence_validation.json')
    g=read('records/gui_inspection.json')
    h=hashlib.sha256((ROOT/'VAA_R01.FCStd').read_bytes()).hexdigest()
    if n.get('requested_phase_completion') != 'COMPLETED' or n['status']!='PASS':
        raise RuntimeError('Complete final native acceptance before generating the release report')
    for r in (n,e,g):
        if r['master_sha256']!=h:raise RuntimeError('Verification does not identify the current master')
    if e['status']!='PASS' or x['status']!='PASS':raise RuntimeError('Resolve export checks first')
    pages=[]
    pages.append(page('Verification report',
      '<p class="lead">VAA 200116 • R01 • FreeCAD 1.0.0 / OpenCascade 7.8.1</p>'
      +'<p><b>Result: PASS for the recorded digital checks.</b> Prototype uncertainties and physical manufacturing checks remain separate. The native master and donor files were preserved through verification; test edits were made in working copies.</p>'
      +table(['Final native measurement','Measured / mm','Method'],[(r['name'],f"{r['measured_mm']:.6f}",r['method']) for r in n['details']['principal_datums']],'reuse')
      +'<p class="small">Numerical comparison tolerance 0.00001 mm is a CAD regression criterion. It does not represent prototype-source certainty or manufacturing accuracy. Prototype dimensions are taken from BR VA001D, with the nominal wheel substitution stated above.</p>'
      +table(['Saved-document check','Result'],[
        ['Full native suite',f"{len(n['checks'])} recorded checks PASS; no failed or unperformed check hidden inside this count."],
        ['Component definitions','35 valid connected single solids: 27 assembly parts, five coupons and three bought-metal references.'],
        ['Native independence','Stock features/sketches/expressions. No custom Python proxies or builder imported by the verifier.'],
        ['Recompute / reopen','Saved document forcibly recomputed, measured, saved, closed and reopened; geometry returned consistently.'],
        ['Linked arrangements','60 App::Links reference 30 source definitions. Assembled and exploded shapes follow each tested change.'],
        ['GUI inspection',g['method']]
      ],'two')
      +'<p class="small">Full native evidence: records/native_verification.json. Actual GUI evidence: records/gui_inspection.json. GUI inspection covered assembled/exploded views; numerical parameter checks were headless.</p>'))

    edits=[]
    for r in n['details']['parameter_edits']:
        measures='; '.join(f"{v['measurement']}: {v['before']:.3f} → {v['after']:.3f} mm" for v in r['measured_changes'])
        if not measures:measures='Physical component dimensions/volumes unchanged; linked offsets follow the 1.25 multiplier.'
        edits.append([r['parameter'],esc(r['old_cell'].lstrip('='))+' → '+str(r['new_value'])+' '+r['new_unit'],measures])
    pages.append(page('Edits, interfaces and servicing',
      '<p>Each trial changed a cell in the working document, recomputed and measured its result, restored the old cell in that same edited document, confirmed the baseline geometry returned, then saved, closed and reopened it. The master was not rebuilt to conceal a failed restoration.</p>'
      +table(['Control','Trial','Measured response'],edits,'reuse')
      +table(['Interface / access check','Result and scope'],[
        ['Body / roof','No unintended native overlap; 0.15 mm location clearance. Continuous upward roof removal checked.'],
        ['Ventilator location','Two 0.8 mm pegs in 1.1 mm pockets; 0.15 mm radial clearance. 0.65 mm pocket depth, 0.57 mm insertion, 0.08 mm tip gap. Outward removal checked.'],
        ['Wall spot checks','Body 0.9 mm; well backing 0.48 mm; roof radial 0.8 mm. Targeted regions only, not a global minimum-thickness analysis.'],
        ['Suspension and air line','Initial collisions resolved: four suspension/solebar gaps and two air/crossbeam gaps are 0.15 mm. Brake-pack pads connected by local uprights.'],
        ['Wheelsets and carriers','Nominal wheel/axle/flange envelopes checked. Wheelset plus carrier pair can move continuously down after the cosmetic brake pack is removed.'],
        ['Screws and tools','Nominal heads, shafts, captive nuts, engagement and screwdriver paths checked. Four body screws plus four carrier screws; no hardware physically measured.'],
        ['Coupling / air references','Static nominal envelopes only. Exact working coupling product, rear retention and swing/running clearance remain OPEN.'],
        ['All physical-part pairs','Native interference checks passed for the stated assembly. Intentional contacts and tested service exclusions are recorded.']
      ],'two')
      +'<p class="small">See native_verification.json, fastener_provision.json and assembly_servicing_record.json. Nominal M1.6 × 4 body screws project approximately 0.30 mm beyond the catalogue nut and 0.95 mm below the floor; carrier screw engagement is 2.50 mm. Actual hardware and cured clearances remain unproved.</p>'))

    stls=e['stls'];mx=max(r['relative_volume_error'] for r in stls);mb=max(r['max_bbox_error_mm'] for r in stls)
    pages.append(page('Export readback and unresolved work',
      table(['Actual exported file test','Result'],[
        ['32 printable STL files','PASS: one closed component each; no non-manifold, corrupt or inconsistent-orientation facets; triangle counts, bounds and centred signed volumes compared with native geometry.'],
        ['STL/native comparison',f"Largest relative volume difference {mx*100:.5f}%; largest bounding-box difference {mb:.6f} mm. Volume acceptance 0.5%; bounds within assigned linear target +0.00002 mm."],
        ['STEP assembly',f"PASS: {e['step']['solids']} valid solids after independent Part readback. Per-solid volumes and full assembly bounds match within declared numerical tolerances."],
        ['Three 3MF layouts','PASS: native Mesh readback, component/facet counts, volume and bed bounds. Geometry-only files; no machine/material profile or supports.'],
        ['Raw intersection detector','20 files passed; 12 files returned warnings. Original results retained. No automatic mesh repair applied.'],
        ['Warning diagnosis',f"All {pairs['total_unique_classified_pairs']:,} unique pairs ({pairs['total_raw_api_records']:,} raw records) were exactly disjoint; no crossing, overlap or non-adjacent contact. Eight classifier controls passed; all STL hashes unchanged."],
        ['Intersection-check scope','FreeCAD candidate enumeration followed by exact integer/Fraction classification of every returned warning pair. No independent completeness proof of the broad-phase algorithm.'],
        ['Tessellation','Display 0.01% /5°. Export 0.01 mm absolute /5°, finer roof, ventilators and buffers0.005 mm /2°, Relative=False. Actual maximum surface deviation not independently measured.']
      ],'two')
      +'<h2>NOT RUN</h2><p>PreForm or Bambu slicing; layer inspection; support approval; physical printing; washing and curing; cured fit; bearing fit; bench assembly; track and running trials. Nominal pixel/nozzle/layer data do not establish minimum printable features.</p>'
      +'<h2>Consequential prototype uncertainty</h2><p>The accessible selected photograph is only 150 × 83 pixels. Vent dimensions have broad estimates; projection, mouth/backing, attachment, reverse condition, detailed door gear/fixings, axlebox form and concealed brake routing remain inferred or incomplete. Original 1/267 and F-S-552/F-S-489 detail were not recovered. Unreadable number-panel and maintenance lettering are omitted.</p>'
      +'<p class="small"><b>Current native SHA-256:</b><br><code>'+h+'</code><br>Independent reports, raw warnings and complete pair evidence are retained in records/. Full file checksums are in SHA256SUMS.txt.</p>'))
    target=ROOT/'reports/VAA_R01_Verification_Report.html'
    target.write_text('<!doctype html><html lang="en-GB"><head><meta charset="utf-8"><title>VAA R01 verification</title><style>'+CSS+'</style></head><body>'+''.join(pages)+'</body></html>')
    from weasyprint import HTML
    HTML(filename=str(target)).write_pdf(str(target.with_suffix('.pdf')))
    print(target)


if __name__=='__main__':main()
