"""Create the BBA manufacturing schedule from its actual component manifest.

Run with the same Python environment as FreeCAD, after build_bba.py. The recipe
data describe this R01 engineering candidate; they are not validated printer
settings. No native file, donor, source geometry or component manifest is edited.
"""
from pathlib import Path
from types import SimpleNamespace
import csv,json,hashlib,collections,math
from export_bba import orientation_steps

ROOT=Path(__file__).resolve().parents[1]
RESIN='Formlabs Alpha Model Resin V1 candidate; 50 micrometre layer trial; installed resin/tank and ownership not confirmed'
FDM='Unfilled PETG engineering candidate; brand, grade, lot, drying and installed filament not confirmed'
RESIN_FINISH='Wash and cure using the selected material maker instructions; remove supports from concealed faces; clear holes without rounding visible sections; physical trial NOT RUN'
FDM_FINISH='Deburr and measure after cooling; finish mating holes from coupon results; do not apply a global scale correction; physical trial NOT RUN'
BLACK='Provisional dark Railfreight-style finish; mask interfaces; exact 1987-89 colour and boundary not accepted'
NATIVE='[M1] source/native.py and the component source module; records/parameter_inventory.csv'
HOLDALL='Norsk Hydro Holdall R01; source/native.py, holdall_chassis.py and holdall_bogies.py; master SHA256 350ef7f0fffc349b20aaf91acf3b35a79f5fbda2b84e20a2a58ead6c7784d474'
VBA='VBA R01; source/vba_chassis.py; master SHA256 36488bac283ceacd5d988916b6e699c667cdf2bb8650aef1bcd82364e145686a'

SOURCES=[
 ('M1','BR BBA R01 native definitions and live parameters','Project engineering; 27 November 2026','source/bba_parameters.py; source/bba_frame.py; source/bba_deck.py; source/bba_ends.py; source/bba_equipment.py; source/fbt6a.py; source/bogie_coupons.py','Project-generated construction, dimensions and provisional fits; no historical authority for model adjustments'),
 ('M2','British Rail BB001B Issue 2','British Rail; issue date not recovered','http://www.barrowmoremrg.co.uk/BRBDocuments/Book320Part1Issue.pdf','PDF page 71 actually examined by project researcher; lot 3959 included; principal dimensions and air-disc/hand-screw system. Works GA F-S-7452/F-S-7465 not obtained'),
 ('M3','BBA Bogie steel wagon BB001B drawing','Colin Craig; 1999','http://www.barrowmoremrg.co.uk/Colin_Craig/Bxx/BBA_Bogie_steel_wagon_BB001B.pdf','Actually examined; model drawing supports approximate detail reconstruction, not measured steel gauges'),
 ('M4','Dapol 4A-003-002 wheelsets','Dapol; examined 27 November 2026','https://www.dapol.co.uk/products/4a-003-002-wagon-3-hole-disc-12-5mm-wheels-pack-20-wheels-on-10-axles','Maker: 12.5 mm tread, 26 mm over pinpoints, 14.4 +/-0.1 mm back-to-back, pack of ten axles; other profile dimensions unconfirmed'),
 ('M5','MU23 top-hat pinpoint bearings','3SMR; examined 27 November 2026','https://www.3smr.co.uk/wheelstock.html','Supplier: 2 mm body, 3 mm flange/rim, 2.5 mm stated length, pack of forty. Cup depth, flange thickness and tolerances not specified'),
 ('M6','Receptacle for replaceable coupling heads, NEM 362','MOROP; English edition 2004','https://www.morop.org/images/NEM_register/NEM_E/nem362_en_2004.pdf','Actual sheet examined; HO nominal dimensions and top-of-socket rail datum. Model adds separate manufacturing allowance'),
 ('M7','Largest part on a Formlabs printer','Formlabs; examined 27 November 2026','https://formlabs.com/uk/support/What-is-the-largest-part-I-can-print-on-a-Formlabs-printer/','Form Studio 1 nominal envelope 200 x 125 x 235 mm. Does not confirm ownership or installed material'),
 ('M8','Resin tank types, Form Studio 1','Formlabs; examined 27 November 2026','https://formlabs.com/eu/support/resin-tank-types-form-studio-1/','Standard tank supports Alpha resin family; Pro tank required for supported Tough and Open Material Mode combinations. Check exact current selected resin/tank workflow'),
 ('M9','X1 Carbon technical specifications','Bambu Lab; examined by project bogie researcher','https://public-cdn.bambulab.com/store/bambulab-X1-carbon-tech-specs.pdf?v=20250715085516','Nominal 256 mm cube. Generic included/optional nozzle statements do not establish the user installed nozzle or material'),
 ('M10','WOSS 612/10 Issue 2','British Rail; October 1988','https://preserved.railcar.co.uk/documentation/woss/woss-612-10-2.pdf','Printed page 37 / PDF page 40 actually examined: BBA wheel sizes 953 mm new, 883 after overhaul, 874 scrap; not selected-wagon wear'),
 ('M11','Donor audit and preservation record','BR BBA R01 project; 27 November 2026','records/provenance/COMPATIBILITY_REVIEW.md; records/provenance/donor_preservation.json','Actual five native masters inspected; twelve retrieved donor inputs preserved; geometry compatibility not established'),
 ('M12','Dated identity and lettering evidence','BR BBA R01 project; 27 November 2026','records/prototype_identity.json; references/source_register.csv; docs/Prototype_and_Evidence.txt','910570 identified in 1980; no accepted individual 1987-89 condition. The model finish and marking placement remain provisional'),
 ('M13','Kadee number 17 NEM 362 short coupler','Kadee; examined 27 November 2026','https://kadee.com/17-ho-scale-nem-362-european-style-couplers-short-7-11mm-280-inch-932','Fit-trial candidate only: 7.11 mm pulling face to dovetail shoulder, 9.9 mm stated centreline. Product-page unit conflicts are not adopted; use current maker instructions and actual gauge'),
]


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def write_csv(path,rows):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)


