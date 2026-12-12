"""Create the component, parameter and feature inventories from delivered inputs."""
import csv,json,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def write(name,rows):
    with (ROOT/'records'/name).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def main():
    m=json.loads((ROOT/'records/build_manifest.json').read_text())
    def evidence(p):
        k=p['id']
        if k.startswith(('01_','03_')):return 'P01 photographed side; D01/D02 dimensions; P04 family end construction. Reverse/hidden condition inferred.'
        if k.startswith('02_'):return 'D01/D02 envelope; P01/P04 roof appearance. Circular section and seam spacing inferred.'
        if k.startswith(('05_','06_','08_')):return 'D02 long underframe envelope; P01 ferry eyes; P04 truss. New hidden construction and joints.'
        if k.startswith('10_'):return 'D01 roller designation and P04 original leaf/link family. B787148 individual suspension partly hidden.'
        if k.startswith('14_'):return 'New removable carrier around nominal 26mm axle and provisional bearing seats; dimensional donor compatibility not established.'
        if k.startswith('24_'):return 'D02 610x356mm oval and620mm projection. Stock/collar dimensions and25mm spherical radius inferred.'
        if k.startswith(('18_','20_','21_','22_')):return 'D01/E468/VJ002A dual working brake design; P04 family appearance. Exact target layout and sizes inferred.'
        if p.get('coupon'):return 'New manufacturing trials derived from this model or explicit trial bore/relief dimensions.'
        return 'New bought-metal/wire reference envelope. Hardware and exact routes remain provisional.'
    rows=[]
    for p in m['parts']+m['references']:
        box=p['bbox'];dims=[box[i+3]-box[i] for i in range(3)]
        rows.append({'component':p['id'],'native_object':p['object_name'],'role':'coupon' if p.get('coupon') else 'bought_reference' if p['id'].startswith('REF_') else 'model_part','provenance':'new','process':p['process'],'description':p['description'],'evidence_source':evidence(p),'compatibility_decision':'No unchanged donor geometry approved. Ferry geometry created independently.','method_source':'VBB R02 / VBA R01 native construction, linked arrangement and verification methods','size_X_mm':round(dims[0],6),'size_Y_mm':round(dims[1],6),'size_Z_mm':round(dims[2],6),'native_volume_mm3':round(p['volume_mm3'],6),'hardware_or_physical_status':'NOT RUN','reason':p.get('basis','New reference geometry; supplied bought part still required.')})
    write('component_provenance.csv',rows)
    records=[]
    for i,(name,value,status,meaning) in enumerate(m['rows'],2):
        role='informational' if name in ('Scale','InsideLengthPrototype','WireDiameter') else 'verification envelope' if name=='OverallWidth' else 'presentation only' if name=='Explode' else 'paint only' if name=='RailfreightBandBottom' else 'derived geometry' if isinstance(value,str) and value.startswith('=') else 'driving geometry / interface'
        if name=='WireDiameter':meaning+=' Informational stock size; individual formed-wire reference cylinders use explicit0.25/0.35mm dimensions in their native features, not this alias.'
        records.append({'parameter':name,'spreadsheet_cell':'B'+str(i),'delivered_value_or_expression':value,'units':'dimensionless' if name in ('Scale','Explode') else 'mm','role':role,'evidence':status,'meaning_and_edit_scope':meaning})
    write('parameter_inventory.csv',records)
    features=[
      ('Side L','Panels, posts and diagonal braces','P01','Observed arrangement with photo-derived spacing; section sizes inferred','01_BodyShell','views/side_l.png','No commercial geometry used.'),
      ('Side L','Four closed X-stiffened vent covers and operating forks','P01','Four covers and mechanisms observed; width/height and wire sizes inferred','01_BodyShell; REF_Handles_L','views/door_detail.png','Wire references remain separate from resin exports.'),
      ('Side L','Single sliding door, track, stops and latch','P01; D02','54.002625mm later-sheet opening; leaf overlap and supported fittings inferred','03_Door_L; 01_BodyShell','views/door_detail.png','Doors modelled closed; no operational sliding claim. Lower-guide detail incompletely resolved.'),
      ('Side L','Railfreight, arrow, B787148 and VJX markings','P01','Readable observed wording only; placement traced; typeface an outlined approximation','Observed-side SVG and PNG','views/side_l.png','No literal Speedlink lettering or unproved UIC number. Some tiny stencils unreadable and omitted.'),
      ('Side L','Red/grey division; yellow eyes; light metal grip','P01','BoundaryZ35.665±.6; lug centresZ12.9±.7; colours interpreted from dated photograph','paint and livery references','views/assembled.png','No calibrated colour standard or mirrored weathering.'),
      ('Side R','Body, door, vents and structural fittings','D01/D02; P04 family construction','Structural arrangement inferred; no date-matched reverse photograph obtained','01_BodyShell;03_Door_R;REF_Handles_R','views/side_r.png','Reverse lettering omitted; no claim of observed symmetry or identical weathering.'),
      ('End A','Plywood panel, four posts, horizontal rails','D01/D02;P04','Family construction; selected-wagon end mostly unseen','01_BodyShell','views/end_a.png','Exact fastener count and repair patches unproved.'),
      ('End B','Plywood panel, four posts, horizontal rails','D01/D02;P04','Family construction; selected-wagon opposite end unseen','01_BodyShell','views/end_b.png','No invented end numbers or unseen weathering.'),
      ('Ends A/B','Steps, handholds and lamp-bracket bases','P04 family; design inference','Opposite-hand arrangement modelled as family inference','08_Headstock_A/B;REF_EndFittings_A/B','views/end_a.png;views/end_b.png','Bracket tabs/cocks not fully resolved; metal handholds preferable.'),
      ('Roof','Curvature, eaves and transverse seams','D01/D02;P01/P04','Height published; chord/rise circular approximation; seam count/spacing inference','02_Roof','views/roof.png;views/roof_interface.png','Native analytic cylinders; no independent published radius.'),
      ('Underframe','Solebars, long truss and crossmembers','D02;P04;P01 lugs','Long ferry geometry new; solebar2.0±.7 photograph inference','05_StructuralFloor;06_Solebar_L/R','views/underframe.png','Six hidden floor crossmembers and ballast pocket are manufacturing design.'),
      ('Underframe','Eight ferry securing eyes','P01 observed four;P04 family','Observed-side trace; reverse locations inferred','06_Solebar_L/R','views/side_l.png','Only observed-side yellow asserted; eye bores remain open.'),
      ('Underframe','Leaf suspension, double-link form, roller axleboxes','D01;P04','Family evidence; original-form retention on target provisional','10_Suspension_AL/AR/BL/BR','views/suspension_detail.png','No evidence found applying Bruninghaus to B787148 by28June1986.'),
      ('Underframe','Wheels, bearings and axle seats','D01;nominal bought envelope','1000mm original wheel;13.1mm bought-wheel candidate,26mm axle','14_Bearing_AL/AR/BL/BR;REF_Wheelset_A/B','views/bearing_interface.png','Exact wheel profile, brass bearing cones and axle endplay unconfirmed.'),
      ('Ends A/B','Self-contained oval buffers and screw couplings','D01/D02','Published spacing,axis,projection,oval; rest inferred','24_Buffer_AL/AR/BL/BR;REF_Coupling_A/B','views/end_detail.png','Buffer face25mm spherical radius inferred. Coupling envelopes omit final bought keeper geometry.'),
      ('Underframe','Tread shoes and handbrake levers','D01/D02;P04','Working design supported; cosmetic linkage dimensions inferred','18_TreadBrakes_A/B;22_Handbrake_L/R','views/underframe.png','No working model brakes or complete rigging claim.'),
      ('Underframe','Air cylinder, reservoir, distributor; vacuum cylinder','D02/E468','Both are active brake systems by design; hidden individual arrangement inferred','20_AirBrakePack;21_VacuumBrakePack','views/underframe.png','Neither actual1986 serviceability nor exact detailed GA was established.'),
      ('Underframe/ends','Pipes and separate air/vacuum hoses','D01/D02;P04','Metal/flexible reference routing inferred','REF_AirPipe;REF_VacuumPipe;REF_EndFittings_A/B','views/underframe.png','No unproved through-pipe-only interpretation; valves/branches and cocks unresolved.'),
      ('All faces','Supported fasteners, welds and label holders','P01/P04','Visible fixings represented at printable sizes; exact count/type not established','01_BodyShell;03_Door_L/R;90_DetailCoupon','views/door_detail.png','No invented global weld pattern. Thin features need physical trials.'),
      ('Hidden interfaces','Roof magnets, nut traps, carrier screws, brake-pack screws','Manufacturing choices','New service/painting interfaces, not prototype geometry','01/02/05/14/20/21 components','views/roof_interface.png;views/bearing_interface.png','0.15mm per-side/radial fit trial; actual hardware fit NOT RUN.')
    ]
    rows=[dict(zip(['surface','feature','source','evidence_status','model_component','comparison_view','limitation'],r)) for r in features]
    write('feature_inventory.csv',rows)
    print('INVENTORIES',len(m['parts'])+len(m['references']),len(records),len(rows))
if __name__=='__main__':main()
