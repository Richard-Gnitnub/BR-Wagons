# BBA deck module: manufacturing and evidence notes

## Evidence and boundaries

The examined Craig BB001B drawing supplies the 47 transverse perforated ribs and the presence of mesh between them. Approximate pitch is 304.8 mm prototype, represented by 4.000 mm in OO. The original BR diagram supplies the 2,440 mm underframe width and 1,472 mm floor height. No original detailed rib section or mesh gauge has been examined. The detailed hat section, 25-hole face schedule and square metal lattice are explicit reconstruction/manufacturing choices.

The nominal 1.2 mm traced cap width has been enlarged to 1.4 mm to retain material beside the 0.6 mm top holes and 0.3 mm vertical webs. Rib-wall thickness is 0.30 mm, height 1.20 mm and supported foot extension 0.25 mm each side. These are resin trial dimensions, not assertions of prototype steel section thickness. All physical printing, support removal, wash/cure, fit, painting and running remain NOT RUN.

## Physical pieces

Four resin comb segments have 12, 12, 12 and 11 ribs. Each is one connected native solid, joined by two 0.65 mm-wide longitudinal edge stringers. Segment extents are -94 to -46.075; -45.925 to +1.925; +2.075 to +49.925; +50.075 to +94 mm. Each transverse segment joint has 0.15 mm TOTAL axial clearance. Rib centres remain exactly -92 to +92 mm at 4 mm spacing.

The edge-stringer underside seats at Z=18.110236 mm. Its upper surface is Z=18.560236 mm. Rib feet start at Z=18.117585 mm and the crest is Z=19.317585 mm. These values retain the drawing-derived solebar datum and independently published floor height; they are not physically measured fits.

Four separate bought metal sheets are each 46.700 x 30.420997 mm. The metal edge clears the resin-stringer inner face by 0.15 mm PER SIDE. Each sheet loses 0.15 mm PER END from its nominal quarter length, leaving 0.30 mm total between adjacent metal sheets. These mesh seams differ from the resin-module seams. Metal thickness is provisionally 0.15 mm; its top contacts the rib-foot underside at Z=18.117585 mm. Inboard frame support tops must stay at or below the metal underside, Z=17.967585 mm. The exact material, strand width and opening pattern remain unselected. Do not print the 0.12 mm reference lattice in resin.

## Print and assembly sequence

1. Print the actual-section coupon first. Its rib sample retains the real perforations; separate wall witnesses are 0.30, 0.40 and 0.50 mm, identified by one, two and three dots. Test support removal, clearing, handling and painted appearance.
2. Obtain the intended metal mesh. Cut a 2 mm trial strip and use the insertion coupon. From low to high Y, channels provide stock thickness plus 0.05, 0.10 and 0.15 mm TOTAL height clearance. These are alternatives, not confirmed fits.
3. Print each resin comb with a proposed 25-degree inclination about X. Place support contacts on the edge-stringer undersides and supported rib-foot edges. Inspect islands and every perforation in the actual slicer. No supported printer job is included.
4. Deburr the four metal sheets cut from the 1:1 SVG templates. Print the template at 100% and check the 50.00 mm calibration bar. Cut on the line centre. A nominal drawing does not establish the purchased stock's actual thickness or stiffness.
5. Test the frame, combs and metal sheets together before paint. Keep transverse joints free and preserve access to the separately designed chassis and bogie fixings. Inboard frame supports must not penetrate the metal.
6. Paint thinly to preserve open holes and mesh. Mask bonding/contact faces. Use small controlled adhesive contacts under the rib feet and at the frame's prepared seats; prove compatibility with the actual resin and chosen metal. Do not flood the mesh or rely on these fine pieces for untested chassis strength.
7. Fit the red end assemblies and other equipment according to the main model assembly sequence. The deck is empty; no removable bolsters, cradles or specialist load equipment are implied by its open surface.

## Reproduction

`source/bba_deck.py` contains all geometry and the `write_mesh_templates()` function. Native ordinary editing uses the saved FreeCAD expressions, fully dimensioned hat-section sketch, primitives, cuts, linked rib instances and fusions. No custom proxy or external builder is needed for recompute. The detailed native test record is `deck_test.json`; final whole-wagon checks must run against the delivered master and exports.