def recipe(c,parameters=None):
    n=c['id'];process=c['process'].upper()
    if process=='METAL':process='BOUGHT'
    r=dict(process=process,material=RESIN if process=='RESIN' else FDM if process=='FDM' else 'Bought/formed material; see item-specific specification',
           supports='Candidate only: place support contacts on concealed attachment faces; inspect all islands in the actual slicer; no supports supplied',
           minimum_wall_or_actual_section_mm='',reinforcement='Separate native component; preserve its designed contact faces',
           interface_allowances='',finishing=RESIN_FINISH if process=='RESIN' else FDM_FINISH if process=='FDM' else 'Measure and deburr bought/formed stock before assembly',
           painting=BLACK,serviceability='Separate replaceable detail; keep surrounding screw access clear',source_module='',source_citations='[M1]; [M12]',
           method_source=HOLDALL,method_adaptation='Native primitive, sketch, Boolean and link authoring methods adapted; dimensions and geometry newly reconstructed',
           compatibility_justification='No inspected donor component matches the BBA equipment, dimensions and dated configuration',
           internal_definition_note='New R01 definition; physical quantity is listed separately from presentation instances')
    if process=='FDM':r['supports']='Candidate orientation from exporter; support only necessary concealed overhangs; keep functional bores/contact faces free; slice and physical print NOT RUN'
    if c.get('reference'):
        r.update(supports='NOT APPLICABLE - bought/formed reference, excluded from printable layouts',reinforcement='Bought metal or flexible stock provides function; CAD is a reference envelope')
    def put(**kw):r.update(kw)
    if n=='UF01_Open_Structural_Core':
        put(source_module='source/bba_frame.py',minimum_wall_or_actual_section_mm='1.00 inner webs; 0.65 long flanges; 0.80 cross webs; 0.50 cross flanges; 198.90 mm nominal overall core length',
            reinforcement='Two continuous I-sections, seven transverse members, end bridges and bogie support structures; one piece, no chassis seam',
            interface_allowances='Hidden tongue seats: 0.15 PER SIDE where two-sided; one-sided reliefs explicitly follow source. Bogie B anti-roll stop: 0.25 TOTAL vertical gap. Core top to metal mesh: about 0.00735 nominal vertical gap, tolerance-sensitive',
            supports='Invert X 180 degrees; planar CoreTop faces bed. Keep pivot pilots, wire routes and locating tongues free. Brim/support choice requires slicer review',
            serviceability='Carries frame loads and replaceable bogie bushes; retain underside screw access; check straightness before adding resin',
            source_citations='[M1]; [M2]; [M3]; [M11]')
    elif n.startswith('UF02_Solebar_'):
        put(source_module='source/bba_frame.py',minimum_wall_or_actual_section_mm='0.65 web; 0.35 supported flanges; 0.40 stiffeners; each half 99.925 mm nominal long',
            reinforcement='Hidden FDM tongue supports at three stations per half; continuous one-piece core prevents dependence on central resin seam',
            interface_allowances='Central longitudinal seam 0.15 TOTAL; hidden locating allowance 0.15 PER SIDE on specified faces, all provisional',
            supports='Outer web faces away from supports; +/-90 then +/-25 degrees about X as recorded. Support inner flange/stiffener faces and lower concealed edge',
            finishing='After bonding straight and stable, fill the visible central fascia seam with a compatible modelling filler and dress carefully to preserve the fishbelly profile. Mask locating joints and stake/socket interfaces. Resin/filler/adhesive compatibility and shrinkage remain physically unverified',
            serviceability='Bond at hidden tongues after dry fit; individual half can be replaced with controlled debonding',source_citations='[M1]; [M2]; [M3]; [M11]')
    elif n.startswith('UF03_Headstock_'):
        raw_depth=(parameters or {}).get('HeadstockDepth')
        depth_text=f'{float(raw_depth.split()[0]):.6f} actual baseline headstock depth from the parameter inventory' if raw_depth else 'headstock depth NOT RUN - parameter inventory required'
        put(source_module='source/bba_frame.py',minimum_wall_or_actual_section_mm='1.20 main web; 1.20 end-frame shelf; '+depth_text,
            reinforcement='Twin shelf supports and two core-tongue sockets; headstock supports separate end frame and coupling hanger. Concealed lower corner reliefs clear the sloping solebar flanges',
            interface_allowances='End tabs 1.50 x 3.00 in 1.80 x 3.30 sockets: 0.15 PER SIDE. Buffer spigot 1.80 in 2.10 bore: 0.30 TOTAL diametral / 0.15 radial. Lower flange relief: 0.15 PER SIDE laterally and 0.15 TOTAL vertical gap above the highest flange point within the headstock; all provisional',
            serviceability='Independent A/B parts; retain drawhook relief and screw access beneath coupling hanger',source_citations='[M1]; [M2]; [M3]')
    elif n.startswith('UF04_Pivot_Bush_'):
        put(source_module='source/bba_frame.py',minimum_wall_or_actual_section_mm='3.00 shoulder diameter; 1.90 screw bore; 0.55 nominal radial shoulder wall; 0.50 collar thickness',
            interface_allowances='3.00 shoulder in 3.20 bolster bore: 0.20 TOTAL diametral / 0.10 radial. Retained axial freedom 0.15 TOTAL. 1.90 bore over M1.6: 0.30 TOTAL diametral',
            supports='Keep shoulder axis vertical; print collar/contact faces clean; finish round shoulder from measured coupon only',
            painting='Leave shoulder, bore and contact faces unpainted; conceal exposed body in dark finish as required',
            serviceability='Remove central screw/washer to replace bush; shoulder end at rail Z 11.45 mm prevents bogie clamping',source_citations='[M1]; [M11]')
    elif n.startswith('Deck_Comb_'):
        put(source_module='source/bba_deck.py',minimum_wall_or_actual_section_mm='0.30 cap/web/feet; 1.40 top cap width; 1.20 rib height; 0.60 perforations; two 0.65 x 0.45 edge stringers',
            reinforcement='Connected 12/12/12/11-rib combs share one native perforated rib master; edge stringers carry handling loads',
            interface_allowances='Resin seam 0.15 TOTAL axial; metal sheet 0.15 PER SIDE to stringers; no allowance at intended rail seat contact',
            supports='X +25 degrees; support stringer undersides and supported rib-foot edges; avoid cap faces and perforations',
            painting='Thin provisional dark/weathered deck finish before installation; preserve every hole and open mesh; no exact colour accepted',
            serviceability='Fit four separate modules after frame/piping trials; local adhesive contacts allow controlled replacement',source_citations='[M1]; [M2]; [M3]')
    elif n.startswith('REF_Deck_Mesh_'):
        put(source_module='source/bba_deck.py',material='Cut metal mesh; brass or nickel-silver stock not selected; alloy, pattern, pitch and gauge require confirmation',
            minimum_wall_or_actual_section_mm='46.700 x 30.420997 cut size each; 0.15 thickness and 0.12 strands are reference assumptions, not confirmed stock or resin recommendations',
            interface_allowances='0.15 PER SIDE transverse; 0.15 PER END cut setback, giving 0.30 TOTAL between sheets; metal insertion coupon adds 0.05/0.10/0.15 TOTAL height',
            painting='Thin metal-compatible primer/finish; retain open apertures and clean bonding patches',serviceability='Four replaceable cut sheets; seam positions differ from resin-comb splits',
            internal_definition_note='Four native linked placements of one new indicative lattice master; bought reference only',source_citations='[M1]; [M3]')
    elif n=='Coupon_Deck_Sections':
        put(source_module='source/bba_deck.py',minimum_wall_or_actual_section_mm='Actual 0.30 rib and 0.60 holes; witness walls 0.30/0.40/0.50; base 0.80',
            interface_allowances='NOT APPLICABLE - detail-strength/cleaning coupon, not a fitted joint',painting='Prime and paint a witness half to check loss of detail; preserve an unpainted comparison',
            serviceability='Test artefact; record material, orientation, cure, cleaning and breakage against pip code; not installed on wagon')
    elif n=='Coupon_Deck_Mesh_Fit':
        put(source_module='source/bba_deck.py',minimum_wall_or_actual_section_mm='2.40 base block; 2.30 wide channels; nominal channel heights 0.20/0.25/0.30 for 0.15 stock',
            interface_allowances='Actual stock thickness +0.05/+0.10/+0.15 TOTAL height clearance; each value provisional',painting='Keep channels unpainted for initial fit; test a second painted channel if the installed interface will be coated',
            serviceability='Test artefact only; use actual purchased sheet, not the CAD reference lattice')
    elif n.startswith('EN01_End_Frame_'):
        put(source_module='source/bba_ends.py',minimum_wall_or_actual_section_mm='0.70 end plate; 0.35 post flanges; 0.45 post webs; 0.50 sill; tabs 1.50 x 3.00',
            reinforcement='Vertical notched inboard load plate; four uprights taper inward on their outer faces; exterior lower band and sill; two hidden tabs locate onto headstock shelves',
            interface_allowances='Tab sockets: 0.15 PER SIDE in X/Y. Handrail 0.35 in 0.50 hole: 0.15 TOTAL diametral / 0.075 radial',
            supports='Rotate about Y to present exterior up, then X +25 degrees; support hidden post/sill faces and locating-tab edges',
            painting='Provisional red end structure; exact shade, boundary and each end marking remain unaccepted for 1987-89',
            serviceability='Separate A/B end structures; concealed tab bonds can be released for replacement. Handhold and step lie viewer-left at each end; opposite-end condition remains inferred',source_citations='[M1]; [M2]; [M3]; [M12]')
    elif n.startswith('EN02_Handrail_'):
        put(source_module='source/bba_ends.py',material='0.35 mm brass or nickel-silver wire; supplier/alloy unselected',minimum_wall_or_actual_section_mm='0.35 diameter; 2.70 between bend centres; unequal legs seat in the sloping exterior lower band; final bend radii and trim length require trial',
            interface_allowances='0.50 holes for 0.35 wire: 0.15 TOTAL diametral / 0.075 radial',
            painting='Light-coloured handhold candidate only; confirm dated colour. Prime metal before fitting, keep insertion legs clear',serviceability='Withdraw/replace separately; avoid using handhold to lift model')
    elif n.startswith('EN03_Access_Step_'):
        put(source_module='source/bba_ends.py',minimum_wall_or_actual_section_mm='0.35 tread; 0.40 x 0.80 hanger; 0.44 drain holes; optional 0.30 metal alternative requires its own geometry',
            interface_allowances='Nominal bonded hanger contact; no quantified press fit or confirmed bond line',supports='Support hidden hanger rear and underside edge, not walking surface or holes',
            serviceability='Separate fragile part; replace with compatible etched metal if physical resin coupon fails')
    elif n.startswith('EN04_Lamp_Bracket_'):
        put(source_module='source/bba_ends.py',minimum_wall_or_actual_section_mm='0.35 socket blade; 0.45 foot thickness; no lamp included',
            interface_allowances='Nominal bonded foot contact; no quantified press fit',supports='Support foot underside and concealed rear only',serviceability='Separate small bracket; inferred station can be corrected independently')
    elif n.startswith('BC01_Buffer_'):
        put(source_module='source/bba_ends.py',minimum_wall_or_actual_section_mm='0.50 head thickness; 1.60 stem; 1.80 rear spigot; 6.10 head diameter; 8.136483 projection; rounded rectangular base 5.20 x 3.20 x 0.60 with bolt centres +/-2.00 Y and +/-1.00 Z',
            interface_allowances='1.80 spigot in 2.10 socket: 0.30 TOTAL diametral / 0.15 radial; static, no compression travel',
            supports='Candidate saved orientation: support base/spigot and hidden lower edges; preserve buffer face. Review underside of head in slicer',
            painting='Provisional dark housing with restrained metal/grease face treatment; avoid exact finish claim',
            serviceability='Four independent static buffers; bought sprung replacements need revised seats and renewed curve checks',source_citations='[M1]; [M2]; [M3]; [M12]')
    elif n.startswith('SF01_Stake_Socket_'):
        put(source_module='source/bba_ends.py',minimum_wall_or_actual_section_mm='1.55 x 1.279528 x 2.65 outer envelope; revised 0.65 pilot bore leaves 0.314764 transverse wall PER SIDE',
            interface_allowances='0.65 pilot over optional 0.50 stake wire: 0.15 TOTAL diametral / 0.075 radial, provisional; baseline carries no stakes. Future 0.80 stakes require metal or revised bracket geometry, not enlargement of the thin resin wall',
            supports='Support concealed side attachment face; keep top pilot clear',
            painting='Provisional dark finish; yellow patches withheld unless selected-wagon dated evidence confirms them',
            serviceability='Twenty individually replaceable fixed sockets; no undocumented load restraints added',
            internal_definition_note='Ten same-project occurrences per side from two new handed native masters; no donor geometry',source_citations='[M1]; [M2]; [M3]; [M12]')
    elif n.startswith('SF02_Lifting_Lug_'):
        put(source_module='source/bba_ends.py',minimum_wall_or_actual_section_mm='0.35 plate; 1.00 bore; 2.40 overall plate width',
            interface_allowances='Nominal surface bond; not a working lifting or chain-retention point',supports='Support concealed rear face and lower attachment edge',
            serviceability='Separate lug; prototype station remains approximate +/-4 mm in model, correct when better photograph obtained')
    elif n=='BK01_Air_Reservoir':
        put(source_module='source/bba_equipment.py',minimum_wall_or_actual_section_mm='3.60 tank diameter; 0.50 straps; 0.60 x 0.50 hangers; revised drain handle 0.35 x 0.35 section',
            interface_allowances='Carrier ends meet inner frame faces; branch-wire insertion/bond intentionally meets reservoir; no proved adhesive clearance',
            supports='Support hidden strap/hanger contact faces and underside of tank away from visible domes; protect drain',
            serviceability='Independent reconstructed equipment assembly, removable with its controlled bonds; do not mirror',source_citations='[M1]; [M2]; [M3]')
    elif n=='BK02_Distributor':
        put(source_module='source/bba_equipment.py',minimum_wall_or_actual_section_mm='3.50 x 2.60 x 2.60 body; 0.55 support plate; 0.50 upright; supported 0.40 bolt relief',
            interface_allowances='Single bonded support, no interference fit specified',supports='Support bracket inner faces and rear, leave cover/bolt faces exposed',
            serviceability='Single separate installation on negative-Y side; route and machinery provisional, not duplicated')
    elif n=='BK03_Main_Air_Pipe':
        put(source_module='source/bba_equipment.py',material='0.50 mm straight brass/nickel-silver wire; stock unselected',minimum_wall_or_actual_section_mm='0.50 diameter; current source length 200.00 before trimming to actual end cocks',
            interface_allowances='0.50 wire through 0.90 holes: 0.40 TOTAL diametral / 0.20 radial',painting='Prime/paint wire dark before threading; keep local bond patches clean',
            serviceability='One accessible formed line through reserved holes; do not glue across removable bogie joints')
    elif n=='BK04_Reservoir_Pipe':
        put(source_module='source/bba_equipment.py',material='0.35 mm brass/nickel-silver wire; form to fitted equipment',minimum_wall_or_actual_section_mm='0.35 diameter; 7.00 + 3.90 + 8.75 nominal centreline segments before bend/trim correction',
            interface_allowances='0.35 wire through 0.70 reserved passage: 0.35 TOTAL diametral / 0.175 radial; end bonds are intentional contacts',
            painting='Prime metal; thin dark finish; route is provisional and should remain removable',serviceability='Form after reservoir/distributor trial; preserve clean withdrawal path')
    elif n.startswith('BK05_End_Cock_'):
        put(source_module='source/bba_equipment.py',minimum_wall_or_actual_section_mm='0.96 barrel diameter; 0.30 handle and stem; 1.20 barrel length',
            interface_allowances='Bond to straight main pipe at headstock; no standard commercial hose fit claimed',supports='Support hidden barrel underside, avoid thin handle',serviceability='Independent A/B fittings; exact prototype handedness not confirmed')
    elif n.startswith('BK06_Hung_Air_Hose_'):
        put(source_module='source/bba_equipment.py',material='0.60 mm flexible black wire or rubber tube; coupling head stock unselected',minimum_wall_or_actual_section_mm='0.60 hose; 5.00 drop + 2.00 return; reference head 0.96 diameter x 0.90',
            interface_allowances='Route shifted 0.30 towards wagon centreline in Y to clear buffer bolts, retaining angle-cock insertion; manufacturing adjustment, not a prototype dimension. Trim/bond after assembly; no quantified commercial-hose fit',painting='Black flexible finish; test paint adhesion on actual material',
            serviceability='Replace separately after fitting; minimum final native hose-to-buffer gap approx 0.10128 mm. Real stock, coatings and handling require fit checks; keep clear of coupling swing')
    elif n.startswith('CP01_NEM_Swing_Arm_') or n=='Coupon_NEM_Socket':
        put(source_module='source/bba_equipment.py',minimum_wall_or_actual_section_mm='0.50 pocket wall; 1.20 arm web; 2.00 pivot boss height; 3.40 x 1.95 clearance-adjusted cavity',
            interface_allowances='NEM nominal 3.20 x 1.75 plus 0.10 PER SIDE; nominal depth 7.10. M1.6 in 1.80 bore: 0.20 TOTAL diametral. Nominal socket top rail Z 8.50, cavity top 8.60 after allowance',
            supports='Flat underside datum to bed; keep latch windows clear; actual bridge/support assessment NOT RUN',
            painting='Leave cavity, latch windows, bore and sliding faces unpainted; dark exterior only',
            serviceability='M1.6 retention from below; establish screw length/head/washer stack without clamping. Body pivot X +/-98.20, not +/-93.00; chosen coupling and retention untested',source_citations='[M1]; [M6]; [M11]')
        if c.get('coupon'):put(serviceability='Exact linked arm geometry used as retention/height coupon; not installed in addition to the two running arms',internal_definition_note='Same-project App::Link to CouplingSwingArmA; no donor geometry')
    elif n.startswith('CP02_Coupling_Hanger_'):
        put(source_module='source/bba_equipment.py',minimum_wall_or_actual_section_mm='5.00 x 4.50 mount; 0.70 wings; 3.60 stem diameter; 1.25 nominal screw pilot',
            interface_allowances='Pilot 1.25 for M1.6 requires material-specific tapping/finishing; not a clearance fit. Nominal arm-to-stem vertical gap 0.15 TOTAL before retainer setup',
            painting='Keep pilot and arm contact/clearance faces unpainted',serviceability='Bond hanger to headstock underface at X +/-98.20; preserve drawhook relief; arm screw remains accessible')
    elif n.startswith('CP03_Cosmetic_Drawhook_'):
        put(source_module='source/bba_equipment.py',minimum_wall_or_actual_section_mm='0.50 torus wire diameter; 0.65 base width; 1.10 base height',
            interface_allowances='0.65-wide base in 1.00 slot: 0.35 TOTAL lateral / 0.175 PER SIDE; 1.10 height in 1.40 slot: 0.30 TOTAL vertical',
            supports='Support hidden base and lower rear curve, avoid exterior hook edge',serviceability='Cosmetic only; no load-bearing screw-link role')
    elif n.startswith('HW01_Pivot_Washer_'):
        put(source_module='source/bba_equipment.py',material='Bought M1.6 metal washer; supplier and actual dimensions unselected',minimum_wall_or_actual_section_mm='Reference 5.00 OD / 1.80 ID / 0.30 thickness',
            interface_allowances='1.80 ID over 1.60 screw: 0.20 TOTAL diametral; top at Z 11.45 leaves 0.15 TOTAL bogie axial movement',painting='Leave unpainted functional faces',serviceability='Remove from below with bogie pivot screw; actual washer OD/thickness must be checked')
    elif n.startswith('HW02_Pivot_Screw_'):
        put(source_module='source/bba_equipment.py',material='Bought nominal M1.6 x 6 screw; head style/material/supplier unselected',minimum_wall_or_actual_section_mm='1.60 shaft; 6.00 under-head length; reference head 3.00 diameter x 0.90',
            interface_allowances='1.90 through bush, 1.80 washer, 1.25 body pilot; pilot requires correct material-specific thread preparation',painting='Leave threads, head slot and bearing faces clear',serviceability='Screw tightens to shoulder/washer stack, never against bogie; tool envelope 3 mm requires actual screwdriver trial')
    elif n=='Coupon_Hidden_Joints':
        put(source_module='source/bba_equipment.py',minimum_wall_or_actual_section_mm='3.00 block; three slots around nominal 1.50 x 3.00 male tab',
            interface_allowances='Dots 1/2/3: 0.10/0.15/0.20 PER SIDE, or 0.20/0.30/0.40 TOTAL across two opposed faces',painting='Test cured fit first; test an additional coated joint if intended contact is painted',serviceability='Witness coupon, not a wagon component')
    elif n=='Coupon_Hidden_Joint_Male':
        put(source_module='source/bba_equipment.py',minimum_wall_or_actual_section_mm='1.50 x 3.00 male tab, 2.50 projection; 1.00 handling base',
            interface_allowances='Male nominal; counterpart supplies 0.10/0.15/0.20 PER SIDE test allowances',painting='Keep initial male unpainted and measure after cure',serviceability='Companion witness for hidden-joint coupon')
    elif n=='FBT6_Bolster':
        put(source_module='source/fbt6a.py',minimum_wall_or_actual_section_mm='1.80 cross plate plus 1.40 centre pad; 3.20 total centre axial thickness; 10.80 x 22.40 plate',
            reinforcement='Functional cross bolster with independent carrier screws and body support pads; no cosmetic spring carries running load',
            interface_allowances='Pivot 3.20 over 3.00: 0.20 TOTAL diametral / 0.10 radial. 1.80 carrier holes over M1.6: 0.20 TOTAL diametral. Hex recess approx 3.2043 across flats; actual nut clearance unverified. B-end side pads 0.25 TOTAL vertical clearance',
            supports='Flat underside on bed; nut traps open for access; preserve smooth support pads and pivot bore',painting='Mask pad tops, pivot bore, nut traps and mounting faces',
            serviceability='Fit four M1.6 nuts before installation; releases carriers independently; source +X points outwards',source_citations='[M1]; [M2]; [M3]; [M11]')
    elif n.endswith('_BearingCarrier'):
        put(source_module='source/fbt6a.py',minimum_wall_or_actual_section_mm='3.00 carrier wall; 1.40 lugs; 4.50 bearing boss OD; 2.10 body seat / 3.10 flange recess',
            interface_allowances='MU23 body/flange +0.10 TOTAL diametral / +0.05 radial. Flange depth +0.05 TOTAL axial. Slot travel 1.20 TOTAL (+/-0.60 each carrier). Nominal wheelset end float 0.10 TOTAL assumes unmeasured cup cone depth. Detail pins +0.20 TOTAL diametral',
            supports='L rotate X +90 degrees, R X -90 degrees; bearing axes vertical and cup mouths upwards. Use same orientation/material as fit coupon',
            painting='Keep seats, sliding lugs, screw slots, locator bores and cup contact faces unpainted',
            serviceability='Support unsecured nuts, remove two carrier screws, withdraw laterally with cups and outboard disc parts past pinpoints, then lift wheelset. Closed adjustment slots alone do not provide removal travel; cosmetic backing may need removal',source_citations='[M1]; [M4]; [M5]; [M11]')
    elif n.endswith('_Sideframe'):
        put(source_module='source/fbt6a.py',minimum_wall_or_actual_section_mm='0.80 frame thickness; 0.30 outer recess leaves 0.50 backing; 0.45 ribs; 0.80 location pins',
            reinforcement='Hidden pins and continuous 0.50 backing web; cosmetic frame is separate from functional bearing carrier. Backing is a provisional manufacturing choice, not a measured prototype section or proof that every real pocket was blind',
            interface_allowances='0.80 pins in 1.00 holes: 0.20 TOTAL diametral / 0.10 radial; 0.80 cross-shaft in 1.10 bracket bores: 0.30 TOTAL diametral',
            supports='Exterior upwards: L X -90 degrees, R X +90 degrees; support concealed inner web, not exposed recess ribs',
            serviceability='Reversible attachment preferred; remove before cup push-out or obstructed carrier screw access',source_citations='[M1]; [M2]; [M3]; [M11]')
    elif n.endswith('_AxleboxAndCoils'):
        put(source_module='source/fbt6a.py',minimum_wall_or_actual_section_mm='0.45 backing plate; 0.36 cosmetic coil wire; 0.60 pitch gives 0.24 clear nominal gap; 0.80 pins',
            reinforcement='Paired helical coils joined to hidden backplate and spring seats; decorative, not working suspension',
            interface_allowances='0.80 pins in 1.00 holes: 0.20 TOTAL diametral / 0.10 radial; backing relief approx 0.05 lateral and 0.15 edge allowance where specified',
            supports='Candidate upright coils; support seats/backplate lower faces, avoid supports between turns. Print one actual pack as first physical detail coupon',
            serviceability='Replace pack without replacing functional carrier; do not glue cups or rotating axle to the backplate',source_citations='[M1]; [M2]; [M3]')
    elif n.endswith('_DiscAndCalliper'):
        put(source_module='source/fbt6a.py',minimum_wall_or_actual_section_mm='0.45 annular disc; 0.90 calliper; 0.75 hidden arm; 0.80 pin; supported bolts 0.46 diameter x 0.15 relief',
            reinforcement='Hidden arm fixes cosmetic disc to carrier; real wheel-face disc rotates but this model annulus remains stationary',
            interface_allowances='0.45 axial gap PER wheel face, provisional. 3.00 centre hole around assumed 2.00 axle: 1.00 TOTAL diametral / 0.50 radial. 0.80 pin in 1.00: 0.20 TOTAL diametral',
            supports='Support hidden arm/back and lower annulus edge; keep visible brake face smooth and centre hole open',
            painting='Thin metal-toned disc/dark calliper candidate; keep axle hole and wheel-facing gap free of build-up',
            serviceability='Closed annulus surrounds axle: withdraw carrier/disc laterally beyond pinpoints before wheel removal, never pull vertically through axle',
            method_source=HOLDALL+'; '+VBA,method_adaptation='New FBT6A rotor/calliper geometry; separate cosmetic disc method adapted from VBA, not its dimensions',source_citations='[M1]; [M2]; [M3]; [M11]')
    elif n.endswith('_MU23Reference'):
        put(source_module='source/fbt6a.py',material='Bought 3SMR MU23 top-hat metal cup; brass CAD appearance/material assumption requires stock confirmation',minimum_wall_or_actual_section_mm='Supplier 2.00 body / 3.00 flange / 2.50 stated length; CAD 0.25 flange and 1.60 cone depth provisional',
            interface_allowances='Seat +0.10 TOTAL diametral; recess +0.05 TOTAL axial; axle end float set using actual cup/axle fixture, not nominal cone alone',
            painting='Do not paint bearing surfaces; use only material-compatible lubrication if actual trial requires it',serviceability='Replace with carrier removed; remove cosmetic outer backing before cup push-out',source_citations='[M1]; [M5]')
    elif n.endswith('_Handwheel'):
        put(source_module='source/fbt6a.py',minimum_wall_or_actual_section_mm='0.45 plate; 0.35 hub; 5.30 OD; 1.00 shaft bore',
            interface_allowances='1.00 bore over 0.80 wire: 0.20 TOTAL diametral / 0.10 radial, provisional',supports='Support rear hub/face; keep front disc face and outer rim smooth',painting='White candidate from drawing/comparative appearance; selected 1988 individual finish remains unconfirmed',
            serviceability='Separate handwheel on replaceable shaft; outer bogie end only',source_citations='[M1]; [M3]; [M12]')
    elif '_CarrierScrew_' in n:
        put(source_module='source/fbt6a.py',material='Bought M1.6 metal screw and matching nut; head style, length and supplier unselected',minimum_wall_or_actual_section_mm='CAD shaft 3.50 long; head 2.80 diameter x 0.90 are reference envelopes, not ordered hardware dimensions',
            interface_allowances='1.80 mounting hole/slot over M1.6: 0.20 TOTAL diametral. Hex recess approx 3.2043 across flats; select/measure actual nut and coupon fit',
            painting='Keep threads/head access unpainted',serviceability='Two screws per removable carrier, four per bogie, eight per wagon; access from beneath',source_citations='[M1]; [M11]')
    elif n=='FBT6_BrakeActuatorAndTransom':
        put(source_module='source/fbt6a.py',minimum_wall_or_actual_section_mm='0.90 transom; 1.30 saddle; 3.30 actuator diameter; 1.10 shaft relief',
            interface_allowances='1.10 relief for 0.80 cross-shaft: 0.30 TOTAL diametral / 0.15 radial; nominal bond contacts at frame ends',
            supports='Support transom underside and hidden saddle; keep shaft relief open',serviceability='Separate inferred assembly; source +X faces nearest wagon end; replace independently when better evidence arrives',source_citations='[M1]; [M2]; [M3]')
    elif n=='FBT6_HandbrakeCrossShaft':
        put(source_module='source/fbt6a.py',material='0.80 mm straight brass wire; stock unselected',minimum_wall_or_actual_section_mm='0.80 diameter; 32.75 nominal cut envelope, final length after fitting',
            interface_allowances='Handwheel bore: 0.20 TOTAL diametral; bracket/actuator relief: 0.30 TOTAL diametral',painting='Thin dark/metal finish as candidate; deburr both ends and keep shafts free in holes',serviceability='Two lengths per wagon; withdraw before replacing handwheel or actuator')
    elif n.endswith('_DapolWheelsetReference'):
        put(source_module='source/fbt6a.py',material='Bought Dapol 4A-003-002 metal wheelset with insulating bushes',minimum_wall_or_actual_section_mm='Maker: 12.50 tread diameter, 26.00 over pinpoints, 14.40 +/-0.10 back-to-back; CAD 2.50 wheel width/0.65 flange/2.00 axle provisional',
            interface_allowances='Nominal end float 0.10 TOTAL depends on unmeasured cup depth; disc gap 0.45 PER outer wheel face; actual flange/insulation sweep required',
            painting='Mask tread, flange, axle pinpoints and insulation; any weathering must preserve free rotation/electrical isolation',serviceability='Two wheelsets per bogie; remove one lateral carrier/disc assembly to release; never spring brittle decorative frame',source_citations='[M1]; [M4]; [M10]')
    elif n=='Coupon_Bearing_Seat_Matrix':
        put(source_module='source/bogie_coupons.py',minimum_wall_or_actual_section_mm='3.00 bearing wall; 1.50 foot; MU23 body/flange test seats',
            interface_allowances='Pips 1/2/3/4: 0.00/0.05/0.10/0.15 TOTAL diametral; half radially. Flange recess +0.05 TOTAL axial',
            supports='Rotate X -90 degrees; native Y-axis seats become vertical with mouths upward; replicate actual carrier material/finish',
            painting='Leave initial interfaces unpainted; witness paint effects separately',serviceability='Fit actual cups without force; code 3 matches nominal running carrier; record measured cured hole sizes',source_citations='[M1]; [M5]')
    elif n=='Coupon_Wheelset_Fixture_Base':
        put(source_module='source/bogie_coupons.py',minimum_wall_or_actual_section_mm='2.00 base, 15.00 x 36.00; 1.30 screw pilots',
            interface_allowances='1.30 pilots for four M1.6 fixture screws: thread-preparation dimension, not clearance; no confirmed material fit',supports='Broad underside to bed; keep pilots clean',painting='No paint on fitting fixture',serviceability='One-axle bench fixture; four extra screws needed if wagon hardware is not temporarily borrowed',source_citations='[M1]; [M4]; [M5]')
    elif n.startswith('Coupon_Wheelset_Fixture_') and n.endswith('_Carrier'):
        put(source_module='source/bogie_coupons.py',minimum_wall_or_actual_section_mm='3.00 bearing wall; 1.40 mounting foot; same nominal seats as bogie carriers',
            interface_allowances='Bearing seat +0.10 TOTAL diametral / +0.05 radial; flange +0.05 TOTAL axial; screw-slot travel 1.20 TOTAL (+/-0.60 each carrier)',
            supports='L rotate X +90 degrees, R X -90 degrees; bearing axis vertical; matching wagon carrier material and finishing',painting='Leave fixture unpainted',serviceability='Independently adjustable sides establish actual cone depth and axle end float without straining cosmetic frames',source_citations='[M1]; [M4]; [M5]')
    elif n=='Coupon_Pivot_Fit_Matrix':
        put(source_module='source/bogie_coupons.py',minimum_wall_or_actual_section_mm='1.80 base +1.40 pads =3.20 actual bolster centre thickness',
            interface_allowances='3.00 shoulder; pips 1/2/3/4 bore 3.05/3.10/3.20/3.30: 0.05/0.10/0.20/0.30 TOTAL diametral, half radially',supports='Base flat on bed, bores vertical; reproduce running bolster material',painting='No paint on fitting surfaces',serviceability='Test shoulder, washer stack, yaw and retained axial play together; baseline code 3',source_citations='[M1]; [M11]')
    else:raise ValueError('No reviewed manufacturing recipe for '+n)
    if not r['minimum_wall_or_actual_section_mm'] or not r['interface_allowances'] or not r['source_module']:raise ValueError('Incomplete recipe '+n)
    return r


