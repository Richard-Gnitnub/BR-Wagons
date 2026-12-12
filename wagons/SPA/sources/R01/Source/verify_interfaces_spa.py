#!/usr/bin/env python3
"""Check nominal static interfaces directly on a reopened BR SPA R01 master."""
import argparse
from itertools import product
import hashlib
import json
from pathlib import Path

import FreeCAD as App

ROOT = Path(__file__).resolve().parents[1]
AZIMUTH = App.Vector(0,0,1)
VOLUME_EPS = 1e-5


def collision(first, second):
    """Interference is positive common volume. Contact is allowed."""
    if not first.BoundBox.intersect(second.BoundBox):
        return 0.0
    return first.common(second).Volume


def run(root):
    path = root/"BR_SPA_R01.FCStd"
    doc = App.openDocument(str(path))
    doc.recompute()
    dims = doc.getObject("Dims")
    checks = []

    def record(check, passed, **evidence):
        checks.append(dict(check=check,status="PASS" if passed else "FAIL",**evidence))

    def shape(name):
        return doc.getObject(name).Shape

    def number(name):
        return float(dims.get(name))

    def volumes(src, names):
        return {n:collision(src,shape(n)) for n in names}

    for end, sign in (("A",-1),("B",1)):
        wheel = shape("Wheelset"+end)
        frame = ["DeckSolebarAssembly", "BrakeCarrier"+end]
        frame.extend("Carrier"+end+side for side in "LR")
        clearance = {n:wheel.distToShape(shape(n))[0] for n in frame}
        overlap = volumes(wheel,frame)
        record("wheelset "+end+" running envelope",max(overlap.values())<=VOLUME_EPS,
               intersection_mm3=overlap,gaps_mm=clearance)
        for side in "LR":
            name = end+side
            cup = shape("BrassCup"+name)
            axle_point = shape("Point"+name)
            carrier = shape("Carrier"+name)
            d = cup.distToShape(axle_point)[0]
            axle_overlap = collision(cup,axle_point)
            cup_overlap = collision(cup,carrier)
            fit = number("BearingHole")-2.0
            record("bearing and pinpoint seat "+name,max(axle_overlap,cup_overlap)<=VOLUME_EPS and d<=0.03 and fit>0,
                   bearing_radial_clearance_mm=fit/2,point_to_seat_mm=d,
                   bearing_carrier_overlap_mm3=cup_overlap,point_seat_overlap_mm3=axle_overlap)
        rotor = shape("AxleBrakeDisc"+end)
        caliper = shape("BrakeCarrier"+end)
        d = rotor.distToShape(caliper)[0]
        overlap = collision(rotor,caliper)
        record("rotor to static calliper "+end,d>0.03 and overlap<=VOLUME_EPS,
               clearance_mm=d,intersection_mm3=overlap)

    for end, sign in (("A",-1),("B",1)):
        arm = shape("PocketCarrier"+end)
        gauge = shape("CouplerGauge"+end)
        pivot = App.Vector(sign*number("PivotX"),0,0)
        static = ["DeckSolebarAssembly","FixedEnd"+end,"CouplerMount"+end]
        static.extend("Buffer"+end+side for side in "LR")
        max_interference = {}
        for label, src in (("arm",arm),("coupling head reference",gauge)):
            high = 0.0
            high_angle = None
            high_part = None
            for yaw in range(-15,16):
                swung = src.copy()
                swung.rotate(pivot,AZIMUTH,yaw)
                for name, value in volumes(swung,static).items():
                    if value > high:
                        high, high_angle, high_part = value, yaw, name
            max_interference[label] = dict(volume_mm3=high,yaw_degrees=high_angle,part=high_part)
        record("coupling clearance "+end+" sampled planar yaw",
               all(v["volume_mm3"]<=VOLUME_EPS for v in max_interference.values()),
               range_degrees=[-15,15],step_degrees=1,worst=max_interference)

    buffer_boxes = [shape("BufferHead"+end+side).BoundBox for end,side in product("AB","LR")]
    span = max(bb.XMax for bb in buffer_boxes)-min(bb.XMin for bb in buffer_boxes)
    offsets = [((bb.YMax+bb.YMin)/2,(bb.ZMax+bb.ZMin)/2) for bb in buffer_boxes]
    ctc = [abs(offsets[i][0]-offsets[i+1][0]) for i in (0,2)]
    h = [z for _,z in offsets]
    record("buffer head alignment",
           abs(span-number("LengthOverBuffers"))<0.01 and all(abs(c-number("BufferSpacing"))<0.01 for c in ctc)
           and all(abs(z-number("BufferZ"))<0.01 for z in h),
           buffer_face_span_mm=span,centre_spacing_by_end_mm=ctc,centre_heights_mm=h)

    load = shape("PlateLoad")
    deck = shape("DeckSolebarAssembly")
    contacts = ["FixedEndA","FixedEndB"]
    contacts.extend("Dropside"+side+str(i) for side,i in product("LR",range(1,4)))
    cargo_interference = volumes(load,contacts)
    cargo_interference["DeckSolebarAssembly"] = collision(load,deck)
    radial_fit = number("LoadClearance")/2
    pegs = [shape("LoadPeg"+str(i)).BoundBox for i in (0,1)]
    depth = [number("FloorTop")-peg.ZMin for peg in pegs]
    record("steel load seating (plugs removed)",
           max(cargo_interference.values())<=VOLUME_EPS and radial_fit>0 and all(x>0.5 for x in depth),
           overlap_mm3=cargo_interference, peg_engagement_mm=depth, nominal_radial_play_mm=radial_fit,
           nominal_rigid_retention="Two blind locators resist plan translation. Gravity-seated stack is removed by lifting.")

    result = dict(status="PASS" if all(r["status"]=="PASS" for r in checks) else "FAIL",
                  native_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),checks=checks,
                  geometry="Exact nominal positive-volume intersection, with a discrete coupling yaw sweep.",
                  physical_trials="NOT RUN")
    (root/"records"/"static_interfaces.json").write_text(json.dumps(result,indent=2)+"\n")
    App.closeDocument(doc.Name)
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root",type=Path,default=ROOT)
    args = ap.parse_args()
    result = run(args.root)
    print(json.dumps({**result,"checks":[c for c in result["checks"] if c["status"]=="FAIL"]},indent=2))
    return 0 if result["status"]=="PASS" else 1


if __name__=="__main__":
    raise SystemExit(main())
