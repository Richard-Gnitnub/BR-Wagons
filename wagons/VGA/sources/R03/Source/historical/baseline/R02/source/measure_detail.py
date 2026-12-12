#!/usr/bin/env python3
"""Read-only R01/R02 fine-detail dimensional audit.

Run with FreeCAD's Python interpreter, for example:
  /usr/bin/python3 source/measure_detail.py

No construction helper is imported, no parameter is assigned and neither input
document is saved. Measurements use the saved native B-rep, section chords and
analytic cylinder faces, including transformed linked fastener definitions.
"""
import argparse
import csv
import hashlib
import json
import math
import sys
from pathlib import Path

sys.path.append('/usr/lib/freecad/lib')
import FreeCAD as App
import Part

ROOT = Path(__file__).resolve().parents[1]
PHOTO = 'Hugh Llewelyn, VGA210550 (1 May2010); reference/r02/210550_detail_traces.png; guide/r02/prototype_trace_evidence.json'
DRAWING = 'BR VG001C Issue2, Book320 Part4 p58; reference/r02/VG001C_end_trace.png; raster-scaled detail, not a stated dimension'
SOURCE = 'Retained R01 native geometry: baseline/R01/CAD/VGA_Native_R01.FCStd; undimensioned prototype sections remain inferred'
AXLEBOX_SOURCE = 'Supplied VGA v0.1 mesh; six cover heads observed in original axle-section inspection; exact prototype fastener dimensions unverified'
GRAB_SOURCE = 'Hugh Llewelyn, VGA210633 end photograph: reference/VGA_210633_Hugh_Llewelyn.jpg; photograph-informed model choice, not a quantitatively traced dimension'
PRINT = 'R02 manufacturing choice for0.2mm nozzle/0.08mm layers; no physical print or fit claim'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fmt(value):
    if value is None:
        return 'Absent / not represented'
    if isinstance(value, (float, int)):
        if abs(value)<0.0000005:value=0.0
        return f'{value:.6f}'
    if isinstance(value, (list, tuple)):
        return '; '.join(fmt(v) for v in value)
    return str(value)


