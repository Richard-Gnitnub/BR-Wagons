#!/usr/bin/env python3
"""Build readable component provenance and parameter-role records from the release.

This script does not edit CAD. Evidence labels deliberately separate new OBA
geometry from construction methods learnt by inspecting accepted donor releases.
"""
import csv, json, re, hashlib, zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def category(i):
    if i.startswith('Coupon_'):return 'Fit coupons'
    if i.startswith('HW_'):return 'Bought hardware references'
    if i.startswith('Wire_'):return 'Formed wire references'
    if i.startswith('RG_Carrier'):return 'Removable bearing carriers'
    if i.startswith('RG_Suspension'):return 'Suspension and axleboxes'
    if i.startswith('RG_Buffer'):return 'Buffers'
    if i.startswith(('RG_NEM','RG_Coupling')):return 'Couplings'
    if i.startswith(('RG_','Air_Cock')):return 'Brake equipment'
    if i.startswith('Primary_'):return 'Primary chassis'
    if i.startswith(('Solebar','Headstock')):return 'Headstocks and solebars'
    if i.startswith('End_'):return 'Steel ends'
    if i.startswith(('Door_','Optional_Door')):return 'Dropside doors'
    if i.startswith('Post_'):return 'Intermediate stanchions'
    if i.startswith('Bolster_'):return 'Turnover bolsters'
    if i=='Interior_Deck':return 'Deck and floor fittings'
    return 'Small detail fittings'

def evidence(i):
    cat=category(i)
    if cat=='Primary chassis':return 'BR OB001C principal dimensions; concealed structure, ballast recess and servicing joints are new model engineering.'
    if cat=='Headstocks and solebars':return 'BR OB001C datums; selected 110678 photographs support square stops/bangers; exact channel/crossmember sections inferred.'
    if cat=='Steel ends':return 'BR OB001C height and inside length; Shildon preserved comparators support framing; local sections and inner details inferred.'
    if cat=='Dropside doors':return 'Dated 110678 photographs support five planks, equal nominal panels, two hinge straps, plain middle strip and asymmetrical stops; widths and relief inferred.'
    if cat=='Intermediate stanchions':return 'Shildon photographic construction; published between-stanchion dimension; exact sections and retention fittings inferred.'
    if cat in ('Turnover bolsters','Deck and floor fittings'):return 'Six turnover bolsters documented; transverse tipping timbers supported by Cambrian description. Stations, complete floor pattern and pivot geometry remain inferred.'
    if cat=='Suspension and axleboxes':return 'OB001C BR friction-link suspension; Bruninghaus family corroborated photographically. Four leaves, sections and circular approximation are not a recovered works drawing.'
    if cat=='Removable bearing carriers':return 'New OBA carrier geometry for nominal WPY54 cups and 26 mm pinpoints; donor removable-carrier method only; sample hardware and actual fit unmeasured.'
    if cat=='Buffers':return 'OB001C self-contained type,457 mm heads,1714 mm spacing,1050 mm height and520 mm projection; local shank/profile inferred.'
    if cat=='Couplings':return 'NEM362 aperture dimensions and Kadee20 published reach; new pivot, spacer and carrier interfaces. Physical coupling action NOT RUN.'
    if cat=='Brake equipment':return 'OB001C AIR DISC + HAND LEVER confirmed. Independent equipment positions, make/model, fine linkages and hidden pipe routes remain inferred.'
    if cat=='Bought hardware references':return 'Alan Gibson4013 and ScaleLinkWPY54 catalogue dimensions; wheel flange/tread/B2B and bearing-cone envelopes provisional. DO NOT PRINT.'
    if cat=='Formed wire references':return 'Native wire templates and later Shildon construction comparators. Fine positions and hidden main routing inferred. Bend and fit trials NOT RUN.'
    if cat=='Fit coupons':return 'New model interface gauges. Numbers are nominal millimetres; physical manufacture, dimensional retention and fit NOT RUN.'
    return 'Shildon construction comparators; local dimensions or unseen positions inferred. Static separate detail, not a tested mechanism.'

