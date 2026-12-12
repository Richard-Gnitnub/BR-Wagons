#!/usr/bin/env python3
"""Aggregate actual slices and plot critical feature layers from cached G-code."""
import json,hashlib,sys
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(Path(__file__).parent))
from slice_vga import preview_layers

def main():
 manifest=json.loads((ROOT/'parts_manifest.json').read_text());root=ROOT/'validation/slicing'
 rows=[]
 for r in manifest['parts']+manifest['fit_coupons']:
  folder=root/r['name'];s=json.loads((folder/'slice_report.json').read_text())
  exact=s['input']['sha256']==r['print_sha256']==hashlib.sha256((ROOT/r['print_stl']).read_bytes()).hexdigest()
  rows.append({'name':r['name'],'input_sha256':s['input']['sha256'],'matches_delivered_stl':exact,'status':s['status'],
   'bounded_checks_passed':s.get('bounded_slice_checks_passed',False),'actionable_messages':s.get('actionable_slicer_messages',[]),
   'model_layers':s['gcode']['model_layers_with_extrusion'],'report':str((folder/'slice_report.json').relative_to(root)),
   'preview':str((folder/'layer_previews.png').relative_to(root))})
 summary={'scope':'Actual PrusaSlicer2.9.2 CLI with custom X1C256mm envelope/PLA205C-bed60C/0.2mm nozzle/0.08mm layers/0.22mm nominal extrusion/70% nozzle-based minimum bead/0.005mm slice-closing radius/3 walls/15% infill/5mm brim/automatic supports on all surfaces. Not Bambu Studio machine-profile qualification or physical testing.',
  'selected_count':len(rows),'completed_count':len(rows),'all_bounded_checks_passed':all(r['bounded_checks_passed'] and r['matches_delivered_stl'] for r in rows),
  'actionable_message_count':sum(len(r['actionable_messages']) for r in rows),'parts':rows}
 (root/'slicing_summary.json').write_text(json.dumps(summary,indent=2))
 if not summary['all_bounded_checks_passed']:raise RuntimeError('Missing/failed/outdated actual slice')
 critical=[('Panel_Right_B',13.97,'Panel rib and internal foot'),('Fixed_Roof',5.76,'Roof key and cambered shell'),
  ('End_A',2.50,'End buffer mounting bore'),('suspension_AL',3.00,'Vertical bearing-seat cavity'),
  ('Buffer_A_L',9.04,'Buffer head layer; supports below'),('Fit_NEM_Socket',1.70,'Coupling socket cavity')]
 records=[]
 for name,z,title in critical:
  folder=root/name;s=json.loads((folder/'slice_report.json').read_text());gc=folder/'diagnostic.gcode'
  extra=[z]
  if name=='Panel_Right_B':extra +=[41.92,69.84]
  if name=='Fixed_Roof':extra +=[164.72]
  if name=='End_A':extra +=[35.52]
  if name=='suspension_AL':extra +=[4.80]
  s['layer_preview']=preview_layers(gc,folder,s,extra)
  (folder/'slice_report.json').write_text(json.dumps(s,indent=2))
  actual=min(s['gcode']['model_z_heights_mm'],key=lambda h:abs(h-z))
  records.append({'name':name,'requested_z_mm':z,'actual_z_mm':actual,'title':title,'cache':str((folder/f'layer_{actual:.2f}mm_paths.npz').relative_to(ROOT)),
   'input_sha256':s['input']['sha256'],'source_gcode_sha256':s['gcode']['sha256']})
 import matplotlib
 matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 from matplotlib.collections import LineCollection
 fig,axs=plt.subplots(3,2,figsize=(12,11))
 for ax,r in zip(axs.flat,records):
  a=np.load(ROOT/r['cache']);p=a['segments_xy_local'];roles=a['roles'];c=[]
  for role in roles:
   role=str(role).lower();c.append('#bc8a44' if 'support' in role else '#b8c1c6' if ('skirt' in role or 'brim' in role) else '#00646d' if 'external' in role else '#229da5' if 'perimeter' in role else '#627286')
  ax.add_collection(LineCollection(p,colors=c,linewidths=.7))
  lo=p.min(axis=(0,1));hi=p.max(axis=(0,1));pad=np.maximum((hi-lo)*.08,1.0)
  ax.set_xlim(lo[0]-pad[0],hi[0]+pad[0]);ax.set_ylim(lo[1]-pad[1],hi[1]+pad[1]);ax.set_aspect('equal',adjustable='box')
  crops={'Panel_Right_B':((26.5,33),(0,5)), 'Fixed_Roof':((-.5,7),(18,27)), 'End_A':((4.7,7.8),(2,11))}
  if r['name'] in crops:
   lim=crops[r['name']];ax.set_xlim(*lim[0]);ax.set_ylim(*lim[1]);r['plot_cropped_to_feature']=True
  ax.set_title(r['title']+'\n'+r['name']+f" | print Z{r['actual_z_mm']:.2f}mm",fontsize=10)
  ax.set_xlabel('X mm');ax.set_ylabel('Y mm');ax.grid(alpha=.16)
 fig.suptitle('VGA R02 — critical features in actual sliced layers',fontsize=16)
 fig.text(.5,.018,'Teal: model walls  •  Slate: infill  •  Ochre: supports  •  Grey: brim\nPrusaSlicer2.9.2,0.2mm nozzle,0.08mm layers. Toolpath centrelines; displayed line widths are illustrative.',ha='center',fontsize=10)
 fig.tight_layout(rect=[0,.055,1,.96],h_pad=2.2)
 out=ROOT/'previews/slicing_critical_features.png';fig.savefig(out,dpi=180);plt.close(fig)
 (root/'critical_layer_manifest.json').write_text(json.dumps({'source':'Actual G-code extrusion moves from unchanged delivered STL inputs','features':records,'image':str(out.relative_to(ROOT)),'visual_review':'Record separately after viewing this image.'},indent=2))
 print(json.dumps({'parts':len(rows),'all_current_slices_pass':summary['all_bounded_checks_passed'],'messages':summary['actionable_message_count'],'critical_plot':str(out)},indent=2))
if __name__=='__main__':main()