class NativeMeasurements:
    def __init__(self, document):
        self.doc = document
        self.values = {}
        self.methods = {}
        self.cache = {}

    def exists(self, name):
        return self.doc.getObject(name) is not None

    def shape(self, name):
        if name not in self.cache:
            obj = self.doc.getObject(name)
            if obj is None:
                raise KeyError(name)
            sh = Part.getShape(obj, transform=True)
            if sh.isNull():
                raise ValueError('Null native shape: ' + name)
            self.cache[name] = sh
        return self.cache[name]

    def bb(self, name):
        return self.shape(name).BoundBox

    def centre(self, name, axis):
        b = self.bb(name)
        return (getattr(b, axis+'Min') + getattr(b, axis+'Max')) / 2

    def chord_lengths(self, name, start, end):
        sh = self.shape(name).common(Part.makeLine(App.Vector(*start), App.Vector(*end)))
        return sorted(e.Length for e in sh.Edges if e.Length > 1e-8)

    def chord(self, name, start, end):
        return sum(self.chord_lengths(name, start, end))

    def radius(self, name):
        radii = [f.Surface.Radius for f in self.shape(name).Faces
                 if type(f.Surface).__name__ == 'Cylinder']
        if not radii:
            raise ValueError('No analytic cylinder face: ' + name)
        return max(radii)

    def put(self, key, value, method):
        self.values[key] = value
        self.methods[key] = method

    def collect(self):
        m, put = self, self.put
        r02 = self.exists('Panel_Right_B_Rib1_Core')
        rib = 'Panel_Right_B_Rib1_Core' if r02 else 'Panel_Right_B_Rib1'
        # The broad skin's outer plane is independently read from the native skin.
        skin_faces = [f for f in m.shape('Panel_Right_B_Skin').Faces
                      if f.BoundBox.YLength < 1e-7 and f.BoundBox.ZLength > 15]
        skin_y = max(f.CenterOfMass.y for f in skin_faces)
        front = max((f for f in m.shape(rib).Faces if f.BoundBox.YLength < 1e-7),
                    key=lambda f: f.CenterOfMass.y)
        put('rib_face_width', front.BoundBox.XLength, rib+': outer planar face X bounds')
        put('rib_flange_width', m.bb(rib).XLength, rib+': full X bounds including attached flanges')
        put('rib_face_projection', front.CenterOfMass.y-skin_y,
            rib+': outer planar Y face minus actual broad skin Y plane')
        put('rib_head_envelope', m.bb('Panel_Right_B_Rib1').YMax-skin_y,
            'Rib1 fused feature outer Y minus broad skin Y plane; includes heads in R02')
        put('rib_pitch', m.centre('Panel_Right_B_Rib2','X')-m.centre('Panel_Right_B_Rib1','X'),
            'Neighbouring rib1/rib2 X bounding-box centres')
        heads = sorted(o.Name for o in self.doc.Objects if o.Name.startswith('Panel_Right_B_Rib1_Head_'))
        put('fastener_row_count', len(heads)/2 if heads else None, 'Count linked head features on one rib /2 columns')
        put('fastener_diameter', 2*m.radius(heads[0]) if heads else None,
            'Analytic cylindrical surface diameter of transformed linked head')
        put('fastener_row_pitch', m.centre('Panel_Right_B_Rib1_Head_01_L','Z')-m.centre('Panel_Right_B_Rib1_Head_00_L','Z') if heads else None,
            'Actual transformed head-axis Z centre difference, consecutive rows')
        put('fastener_relief', m.bb('Panel_Right_B_Rib1').YMax-front.CenterOfMass.y if heads else None,
            'Fused head Y envelope minus rib outer planar face; embedded0.03mm excluded')

        sheet_x = m.bb('End_A_Sheet').XMax
        uprights = ['End_A_Upright__1','End_A_Upright_1']
        ub = m.bb(uprights[0]); uy = m.centre(uprights[0],'Y')
        put('end_flange_width', ub.YLength, uprights[0]+': outer flange Y bounds')
        put('end_upright_centres', [m.centre(n,'Y') for n in uprights], 'Two native upright Y envelope centres relative to wagon centreline')
        put('end_upright_spacing', m.centre(uprights[1],'Y')-uy, 'Upright Y centre-to-centre spacing')
        put('end_upright_projection', ub.XMax-sheet_x, 'Outer upright X plane minus actual end-sheet outer plane; embed excluded')
        put('end_flange_thickness', m.chord(uprights[0],(sheet_x-.2,uy+ub.YLength*.35,25),(sheet_x+2,uy+ub.YLength*.35,25)),
            'X chord through outer35%-width location; R01 is full solid rectangular section')
        put('end_web_width', m.chord(uprights[0],(sheet_x+.2,uy-4,25),(sheet_x+.2,uy+4,25)),
            'Y chord through web0.2mm outside sheet; R01 rectangular bar for comparison')
        for j in range(1,5):
            n='End_A_CrossChannel'+str(j)
            put('crossbar_z_'+str(j),m.centre(n,'Z'),n+': native min/max Z midpoint above railhead')
            put('crossbar_height_'+str(j),m.bb(n).ZLength,n+': native outer Z bounds')
        put('crossbar_projection',m.bb('End_A_CrossChannel1').XMax-sheet_x,
            'CrossChannel1 outer X minus actual end-sheet plane; embed excluded')
        c=m.bb('End_A_CrossChannel1')
        cedges=m.chord_lengths('End_A_CrossChannel1',(c.XMax-.1,0,c.ZMin-.2),(c.XMax-.1,0,c.ZMax+.2))
        put('crossbar_return_thickness',min(cedges),'Z chord through outer channel return lips; R01 solid rectangle')

        axle=m.centre('SM_BearingSeatAL','X')
        put('main_leaf_half_length',m.bb('SM_LeafAL0').XLength/2,'Longest native leaf X extrema /2, not clip parameter')
        put('leaf_spans',[m.bb('SM_LeafAL'+str(j)).XLength for j in range(5)],'Native leaf0..4 X extrema, longest to shortest')
        put('leaf_width',m.bb('SM_LeafAL0').YLength,'Native longest leaf Y extrema')
        put('leaf_radius',m.radius('SM_LeafOuterAL0'),'Analytic outer cylinder of longest leaf')
        if r02:
            ups=['SM_LinkPinALm1Upper','SM_LinkPinAL1Upper']; lows=['SM_LinkPinALm1Lower','SM_LinkPinAL1Lower']
            put('link_upper_offsets',[m.centre(n,'X')-axle for n in ups],'Upper link pin axes minus actual bearing-seat axle X')
            put('link_lower_offsets',[m.centre(n,'X')-axle for n in lows],'Lower link pin axes minus actual bearing-seat axle X')
            dx=m.centre(lows[1],'X')-m.centre(ups[1],'X'); dz=m.centre(ups[1],'Z')-m.centre(lows[1],'Z')
            put('link_inclination',math.degrees(math.atan2(dx,dz)),'Outward pin-axis angle from vertical in XZ plane, degrees')
            put('link_upper_z',m.centre(ups[0],'Z'),'Upper cylindrical pin axis Z above railhead')
            put('link_lower_z',m.centre(lows[0],'Z'),'Lower cylindrical pin axis Z above railhead')
            b=m.bb('SM_LinkStrapAL1Front'); z=(b.ZMin+b.ZMax)/2
            put('link_face_width',m.chord('SM_LinkStrapAL1Front',(axle+7,(b.YMin+b.YMax)/2,z),(axle+13,(b.YMin+b.YMax)/2,z)),
                'Horizontal X chord through original strap halfway between pin axes; before slot')
            put('link_strap_thickness',b.YLength,'Front strap Y extrema')
            b=m.bb('SM_LinkWindowAL1'); z=(b.ZMin+b.ZMax)/2
            put('link_slot_width',m.chord('SM_LinkWindowAL1',(axle+7,(b.YMin+b.YMax)/2,z),(axle+13,(b.YMin+b.YMax)/2,z)),
                'Horizontal X chord of native slot cutter halfway between pin axes')
            put('leaf_seam_width',m.radius('SM_SeamOuterAL1')-m.radius('SM_SeamInnerAL1'),
                'Actual analytic outer/inner cutter radii difference, radial direction')
            put('leaf_seam_depth',m.bb('SM_SeamOuterAL1').YMax-m.bb('SM_LeafAL0').YMin,
                'Overlap of seam cutter into front leaf face; excludes exterior overshoot')
            put('axlebox_head_diameter',2*m.radius('SM_CoverFastenerAL0'),'Native cylindrical cover-head diameter')
            centres=[(m.centre('SM_CoverFastenerAL'+str(j),'X'),m.centre('SM_CoverFastenerAL'+str(j),'Z')) for j in range(6)]
            az=m.centre('SM_BearingSeatAL','Z')
            put('axlebox_head_pitch_diameter',2*sum(math.hypot(x-axle,z-az) for x,z in centres)/6,
                'Twice mean actual radial distance of6 head axes from bearing-seat axle axis')
            put('axlebox_head_count',len(centres),'Native cover-head feature count on one axlebox')
        else:
            offsets=[m.centre('SM_LinkPinAL'+q,'X')-axle for q in ['m1','1']]
            put('link_upper_offsets','Single pin pair only: '+fmt(offsets),'R01 single pin axes; no separate upper/lower eye axes')
            put('link_lower_offsets',None,'No second pin pair in R01')
            put('link_inclination',0.0,'R01 rectangular hanger sides parallel to Z')
            put('link_face_width',m.bb('SM_LinkHangerAL1').XLength,'R01 full rectangular hanger X bounds')
            for key in ['link_upper_z','link_lower_z','link_strap_thickness','link_slot_width','leaf_seam_width','leaf_seam_depth','axlebox_head_diameter','axlebox_head_pitch_diameter','axlebox_head_count']:
                put(key,None,'Not represented as a separate R01 detail')
        put('axlebox_cover_diameter',2*m.radius('SM_AxleboxCapAL'),'Actual analytic axlebox cover cylindrical diameter')

        lever='HandbrakeLeverR' if r02 else 'HandbrakeLever1'
        pivot='HandbrakePivotR' if r02 else 'HandbrakePivot1'
        put('lever_span',m.bb(lever).XLength,lever+': actual horizontal X extrema')
        put('lever_pivot_x',m.centre(pivot,'X'),pivot+': cylindrical axis X')
        put('lever_pivot_z',m.centre(pivot,'Z'),pivot+': cylindrical axis Z, above railhead')
        grip_z=[v.Point.z for v in m.shape(lever).Vertexes if abs(v.Point.x-m.bb(lever).XMax)<1e-7]
        put('lever_grip_z',(min(grip_z)+max(grip_z))/2,lever+': grip-end X plane, midpoint of upper/lower edges')
        if r02:
            put('keeper_height',m.bb('HandbrakeSlottedKeeperR').ZLength,'Native keeper Z extrema')
            put('keeper_x',m.centre('HandbrakeSlottedKeeperR','X'),'Native keeper X envelope centre')
            put('keeper_width',m.bb('HandbrakeSlottedKeeperR').XLength,'Native keeper X extrema')
            put('keeper_slot_width',m.bb('HandbrakeKeeperSlotR').XLength,'Native rectangular slot cutter X bounds; backed by solebar in assembly')
        else:
            for key in ['keeper_height','keeper_x','keeper_width','keeper_slot_width']:
                put(key,None,'Keeper not represented in R01')

        b=m.bb('UF_Crossmember1'); z=(b.ZMin+b.ZMax)/2
        put('crossmember_width',b.XLength,'Central crossmember X envelope')
        put('crossmember_height',b.ZLength,'Central crossmember Z envelope')
        put('crossmember_web',m.chord('UF_Crossmember1',(-1,0,z),(1,0,z)),
            'X section chord at mid-height and centreline Y; R01 full rectangle')
        edges=m.chord_lengths('UF_Crossmember1',(.5,0,b.ZMin-.1),(.5,0,b.ZMax+.1))
        put('crossmember_flange',min(edges),'Z chord through outer crossmember flange; R01 uninterrupted rectangle')
        b=m.bb('UF_SolebarBottomFlangeL'); y=(b.YMin+b.YMax)/2
        put('solebar_flange_width',b.YLength,'Native bottom flange Y bounds')
        put('solebar_flange_thickness',m.chord('UF_SolebarBottomFlangeL',(0,y,6),(0,y,9)),
            'Vertical Z chord through central flat bottom flange')
        reservoir_bounds=[m.bb(n) for n in (['BrakeReservoirBarrel','ReservoirDomeA','ReservoirDomeB'] if r02 else ['BrakeReservoir'])]
        put('reservoir_length',max(b.XMax for b in reservoir_bounds)-min(b.XMin for b in reservoir_bounds),
            'Combined native barrel and dome X bounds in R02; full cylinder X bounds in R01')
        if r02:
            put('rod_length',m.bb('Metal_OperatingRod_A_L').ZLength,'Native metal-reference rod end faces, Z direction')
            put('wire_diameter',2*m.radius('Metal_OperatingRod_A_L'),'Actual cylindrical metal-reference diameter')
            put('wire_bore',2*m.radius('End_A_WireHole__1_0'),'Analytic receiving cylinder diameter')
            put('grab_centres',m.centre('End_A_GrabBore__1_1','Z')-m.centre('End_A_GrabBore__1_0','Z'),
                'Actual receiving bore Z-axis centre separation')
            put('grab_standoff',m.centre('Metal_GrabStem_A_L','X')-sheet_x,
                'Wire stem axis X minus native end-sheet outer plane')
            put('rod_station',m.centre('Metal_OperatingRod_A_R','Y'),'Actual operating rod axis Y relative to wagon centreline')
            put('seal_roof_clearance',m.shape('Panel_Right_B_CentreSeal').distToShape(m.shape('Fixed_Roof'))[0],
                'Minimum native B-rep distance between new centre seal and fixed roof; straight-line clearance')
        else:
            for key in ['rod_length','wire_diameter','grab_centres','grab_standoff','rod_station','seal_roof_clearance']:
                put(key,None,'Added or redefined in R02')
            put('wire_bore',2*m.radius('End_A_WireHole__1_0'),'Original analytic receiving cylinder diameter')
        return self