def material_rows():
    def row(item,quantity,unit,spec,components,status,checks,source):
        return dict(item=item,quantity=quantity,unit=unit,specification=spec,component_ids=components,
                    specification_status=status,outstanding_checks=checks,source_citations=source,physical_purchase_fit_status='NOT RUN')
    return [
      row('Dapol 4A-003-002',4,'axles / eight wheels','12.5 mm tread; 26 mm over pinpoints; 14.4 +/-0.1 mm back-to-back. Maker pack contains ten axles; one pack covers wagon and fixture/spares','FBT6_A_DapolWheelsetReference; FBT6_B_DapolWheelsetReference','Published dimensions confirmed; no sample measured','Measure wheel/flange width, flange depth, shaft, pinpoints, insulation and back-to-back','[M4]'),
      row('3SMR MU23',8,'top-hat bearing cups','2 mm body, 3 mm rim/flange, stated length 2.5 mm. Supplier pack contains forty; one pack covers wagon and trials','FBT6_LA/LB/RA/RB_MU23Reference, quantity two each','Published external dimensions confirmed; material and internal cup geometry not fully specified','Measure flange thickness, overall/body interpretation, cup cone depth and body tolerance; prove removable retention','[M5]'),
      row('Carrier screws',8,'M1.6 screws','Length and head style selected after fit trial; CAD shaft length 3.5 mm, head 2.8 x 0.9 mm are envelopes','FBT6_L/R_CarrierScrew_B/F, quantity two each','Engineering choice, supplier unselected','Confirm head/tool fit, nut engagement and no wheel/frame projection','[M1]'),
      row('Carrier nuts',8,'M1.6 hex nuts','Match the actual screw thread and native recess; recess approx 3.2043 mm across flats. Nuts not separate CAD definition rows','FBT6_Bolster nut recesses','Engineering choice, supplier/dimensions unselected','Measure nut across flats and height; recess fit/rotation restraint must pass trial','[M1]'),
      row('Body pivot screws',2,'nominal M1.6 x 6 screws','6 mm under head nominal; head style/material unselected; native pilot 1.25 mm','HW02_Pivot_Screw_A; HW02_Pivot_Screw_B','Engineering envelope only','Finish pilot to actual material; check engagement, shoulder stop and screwdriver approach','[M1]'),
      row('Body pivot washers',2,'M1.6 washers','CAD reference OD 5.0 mm, ID 1.8 mm, thickness 0.30 mm; match measured stock','HW01_Pivot_Washer_A; HW01_Pivot_Washer_B','Engineering envelope only','Verify thickness/flatness and 0.15 mm TOTAL retained bogie axial movement','[M1]'),
      row('Coupling retainer fixings',2,'M1.6 screws with trial-selected head/washer arrangement','Length not specified until actual CP01/CP02 fit; no separate bought fastener geometry row','CP01_NEM_Swing_Arm_A/B; CP02_Coupling_Hanger_A/B','Engineering requirement, supplier unselected','Select positive retention with free yaw and axial movement; avoid clamping arm or protruding through hanger','[M1]; [M6]'),
      row('Fixture screws',4,'additional M1.6 screws, or temporarily borrow wagon screws','Length/head chosen for 1.3 mm pilot fixture; not counted in wagon hardware','Coupon_Wheelset_Fixture_Base and two fixture carriers','Trial hardware only','Pilot preparation and engagement after actual print','[M1]'),
      row('Kadee number 17 NEM 362 short coupling heads',2,'heads; maker pack contains four','FIT-TRIAL CANDIDATE only. Published 7.11 mm pulling face to dovetail shoulder and 9.9 mm centreline. No matching head CAD or physical fit is supplied','CP01_NEM_Swing_Arm_A/B','Product candidate identified; compatibility NOT RUN','Latch, retention, actual seating, height, trip pin using maker gauge, reach, centring, pull/push load and reverse curves. Baseline paired gap about 14.22 mm assumes each shoulder sits at pocket entry','[M6]; [M13]'),
      row('Metal deck mesh',4,'cut panels','Each 46.700 x 30.420997 mm. Nominal 0.15 mm thickness; CAD 1 mm pitch and 0.12 mm strands are indicative only','REF_Deck_Mesh_01 to 04','Stock/alloy/pattern/gauge unselected','Source appropriate brass/nickel-silver mesh; measure gauge, cut and deburr; use insertion coupon','[M1]; [M3]'),
      row('Handrail and branch wire',1,'stock length; at least 50 mm trial allowance','0.35 mm nominal brass/nickel-silver; two 2.7 mm-centre handholds plus nominal 19.65 mm branch centreline before bends/trim','EN02_Handrail_A/B; BK04_Reservoir_Pipe','Engineering gauge, supplier/alloy unselected','Confirm diameter, bend radius, paint adhesion and insertion fit','[M1]'),
      row('Main brake-pipe wire',1,'stock length; at least 220 mm allows trimming','0.50 mm brass/nickel-silver; nominal installed straight source length 200.00 mm','BK03_Main_Air_Pipe','Engineering gauge and route; stock unselected','Thread through 0.90 mm reserved passages; trim to end cocks after trial','[M1]'),
      row('Handbrake cross-shaft wire',2,'lengths, nominal 32.75 mm each','0.80 mm straight brass; buy at least 80 mm for trimming and trial','FBT6_HandbrakeCrossShaft','Engineering gauge/length; stock unselected','Deburr; measure actual final span and clear neighbouring parts','[M1]'),
      row('Optional future stake wire',0,'installed in baseline','Optional parameter 0.50 mm wire in 0.65 mm pilot gives 0.15 mm TOTAL diametral clearance; no accepted dated stake geometry or installed set','SF01 sockets only; no separate stake definition','Research/future option, excluded from unloaded baseline','Confirm selected-period stake fit, section and height before development; 0.80 mm stakes need metal or redesigned brackets','[M1]; [M12]'),
      row('Hung air-hose stock',2,'formed hoses; allow 20 mm stock for both trials','0.60 mm flexible black wire/rubber tube; head reference 0.96 x 0.90 mm','BK06_Hung_Air_Hose_A/B','Stock and coupling heads unselected','Check flexibility, paint adhesion, end-cock attachment and coupling sweep','[M1]'),
      row('Visible-detail resin', 'As required after slicing','material volume not estimated','Formlabs Alpha Model Resin V1 candidate at 50 micrometres; exact installed resin/tank and ownership unconfirmed','All RESIN definitions, including resin coupons','Candidate only; no verified exposure/wash/cure recipe','Confirm machine/tank/material support and manufacturer settings; print actual fine sections first','[M7]; [M8]; [M11]'),
      row('Concealed functional filament','As required after slicing','material mass not estimated','Unfilled PETG candidate; installed brand/grade unconfirmed. X1C 0.2 mm nozzle and 0.08 mm layers are trial proposals','All FDM definitions and FDM coupons','Candidate only; nozzle/material/profile not confirmed','Coupon dimensional repeatability, layer bonding, bore finish, straightness, friction and creep','[M1]; [M9]; [M11]'),
      row('Adhesive and finishing consumables','As required','trial-selected products','Resin-to-FDM and metal-to-resin bond compatibility must be tested; primer, dark finish, red finish, white handwheel finish and clear coat are candidates','Fixed frame/deck/detail bonds and provisional livery','Products/shades unselected','Mask moving surfaces; choose controllable small bonds; no exact colour matching accepted','[M1]; [M12]'),
      row('Optional ballast','NOT SPECIFIED','mass and location require running trial','No accepted target mass or discrete ballast component is supplied','Underframe only if later justified','NOT APPLICABLE to current unloaded baseline','Any added mass needs removable hidden retention and renewed axle-load, balance and clearance checks','[M1]'),
    ]


