#!/usr/bin/env python3
"""Write the printed parts and bought-in items from the final export manifest."""
import csv,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 j=json.loads((ROOT/'parts_manifest.json').read_text());rows=[]
 for r in j['parts']+j['fit_coupons']:
  rows.append({'item':r['name'],'quantity':1,'type':'Printed assembly component' if r['assembly_part'] else 'Fit coupon',
   'specification':'OO1:76.2; model millimetres','file':r['print_stl'],'notes':r['print_note']})
 bought=[
 ('Wheelsets',2,'Alan Gibson4009 OO12mm plain disc;26mm x2mm pinpoint axle','Published nominal dimensions; catalogue identifies DMU plain-disc wheels. Check tread/flange profile and14.5mm back-to-back assumption. Prototype exact-scale tread12.073491mm;12mm is an explicit bought-part compromise.'),
 ('Brass pinpoint bearings',4,'Alan Gibson4M63F flangeless or physically measured equivalent','Outer dimensions unavailable. Nominal2.20mm diameter x2.60mm seat retained from source; print bore coupon and measure actual bearings before finalising.'),
 ('Operating OO couplings',2,'HornbyX9289 or chosen NEM-compatible coupling','NominalNEM362socket3.20x1.75mm,7.10mmlength,ceiling8.50mm ARL. Actual clip retention/head envelope/setback remain unproved; test coupon and travel.'),
 ('Optional metal hydraulic buffers',4,'LanarkshireBP08, source-design option','Replace four printed buffers rather than add them. Verify shank against2.20mm bore and8.136483mm installed projection.'),
 ('Cosmetic screw-coupling hooks',2,'LanarkshireCH07 or suitable equivalent','Source-design option. Central mounting provision2.20mm; actual hook shank needs measurement. Does not replace working OO coupling.'),
 ('End operating rods',4,'0.50 mm brass or piano wire; nominal visible straight length 23.51 mm','MetalDetails references: two rods per end at transverse centres +/-12.2 mm. Three 0.60 mm guides per rod, with relieved crossbar path. Cut stock slightly long and finish to the actual assembled fit; 0.05 mm nominal radial clearance needs a physical trial.'),
 ('End grab rails',4,'0.50 mm wire; nominal vertical span 10.8 mm, stand-off 1.2 mm','Two formed grabs per end. The reference uses square centreline bends; make practical wire bends and allow insertion legs. Nominal bores 0.60 mm. See guide/wire_details.csv; traced approximate placement is not vehicle-specific proof.'),
 ('Brake hose details',2,'Bought-in hose castings or formed wire','0.80mm mounting bore each end. Unverified fitting shank; photograph-specific hose routing still required.'),
 ('M1.6 screws',8,'M1.6x6mm starting length with matching nuts','Two through screws per removable suspension module. Verify screw engagement and wheel clearance physically; trim excess.'),
 ('M1.6 nuts',8,'Matching plain nuts','Access from upper deck before the body/ballast is fixed.'),
 ('M2 end-frame screws',4,'M2x6mm starting length with matching nuts','Two per end frame through tabs and deck; verify length and fit.'),
 ('M2 coupling pivot screws',2,'M2x12mm starting length with matching nuts','CAD stack is9.232mm from retainer bottom to deck top, before nut and thread projection. Retainer clamps to native pivot post. Keep drawbar free; verify actual washer/nut selection and trim excess.'),
 ('M2 ballast-cover screws',2,'M2x10mm starting length with matching nuts','Shared fasteners clamp lid, separate well and deck. Avoid ballast contact; check length before assembly.'),
 ('M2 nuts',8,'Matching plain nuts','Four end mounts, two coupling pivots and two ballast fasteners.'),
 ('Secured ballast',1,'Nominal clear well52x20x3mm','Choose mass after rolling/load tests. Retain under screwed lid and restrain loose pieces; insulate from screw paths.'),
 ('Adhesive and paint',1,'Material-compatible model adhesive and finish','Fixed closed panels seat on internal feet; roof remains removable until chosen final fixing. No working-door mechanism.')]
 for n,q,spec,note in bought:rows.append({'item':n,'quantity':q,'type':'Bought-in / consumable','specification':spec,'file':'','notes':note})
 with (ROOT/'guide/parts_list.csv').open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=['item','quantity','type','specification','file','notes']);w.writeheader();w.writerows(rows)
 print('Wrote',len(rows),'parts-list rows')
if __name__=='__main__':main()