def audit_rows(old,new):
    rows=[]
    def row(key,label,evidence,source,estimate,uncertainty,change,limit='',unit='mm'):
        a,b=old.values[key],new.values[key]
        delta=b-a if isinstance(a,(int,float)) and isinstance(b,(int,float)) else None
        discrepancy=b-estimate if isinstance(b,(int,float)) and isinstance(estimate,(int,float)) else None
        rows.append({'feature':label,'units':unit,'evidence_class':evidence,'source':source,
          'prototype_dimension_mm':'Not explicitly dimensioned', 'evidence_oo_estimate':fmt(estimate) if estimate is not None else 'No measured prototype target',
          'approx_evidence_uncertainty':fmt(uncertainty) if uncertainty is not None else 'Not established',
          'r01_actual':fmt(a),'r02_actual':fmt(b),'r02_minus_r01':fmt(delta) if delta is not None else 'Not comparable / new detail',
          'r02_minus_evidence_estimate':fmt(discrepancy) if discrepancy is not None else 'Not a single numeric target',
          'measurement_endpoints_and_method':new.methods[key], 'r01_measurement_method':old.methods[key],
          'proposed_correction_now_implemented':change,'remaining_limit':limit})
    row('rib_face_width','Main rib face width','Photograph-scaled; R01 retained',PHOTO,'0.71 to0.92',.15,'Retain accepted0.72mm face')
    row('rib_flange_width','Main rib complete flange width','Source retained / inferred section',SOURCE,None,None,'Retain native hat-section lip envelope','Section depth cannot be solved from broadside photograph')
    row('rib_pitch','Intermediate rib centre pitch','Photograph-scaled; R01 retained',PHOTO,'Approximately13.6 to14.1',.4,'Retain accepted panel divisions and rib stations')
    row('rib_face_projection','Rib planar face projection','Printing-adjusted within retained envelope',PRINT,None,None,'Reduce face to0.38mm so added0.12mm heads retain0.50mm maximum projection')
    row('rib_head_envelope','Rib envelope including heads','Accepted envelope preserved',PRINT,.50,None,'Preserve maximum0.50mm projection','This is not the rib planar face projection')
    row('fastener_diameter','Rib fastener head diameter','Photograph-scaled / printing-adjusted',PHOTO,'0.10 to0.20',.08,'Add0.30mm diameter native heads','Deliberately enlarged for FDM; needs physical finish trial')
    row('fastener_relief','Rib head exposed relief','Printing-adjusted',PRINT,.12,None,'Add relief above the reconstructed rib face')
    row('fastener_row_count','Paired rows on each intermediate rib','Photographic pattern / inferred completion',PHOTO,15,None,'Add15 paired rows as linked native definitions','Weathered lower marks; not a surveyed fastener schedule','rows')
    row('fastener_row_pitch','Rib fastener vertical pitch','Photograph-scaled / fitted repetition',PHOTO,1.58,.12,'Distribute15 pairs between retained rib endpoints','Model pitch follows available height and end insets')
    row('end_flange_width','End upright outer flange width','Drawing-raster scaled',DRAWING,'3.406 left /3.532 right',.35,'Replace narrow bars with3.4mm broad T flanges')
    row('end_upright_centres','End upright transverse centres','Drawing-raster scaled',DRAWING,'-7.758 /+8.074',.5,'Use symmetric-8.0/+8.0mm centres','Raster asymmetry does not establish physical asymmetry')
    row('end_upright_spacing','End upright centre-to-centre spacing','Drawing-raster scaled',DRAWING,15.832,1.0,'Move upright centres from13.4 to16.0mm apart')
    row('end_upright_projection','End upright external depth','Photograph-informed inference',DRAWING,None,None,'Retain1.05mm external projection; reconstruct native T section','No section drawing available')
    row('end_flange_thickness','End T outer-flange thickness','Inferred / printing-adjusted',PRINT,.30,None,'Replace rectangular bar with native0.30mm outer flange','R01 value is full solid bar depth, not a flange thickness')
    row('end_web_width','End T supporting-web width','Inferred / printing-adjusted',PRINT,.55,None,'Add narrower0.55mm attached web','R01 value is rectangular bar width')
    for j,target in enumerate([18.202,23.600,30.127,37.157],1):
        row('crossbar_z_'+str(j),'End cross-channel'+str(j)+' centre ARL','Drawing-raster scaled',DRAWING,target,.6,'Reposition channel centre to traced level')
        row('crossbar_height_'+str(j),'End cross-channel'+str(j)+' face height','Drawing-raster scaled',DRAWING,'0.6 to0.8' if j<4 else '1.5 to1.8',.3,'Use0.72mm lower /1.60mm upper channel envelope')
    row('crossbar_projection','End cross-channel external projection','Inferred section',DRAWING,None,None,'Use recessed0.70mm channel face behind1.05mm upright flanges')
    row('crossbar_return_thickness','End cross-channel edge thickness','Printing-adjusted',PRINT,.25,None,'Add true native return lips and a recessed web','R01 was a solid bar; exact prototype section unverified')
    row('main_leaf_half_length','Longest suspension leaf half-length','Photograph-scaled / endpoint inferred',PHOTO,8.5,1.0,'Shorten excessive11.6mm half-length to8.5mm')
    row('leaf_spans','Five spring leaf complete spans','Photograph-informed / inferred progression',PHOTO,None,None,'Shorten graduated leaves consistently with corrected main span','Lower-leaf endpoints and progression are inferred')
    row('leaf_width','Spring pack transverse width','R01 retained / inference',SOURCE,None,None,'Retain accepted2.3mm pack width')
    row('leaf_radius','Spring represented camber radius','R01 retained / inference',SOURCE,None,None,'Retain analytic35mm circular camber','Representation only; rigid cosmetic suspension')
    row('link_upper_offsets','Long-link upper pin X offsets from axle','Photograph-scaled',PHOTO,'-8.14 /+8.49',.8,'Replace single vertical hanger pin arrangement with±8.3mm upper axes')
    row('link_lower_offsets','Long-link lower pin X offsets from axle','Photograph-scaled',PHOTO,'-10.83 /+11.13',.8,'Add separate lower axes at±11.0mm')
    row('link_inclination','Long-link outward angle from vertical','Photograph-scaled / inferred fit',PHOTO,'Approximately30 to35',5,'Create outward-inclined links','Cosmetic only; no functional springing','degrees')
    row('link_upper_z','Long-link upper pin height ARL','Photograph-scaled / inferred attachment',PHOTO,'11.05 to11.10',.8,'Separate upper and lower pin datums; retain hidden mount','Raised slightly to retain robust upper attachment')
    row('link_lower_z','Long-link lower pin height ARL','Photograph-scaled / inference',PHOTO,'6.96 to7.26',.8,'Add lower eye at7.50mm ARL')
    row('link_face_width','Long-link strap horizontal face width','Photo-informed / printing-adjusted',PRINT,None,None,'Replace broad solid hanger with1.15mm slotted strap')
    row('link_strap_thickness','Long-link individual strap thickness','Printing-adjusted',PRINT,.45,None,'Use two0.45mm straps connected by native pin bosses')
    row('link_slot_width','Long-link horizontal slot width','Printing-adjusted',PRINT,.42,None,'Add real slot in native geometry','Physical opening requires print trial')
    row('leaf_seam_width','Spring shallow separation radial width','Printing-adjusted',PRINT,.16,None,'Add curved radial separation grooves','Not an air gap through the spring pack')
    row('leaf_seam_depth','Spring separation relief depth','Printing-adjusted',PRINT,.22,None,'Relieve front face only and preserve continuous rear pack')
    row('axlebox_cover_diameter','Axlebox circular cover diameter','R01 retained / source-derived',SOURCE,None,None,'Retain3.30mm circular cover')
    row('axlebox_head_diameter','Axlebox cover fastener diameter','Source-derived / printing-adjusted',AXLEBOX_SOURCE,None,None,'Restore six0.32mm circular heads','Exact prototype bolt size not resolved in photographs')
    row('axlebox_head_pitch_diameter','Axlebox cover fastener pitch diameter','Source-derived / inferred',AXLEBOX_SOURCE,None,None,'Place heads on2.84mm pitch circle','Not an explicitly dimensioned bolt schedule')
    row('axlebox_head_count','Axlebox cover fastener count','Source mesh observation',AXLEBOX_SOURCE,6,None,'Restore six-head pattern omitted in R01',unit='heads')
    row('lever_span','Visible-side brake lever horizontal span','Photograph-scaled',PHOTO,17.287,.7,'Extend lever from13.0 to17.3mm horizontal span','Opposite-side opposing arrangement remains inferred')
    row('lever_pivot_x','Visible-side brake lever lower endpoint X','Photograph-scaled',PHOTO,-5.313,.7,'Move lower endpoint toX-5.3mm','Exact hidden fulcrum construction unresolved')
    row('lever_pivot_z','Visible-side brake lever represented root/pivot Z','Photograph-scaled / partly obscured',PHOTO,5.834,.8,'Lower represented cosmetic root/pivot to5.85mm; add inferred narrow native attachment lug','Lower visible endpoint does not establish exact rotation axis; bracket outline and pin position inferred')
    row('lever_grip_z','Visible-side brake lever grip centre Z','Photograph-scaled',PHOTO,11.692,.8,'Set grip centre11.70mm above railhead','Photographic vertical scaling carries residual parallax and foreshortening')
    row('keeper_height','Visible-side handbrake keeper height','Photograph-scaled',PHOTO,5.186,.4,'Add5.0mm-high keeper')
    row('keeper_x','Visible-side handbrake keeper X centre','Photograph-scaled',PHOTO,8.923,.5,'Add keeper atX+8.9mm')
    row('keeper_width','Handbrake keeper outside width','Photo-informed / printing-adjusted',PRINT,1.25,None,'Add supported upright frame')
    row('keeper_slot_width','Handbrake keeper slot width','Printing-adjusted',PRINT,.45,None,'Add genuine0.45mm slot in separate keeper feature','Slot is backed by the structural solebar in assembled chassis')
    row('crossmember_width','Crossmember complete X width','R01 envelope retained',SOURCE,1.2,None,'Preserve1.2mm width')
    row('crossmember_height','Crossmember complete height','R01 envelope retained',SOURCE,1.5,None,'Preserve1.5mm height')
    row('crossmember_web','Crossmember supporting-web thickness','Printing-adjusted',PRINT,.45,None,'Replace full rectangular member with native I section')
    row('crossmember_flange','Crossmember flange thickness','Printing-adjusted',PRINT,.30,None,'Add0.30mm top and bottom flanges','R01 value is uninterrupted solid height, not flange thickness')
    row('solebar_flange_width','Solebar lower-flange width','R01 envelope retained',SOURCE,1.35,None,'Retain accepted channel envelope with explicit driving parameter')
    row('solebar_flange_thickness','Solebar lower-flange thickness','R01 envelope retained / printing choice',PRINT,.42,None,'Retain lower flange with explicit driving parameter')
    row('reservoir_length','Air reservoir overall length','R01 native envelope retained / inferred equipment form',SOURCE,18.0,None,'Replace retained18.0mm R01 native cylinder with domed-end construction','Not measured from original mesh or a dimensioned equipment drawing; end shapes and retaining details inferred')
    row('rod_length','Operating wire nominal rod length','CAD-derived / inferred end geometry',DRAWING,None,None,'Provide four separate0.5mm wire references','Not a surveyed prototype rod length; trim physically')
    row('wire_diameter','Separate wire stock diameter','Bought-material choice',PRINT,.50,None,'Use0.5mm wire for rods and grabs','Metal references are excluded from printed exports')
    row('wire_bore','Wire receiving bore diameter','Printing-adjusted fit allowance',PRINT,.60,None,'Retain0.6mm bores for0.5mm wire','Ream and confirm physical fit')
    row('grab_centres','Grab mounting centre separation','Photograph-informed model choice / CAD-derived',GRAB_SOURCE,10.8,None,'Provide four grabs at10.8mm mounting centres','Not a traced BR drawing dimension; wire cut length depends on bend radius and insertion depth')
    row('grab_standoff','Grab stem centreline stand-off','Assembly / inferred detail',PRINT,1.2,None,'Provide1.2mm stand-off from end-sheet plane')
    row('rod_station','Operating rod transverse station','Drawing-raster scaled',DRAWING,12.2,.6,'Locate two operating rod axes per end at±12.2mm')
    row('seal_roof_clearance','Added centre-seal to fixed-roof minimum clearance','Manufacturing adjustment',PRINT,None,None,'Shorten raised centre return to clear fixed-roof eave lip','0.20mm control is transverse clipping allowance; reported value is actual minimum B-rep distance')
    return rows


