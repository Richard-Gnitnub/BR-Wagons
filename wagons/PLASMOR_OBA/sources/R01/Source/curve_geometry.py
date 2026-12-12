"""Independent planar geometry for a rigid two-axle wagon; not a running certification.
All arguments are model millimetres. Axle centres lie on a circular track centreline.
Coupling pair: identical wagons, freely pivoting straight couplers meeting at midspan.
"""
import argparse, json, math

def assess(radius, wheelbase, body_length, body_width, buffer_length, buffer_centres,
           buffer_radius, coupling_pivot_x, coupler_reach):
    a=wheelbase/2
    h=math.sqrt(radius*radius-a*a)
    p=coupling_pivot_x
    l=coupler_reach
    beta=math.atan2(p,h)+math.asin(l/math.hypot(h,p))
    d=buffer_length/2
    b=buffer_centres/2
    return {
      "radius_mm":radius,
      "centre_inward_sweep_mm":radius-h,
      "axle_attack_angle_deg":math.degrees(math.asin(a/radius)),
      "body_end_centre_outward_sweep_mm":math.hypot(body_length/2,h)-radius,
      "outer_body_corner_radius_mm":math.hypot(body_length/2,h+body_width/2),
      "outer_corner_extra_beyond_straight_body_side_mm":math.hypot(body_length/2,h+body_width/2)-radius-body_width/2,
      "coupler_yaw_each_deg":math.degrees(beta),
      "relative_wagon_yaw_deg":2*math.degrees(beta),
      "inner_buffer_centre_face_gap_mm":2*((p-d)*math.cos(beta)+l-b*math.sin(beta)),
      "conservative_inner_buffer_edge_gap_mm":2*((p-d)*math.cos(beta)+l-(b+buffer_radius)*math.sin(beta)),
      "inner_body_corner_longitudinal_gap_mm":2*((p-body_length/2)*math.cos(beta)+l-body_width/2*math.sin(beta)),
      "assessment_scope":"Exact idealised planar locus; buffer edge test is conservative. NOT RUN: physical running, flange contact, coupling head articulation, transitions, reverse curves, grades, track tolerances."
    }

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    for name,default in [("wheelbase",83.0),("body_length",137.25),("body_width",35.0),("buffer_length",153.25),("buffer_centres",22.0),("buffer_radius",2.5),("coupling_pivot_x",62.025),("coupler_reach",17.71)]:
        ap.add_argument('--'+name.replace('_','-'),type=float,default=default)
    ap.add_argument('--output',default='curve_geometry_provisional.json')
    args=vars(ap.parse_args()); out=args.pop('output')
    data={"input_status":"PROVISIONAL demonstration; replace all geometry except confirmed wheelbase/headstock length with delivered CAD measurements", "inputs_mm":args,
      "equations":{"h":"sqrt(R^2-(WB/2)^2)","beta":"atan(p/h)+asin(l/sqrt(h^2+p^2))", "inner_buffer_edge_gap":"2*((p-Lbuffer/2)*cos(beta)+l-(buffer_half_spacing+head_radius)*sin(beta))"},
      "results":[assess(r,**args) for r in (505,600,900,1200)]}
    with open(out,'w') as f: json.dump(data,f,indent=2)
    print(json.dumps(data,indent=2))