def main():
    manifest=json.loads((ROOT/'records/build_manifest.json').read_text())
    parts=manifest['parts'];reports=ROOT/'reports';reports.mkdir(exist_ok=True)
    rows=[]
    for r in parts:
        i=r['id'];classification='New';source='OBA R01 native construction'
        if i=='Optional_Door_L2_Loading':classification='Modified';source='OBA R01 Door_L2; native cut removes concealed locating tongues'
        elif i=='Coupon_Actual_Carrier_Frame':classification='Modified';source='OBA R01 Primary_Chassis; native section of actual frame'
        elif i=='Coupon_Actual_NEM_Pocket':classification='Reused unchanged';source='OBA R01 RG_NEM_A; same native linked definition'
        rel='Independent definition'
        if r.get('master'):rel='Instance/derivative of '+r['master']
        if r.get('reference'):rel+='; bought or formed reference, not a manufacturing part'
        rows.append([i,category(i),classification,source,rel,'No donor component geometry imported unchanged',
            'Native authoring/linked-definition and servicing methods adapted after seven actual donor-file inspections',
            evidence(i),r['process'],r['object_name'],bool(r.get('optional')),bool(r.get('coupon')),bool(r.get('reference')),
            'Digital results: see final independent verification; physical fit NOT RUN'])
    with (reports/'component_provenance_and_compatibility.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['Component_ID','Module','Classification','Geometry_source','Internal_relationship','External_donor_geometry',
            'Method_provenance','Prototype_and_compatibility_evidence','Proposed_process','Native_object','Optional_alternative','Fit_coupon','Reference_only','Acceptance_scope']);w.writerows(rows)
    # Spreadsheet aliases can be referenced by expressions or used only as
    # published comparison metadata. Inspect the actual saved XML, not names.
    with zipfile.ZipFile(ROOT/'BR_OBA_R01.FCStd') as z:
        xml=z.read('Document.xml').decode('utf8')
    inventory=[]
    for name,value,basis,meaning in manifest['parameters']:
        count=len(re.findall(r'Parameters\.'+re.escape(name)+r'\b',xml))
        derived=isinstance(value,str) and value.startswith('=')
        role='Derived geometry' if derived else 'Driving geometry/configuration' if count else 'Informational/comparison'
        if name=='Scale':role='Informational; not a global rescale control'
        if name=='Explode':role='Driving presentation only'
        inventory.append([name,value,role,count,basis,meaning])
    with (reports/'parameter_inventory_with_roles.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['Alias','Initial_value_or_expression','Role','Saved_XML_expression_references','Evidence','Meaning']);w.writerows(inventory)
    count={'all_component_records':len(parts),'normal_printable_instances':sum(not r.get('coupon') and not r.get('optional') and not r.get('reference') for r in parts),
        'optional_printable_instances':sum(bool(r.get('optional')) for r in parts),'fit_coupons':sum(bool(r.get('coupon')) for r in parts),
        'bought_and_wire_references':sum(bool(r.get('reference')) for r in parts),'parameter_rows':len(inventory),
        'by_process_normal':{p:sum(r['process']==p and not r.get('coupon') and not r.get('optional') and not r.get('reference') for r in parts) for p in ('resin','fdm')}}
    (ROOT/'records/release_inventory.json').write_text(json.dumps(count,indent=2)+'\n')
    (reports/'provenance_notes.txt').write_text('''BR OBA R01 — component provenance and compatibility\n\nAll external donor geometry classifications are NEW: no accepted donor wagon component is asserted to be an unchanged OBA component. The helper authoring method in source/native.py is reused from the inspected OTA Ex-VDA R01 donor. Carrier servicing, native links, fit gauges and verification methods informed the new geometry.\n\nWithin this OBA project, the optional loading door and actual frame coupon are MODIFIED native derivatives. The NEM coupon REUSES its exact operating cassette definition. Repeated doors, posts, buffers and bolsters use named masters or linked native definitions; the component register identifies those relationships.\n\nThe seven accepted donor packages were inspected read-only. Their full original hashes, native validity, sketch and recompute records are retained in records/donors. Existing Bass R02 is OCA-derived DC112006, not an OBA-derived Bass; its three steel doors cannot establish this four-door Shildon body. The shared20ft9in nominal wheelbase alone does not establish underframe compatibility.\n\nA future derivative must retain or revise each documented interface deliberately. Native validity does not prove historical fidelity. Exact unseen1988 equipment, suspension sections, floor/bolster geometry and bought hardware fits retain their recorded uncertainties.\n''')
    print(json.dumps(count))

if __name__=='__main__':main()