def wire_rows(m):
    return [
      {'part':'End operating rods','quantity':4,'material':'0.50mm metal wire/rod','wire_diameter_mm':fmt(m.values['wire_diameter']),
       'nominal_straight_length_mm':fmt(m.values['rod_length']),'mounting_centre_separation_mm':'Not applicable',
       'stand_off_mm':'Not applicable','receiving_bore_mm':fmt(m.values['wire_bore']),
       'location':'Two per end; Y=-12.2/+12.2mm; native Metal_OperatingRod_A/B_L/R',
       'cut_and_form_instruction':'Nominal model length23.508mm. Cut slightly long, trial-fit through brackets, then trim. No bend or exact prototype cut length established.',
       'evidence':'Drawing-raster rod stations; model-derived length;0.5mm stock and0.6mm bores are assembly choices',
       'physical_status':'Unprinted bought/formed part; length and fit require physical confirmation'},
      {'part':'End grab rails','quantity':4,'material':'0.50mm bent metal wire','wire_diameter_mm':fmt(m.values['wire_diameter']),
       'nominal_straight_length_mm':'10.800 visible stem centreline; not a blank cut length',
       'mounting_centre_separation_mm':fmt(m.values['grab_centres']),'stand_off_mm':fmt(m.values['grab_standoff']),
       'receiving_bore_mm':fmt(m.values['wire_bore']),
       'location':'Two per end; native Metal_GrabRail_A/B_L/R',
       'cut_and_form_instruction':'Form10.8mm between bend/mounting centres with1.2mm stem stand-off. Allow two insertion legs and bend radii when cutting stock; trim and form against physical model. Native square bends are reference geometry only.',
       'evidence':'VGA210633 end photograph informs model choice;10.8mm is a model mounting-centre dimension, not a quantitative trace;0.5mm stock and0.6mm bores are assembly choices',
       'physical_status':'Unprinted bought/formed part; all lengths nominal and require physical forming'},
    ]


