#!/usr/bin/env python3
"""Spot-measure actual native wall sections; no global minimum-wall claim."""
import argparse,json,sys,hashlib,math
from pathlib import Path
try:import FreeCAD as A
except ImportError:
    sys.path.insert(0,'/usr/lib/freecad/lib');import FreeCAD as A
import Part

def run(root):
    root=Path(root).resolve();f=root/'BR_BBA_R01.FCStd';d=A.openDocument(str(f));p=d.Parameters
    rows=[]
    def q(x):return float(getattr(p,x).Value)
    def line(name,obj,start,end,wanted,meaning):
        common=d.getObject(obj).Shape.common(Part.makeLine(A.Vector(*start),A.Vector(*end)))
        length=sum(e.Length for e in common.Edges)
        rows.append({'feature':name,'native_object':obj,'method':'Native BRep intersection with stated line; total solid chord','line_start_mm':start,'line_end_mm':end,'measured_mm':length,'expected_mm':wanted,'difference_mm':length-wanted,'status':'PASS' if abs(length-wanted)<.0001 else 'FAIL','meaning':meaning})
    z=q('SolebarTop');w=q('FrameWidth')
    line('Solebar vertical web','SolebarWebRA',[-10,w/2-2,14],[-10,w/2+1,14],q('SolebarWeb'),'Supported resin appearance web; whole solebar has separate flanges/stiffeners')
    line('End plate','EndUPlateB',[96,8,25],[101,8,25],q('EndWall'),'Plate between its reinforcing channels; source plate measured independently')
    line('Exterior lower end band','EndOuterLowerBandB',[95,0,22],[101,0,22],q('EndWall'),'Horizontal chord through the separately constructed sloping lower band; not a normal-thickness or works-gauge claim')
    left=d.getObject('EndUPlateA').Shape.BoundBox;right=d.getObject('EndUPlateB').Shape.BoundBox
    inside=right.XMin-left.XMax
    rows.append({'feature':'Vertical inboard load faces','measured_inside_length_mm':inside,'expected_mm':q('InsideLength'),'status':'PASS' if abs(inside-q('InsideLength'))<.0001 else 'FAIL','meaning':'The end load plates sit304mm inboard of each headstock at baseline and remain vertical.'})
    for tag,sign in [('A',-1),('B',1)]:
        hs=d.getObject('Headstock'+tag).Shape;bb=hs.BoundBox
        rows.append({'feature':'Headstock '+tag+' lower edge','measured_z_mm':bb.ZMin,'expected_mm':q('SolebarEndBottom'),'measured_depth_mm':bb.ZMax-bb.ZMin,'status':'PASS' if abs(bb.ZMin-q('SolebarEndBottom'))<.0001 else 'FAIL','meaning':'Corrected inferred lower outline; not an original works section dimension.'})
        points=[v.Point for v in d.getObject('EndPostWeb'+tag+'0').Shape.Vertexes]
        base=[v.x for v in points if abs(v.z-q('SolebarTop'))<.0001]
        top=[v.x for v in points if abs(v.z-q('OverallHeight'))<.0001]
        op=max if sign>0 else min
        slope=sign*(op(base)-op(top))
        rows.append({'feature':'End '+tag+' outboard upright taper','measured_inward_top_offset_mm':slope,'expected_mm':q('EndBaseDepth')-q('EndPostTopDepth'),'status':'PASS' if abs(slope-(q('EndBaseDepth')-q('EndPostTopDepth')))<.0001 else 'FAIL','meaning':'Outboard face tapers inward; the load-facing plate remains vertical.'})
        for side in ['L','R']:
            name='BufferRectangularBase'+tag+side;b=d.getObject(name).Shape.BoundBox
            enclosed=b.YMin>=bb.YMin-1e-7 and b.YMax<=bb.YMax+1e-7 and b.ZMin>=bb.ZMin-1e-7 and b.ZMax<=bb.ZMax+1e-7
            bolts=[]
            for o in d.Objects:
                if o.Name.startswith('BufferBolt'+tag+side):
                    c=o.Shape.CenterOfMass
                    bolts.append(hs.isInside(A.Vector(sign*(q('FrameLength')/2-q('HeadstockThickness')/2),c.y,c.z),1e-7,True))
            rows.append({'feature':name+' headstock support','base_yz_inside_headstock_outline':enclosed,'lower_edge_margin_mm':b.ZMin-bb.ZMin,'bolt_centres_in_actual_headstock_solid':bolts,'status':'PASS' if enclosed and len(bolts)==4 and all(bolts) else 'FAIL','meaning':'Actual rectangular flange outline and all four projected mounting-bolt centres lie on the headstock. Central spigot hole is intentional.'})
            fascia=d.getObject('Solebar'+side+tag).Shape
            distance=hs.distToShape(fascia)[0]
            slope=(q('SolebarBayBottom')-q('SolebarEndBottom'))/(.0557742782*q('FrameLength'))
            normal_expected=q('JointAllowance')/math.sqrt(1+slope*slope)
            xx=sign*(q('FrameLength')/2-q('HeadstockThickness')+.00001)
            yy=(1 if side=='R' else -1)*(q('FrameWidth')/2-q('SolebarFlangeWidth')+.35)
            ray=Part.makeLine(A.Vector(xx,yy,q('SolebarEndBottom')-.2),A.Vector(xx,yy,q('SolebarEndBottom')+3))
            flange_chord=fascia.common(ray);beam_chord=hs.common(ray)
            vertical_gap=min(v.Point.z for v in beam_chord.Vertexes)-max(v.Point.z for v in flange_chord.Vertexes)
            rows.append({'feature':'Headstock '+tag+' / solebar '+side+tag+' concealed joint',
                         'method':'Minimum native-solid distance plus vertical native line chords at the inboard headstock edge',
                         'measured_minimum_gap_mm':distance,'expected_slope_normal_gap_mm':normal_expected,
                         'measured_vertical_gap_mm':vertical_gap,'required_total_vertical_gap_mm':q('JointAllowance'),
                         'line_xy_mm':[xx,yy],
                         'status':'PASS' if abs(distance-normal_expected)<1e-6 and abs(vertical_gap-q('JointAllowance'))<1e-5 else 'FAIL',
                         'meaning':'The0.15mm TOTAL vertical gap above the sloping flange corresponds to a0.146013mm shortest normal gap. Lateral allowance is0.15mm PER SIDE. Physical fit NOT RUN.'})
        buffer=d.getObject('BufferAssembly'+tag+'R').Shape
        hose=d.getObject('HungAirHose'+tag).Shape
        hose_gap=buffer.distToShape(hose)[0]
        rows.append({'feature':'End '+tag+' buffer / hung hose separation',
                     'method':'Minimum distance between actual final native solids',
                     'measured_minimum_gap_mm':hose_gap,'required_minimum_gap_mm':.10,
                     'status':'PASS' if hose_gap>=.10-1e-6 else 'FAIL',
                     'meaning':'Indicative flexible hose moved0.30mm INBOARD; required0.10mm TOTAL geometric separation. A routing adjustment, not a prototype dimension or physical-fit claim.'})
    h=q('DeckHeight')
    line('Perforated deck cap between holes','DeckRibPerforatedMaster',[0,.575,h-1],[0,.575,h+.2],q('DeckRibWall'),'Clear cap land halfway between two perforation centres')
    # Across the socket centre the chord contains both remaining transverse
    # walls. Each equals half the total for this centred circular pilot.
    ymid=(q('FrameWidth')+q('ExtremeWidth'))/4
    yinner=q('FrameWidth')/2;youter=q('ExtremeWidth')/2
    socket=d.getObject('StakeSocketR').Shape
    section=socket.common(Part.makeLine(A.Vector(0,yinner-.2,z-.5),A.Vector(0,youter+.2,z-.5)))
    lengths=sorted(e.Length for e in section.Edges)
    expected=(youter-yinner-q('StanchionSocketBore'))/2
    rows.append({'feature':'Stake socket transverse walls','native_object':'StakeSocketR','method':'Native transverse centreline chord, both walls separately','measured_wall_lengths_mm':lengths,'expected_each_mm':expected,'pilot_diameter_mm':q('StanchionSocketBore'),'status':'PASS' if len(lengths)==2 and all(abs(v-expected)<.0001 for v in lengths) and min(lengths)>=.30 else 'FAIL','meaning':'0.65mm pilot replaces1.00mm bore to retain at least0.30mm here. No installed tall stakes.'})
    # Functional stack measured on saved primitive surfaces, not an illustrated
    # screw approximation or a nominal property alone.
    for tag in ['A','B']:
        bush=d.getObject('ShoulderedBush'+tag).Shape.optimalBoundingBox()
        washer=d.getObject('PivotWasher'+tag).Shape.optimalBoundingBox()
        bogie=d.getObject('FBT6_Bolster').Shape.optimalBoundingBox()
        gap=bogie.ZMin-washer.ZMax
        rows.append({'feature':'Pivot '+tag+' retained axial freedom','bush_lower_z_mm':bush.ZMin,'washer_top_z_mm':washer.ZMax,'bogie_underside_z_mm':bogie.ZMin,'measured_gap_mm':gap,'expected_mm':q('PivotAxialPlay'),'status':'PASS' if abs(gap-q('PivotAxialPlay'))<.0001 and abs(bush.ZMin-washer.ZMax)<.0001 else 'FAIL','meaning':'Washer clamps against shoulder end; nominal gap is TOTAL axial movement. Cured material and screw tightening NOT RUN.'})
    r={'status':'PASS' if all(x['status']=='PASS' for x in rows) else 'FAIL','source_sha256':hashlib.sha256(f.read_bytes()).hexdigest(),'checks':rows,'coverage':'Named spot sections only; not an exhaustive minimum-thickness field. Fine supported details and helix wire sizes are additionally listed in manufacturing_schedule.csv.','physical_strength_and_fit':'NOT RUN'}
    (root/'records/section_measurements.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
    return r
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--root',default=str(Path(__file__).resolve().parents[1]));a=ap.parse_args();run(a.root)