def build(root=ROOT):
    root=Path(root);mf=root/'records/component_manifest.json';data=json.loads(mf.read_text());components=data['parts'] if isinstance(data,dict) else data
    if len({c['id'] for c in components})!=len(components):raise ValueError('Duplicate component id')
    ver=root/'records/native_verification.json';native=json.loads(ver.read_text()) if ver.exists() else {}
    boxes={c['id']:c.get('bbox_mm') for c in native.get('components',[])}
    schedules=[];provenance=[]
    parameter_path=root/'records/parameter_inventory.csv'
    parameter_values={r['parameter']:r['evaluated_value'] for r in csv.DictReader(parameter_path.open())} if parameter_path.exists() else {}
    for c in components:
        r=recipe(c,parameter_values);b=boxes.get(c['id']);shape=SimpleNamespace(BoundBox=SimpleNamespace(XLength=b[3]-b[0] if b else 0))
        steps=[] if c.get('reference') else orientation_steps(dict(c,process=r['process']),shape)
        s=dict(component_id=c['id'],native_object=c['object_name'],quantity=int(c.get('quantity',1)),process=r['process'],reference=bool(c.get('reference')),coupon=bool(c.get('coupon')),group=c['group'],description=c['description'])
        s.update({k:r[k] for k in ['material','supports','minimum_wall_or_actual_section_mm','reinforcement','interface_allowances','finishing','painting','serviceability','source_module','source_citations']})
        s.update(print_rotation_steps_axis_xyz_degrees=json.dumps(steps,separators=(',',':')) if not c.get('reference') else 'NOT APPLICABLE',
                 orientation_status='Candidate geometry only; supports and slicing NOT RUN' if not c.get('reference') else 'NOT APPLICABLE - bought/formed reference',
                 section_evidence='Specified native section dimensions; not a global minimum-thickness proof',fit_status='PROVISIONAL - physical samples unmeasured',physical_print_assembly_paint_running='NOT RUN')
        schedules.append(s)
        provenance.append(dict(component_id=c['id'],native_object=c['object_name'],quantity=int(c.get('quantity',1)),geometry_classification='ENTIRELY NEW R01 GEOMETRY' if not c.get('reference') else 'ENTIRELY NEW R01 BOUGHT/FORMED REFERENCE ENVELOPE',
          donor_geometry_reused_unchanged='NONE',donor_geometry_modified='NONE',method_classification='MODIFIED / ADAPTED AUTHORING METHOD',method_source=r['method_source'],method_adaptation=r['method_adaptation'],
          component_source=r['source_module'],component_source_sha256=sha(root/r['source_module']),geometry_evidence=r['source_citations'],compatibility_decision=r['compatibility_justification'],
          prototype_or_interface_uncertainty=r['interface_allowances'],same_project_repeat=r['internal_definition_note'],donor_preservation='PASS - see records/provenance/donor_preservation.json',physical_compatibility='NOT RUN'))
    write_csv(root/'records/manufacturing_schedule.csv',schedules)
    write_csv(root/'records/component_provenance.csv',provenance)
    write_csv(root/'records/materials_list.csv',material_rows())
    write_csv(root/'references/manufacturing_sources.csv',[dict(source_id=i,title=t,author_date=a,url_or_local_reference=u,examined_scope=n) for i,t,a,u,n in SOURCES])
    byprocess=collections.Counter();physical=collections.Counter()
    for c in schedules:byprocess[c['process']]+=1;physical[c['process']]+=c['quantity']
    summary=dict(status='PASS',component_manifest_sha256=sha(mf),component_definitions=len(components),schedule_rows=len(schedules),provenance_rows=len(provenance),
      missing_ids=[],duplicate_ids=[],definition_counts_by_process=dict(byprocess),physical_quantities_including_coupons_by_process=dict(physical),
      coupon_definitions=sum(c['coupon'] for c in schedules),reference_definitions=sum(c['reference'] for c in schedules),
      unchanged_donor_geometry_count=0,modified_donor_geometry_count=0,
      orientation_authority='source/export_bba.py orientation_steps; rotations describe candidate exports, not prepared supports',
      source_sha256={p:sha(root/p) for p in sorted({r['source_module'] for r in schedules}|{'source/export_bba.py'})},
      physical_status='NOT RUN',scope='Record coverage and source/rotation consistency only. No physical manufacturing acceptance inferred.')
    (root/'records/manufacturing_record_qa.json').write_text(json.dumps(summary,indent=2))
    return summary

if __name__=='__main__':
    import argparse
    ap=argparse.ArgumentParser();ap.add_argument('--root',type=Path,default=ROOT);a=ap.parse_args()
    print(json.dumps(build(a.root),indent=2))