def write_csv(path,rows):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader();writer.writerows(rows)


def main():
    candidates=[ROOT/'baseline/R01/CAD/VGA_Native_R01.FCStd',ROOT/'baseline/R01/VGA_Native_R01.FCStd',ROOT/'CAD/VGA_Native_R01.FCStd',ROOT.parent/'VGA_R01/CAD/VGA_Native_R01.FCStd']
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model',type=Path,default=ROOT/'CAD/VGA_Native_R02.FCStd')
    parser.add_argument('--baseline',type=Path,default=next((p for p in candidates if p.exists()),candidates[0]))
    args=parser.parse_args()
    paths=[args.baseline.resolve(),args.model.resolve()]
    before=[sha(p) for p in paths]
    docs=[]
    try:
        measurements=[]
        for path in paths:
            d=App.openDocument(str(path));docs.append(d)
            measurements.append(NativeMeasurements(d).collect())
        old,new=measurements
        rows=audit_rows(old,new)
        write_csv(ROOT/'guide/r02/detail_dimensional_audit.csv',rows)
        write_csv(ROOT/'guide/wire_details.csv',wire_rows(new))
        after=[sha(p) for p in paths]
        if after!=before:
            raise RuntimeError('An input file changed during read-only measurement')
        report={'units':'mm except explicitly labelled counts and degrees; OO1:76.2; railheadZ=0',
          'freecad_version':'.'.join(App.Version()[:3]),'source_script_sha256':sha(Path(__file__)),
          'baseline_path':str(paths[0]),'baseline_sha256':before[0],
          'model_path':str(paths[1]),'model_sha256':before[1],
          'input_files_unchanged':True,'method':'Saved native B-rep faces, analytic cylindrical axes/radii, transformed link shapes and section chords; no builder import, parameter assignment, recompute or document save.',
          'evidence_policy':'Stated VG001C principal dimensions govern the model. Fine details here are undimensioned drawing/photo traces, retained source features or explicit printing allowances. Estimates are not survey dimensions.',
          'baseline_actual':old.values,'r02_actual':new.values,'measurement_methods':new.methods,
          'audit_row_count':len(rows),'physical_fit_print_and_running_tested':False}
        p=ROOT/'validation/r02_detail_measurements.json';p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(json.dumps(report,indent=2),encoding='utf-8')
        print(json.dumps({'audit_rows':len(rows),'model_sha256':before[1],
          'input_files_unchanged':True,'key_actual_mm':{k:new.values[k] for k in ['rib_face_projection','rib_head_envelope','fastener_diameter','fastener_row_pitch','main_leaf_half_length','lever_pivot_z','rod_length','grab_centres','seal_roof_clearance']}},indent=2))
    finally:
        for d in reversed(docs):
            App.closeDocument(d.Name)


if __name__=='__main__':
    main()
