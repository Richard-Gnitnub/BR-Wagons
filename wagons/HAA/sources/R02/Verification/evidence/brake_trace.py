"""Reproduce the R02 HAA photographic brake and side-lap checks.

This is a scaled interpretation, not a measured drawing. Pixel selections are
manual. The LTSV focal length estimates retain native camera EXIF and assume a
full-width resize from 3456 to 2400 pixels. Principal point and feature depth
remain uncertain. Y=0 is the near axle-cap datum plane, not wagon centreline.
"""

from pathlib import Path
import json
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def line(p, q):
    return np.cross(np.r_[p, 1.], np.r_[q, 1.])


def project_landmarks(R, Ki, camera, points, z_shift=0.0):
    result = {}
    for label, xy in points.items():
        ray = R.T @ Ki @ np.r_[xy, 1.]
        positions = {}
        for depth in (-1.5, 0.0, 1.5):
            xyz = camera + (depth-camera[1])/ray[1]*ray
            xyz[2] += z_shift
            positions[str(depth)] = [round(float(v), 4) for v in xyz]
        result[label] = {"pixel": xy, "xyz_by_relative_depth_mm": positions}
    return result


def ltsv(photo_id, focal_mm, rim, axles, landmarks, seam_x):
    focal_px = focal_mm*3954.233409610984/25.4*2400/3456
    K = np.array([[focal_px, 0, 1200], [0, focal_px, 800], [0, 0, 1.]])
    Ki = np.linalg.inv(K)
    vp = np.cross(line(*rim), line(*axles))
    vp /= vp[2]
    rx = Ki @ vp
    rx /= np.linalg.norm(rx)
    vpz = np.array([1200, 800-focal_px*focal_px/(vp[1]-800), 1.])
    rz = Ki @ vpz
    rz /= np.linalg.norm(rz)
    if rz[1] > 0:
        rz = -rz
    R = np.column_stack((rx, np.cross(rz, rx), rz))
    q1 = Ki @ np.r_[axles[0], 1.]
    q2 = Ki @ np.r_[axles[1], 1.]
    a, _ = np.linalg.lstsq(np.column_stack((q1, -q2)), -rx*73, rcond=None)[0]
    translation = a*q1 + rx*36.5 - rz*6.25
    camera = -R.T @ translation
    # Separate 1D rectification on the actual upper-rim plane. This uses the
    # accepted 100 mm body length, avoiding lateral parallax from axle caps.
    left, right = rim[0][0], rim[1][0]
    A = 100/(1/(vp[0]-right)-1/(vp[0]-left))
    B = -50-A/(vp[0]-left)
    return {
        "source_page": f"https://www.ltsv.com/rd/photo_view.php?id={photo_id}&size=XL",
        "source_image": f"https://www.ltsv.com/rd/photos_extra_large/9/{photo_id}X.jpg",
        "image_local": f"research/r02/ltsv_{photo_id}_XL.jpg",
        "focal_mm_exif": focal_mm,
        "focal_px_estimate": float(focal_px),
        "image_size": [2400, 1600],
        "principal_point_assumed_px": [1200, 800],
        "rim_points_px": rim,
        "axle_centres_px": axles,
        "longitudinal_vanishing_point_px": vp[:2].tolist(),
        "vertical_vanishing_point_px": vpz[:2].tolist(),
        "camera_model_mm": camera.tolist(),
        "landmarks": project_landmarks(R, Ki, camera, landmarks),
        "upper_lap_top_x_px": seam_x,
        "upper_lap_x_model_mm_100mm_rim": [round(float(A/(vp[0]-x)+B), 3) for x in seam_x],
    }


evidence = {
    "status": "Photographic engineering interpretation; no exact brake drawing obtained.",
    "units": "model millimetres at 1:76.2",
    "datum": "X midpoint of the 73 mm wheelbase, Z rail datum with axle centre 6.25 mm. Trace Y is relative to near axle caps, not CAD centreline.",
    "sources": {
        "user_profile": "https://www.ltsv.com/w_profile_007.php",
        "migrated_profile": "https://www.ltsv.com/rd/profile_detail.php?id=7",
        "additional_topology_check_9352": "https://www.ltsv.com/rd/photo_view.php?id=9352&size=XL",
        "additional_topology_check_9338": "https://www.ltsv.com/rd/photo_view.php?id=9338&size=XL",
    },
}

evidence["ltsv_9343"] = ltsv(
    9343, 18.0, [[475,355],[2145,452]], [[718,1046],[1929,997]],
    {"left_hanger_apex":[1158,1042], "handbrake_fulcrum":[1585,1025],
     "low_dogleg_end":[1715,1019], "rack_contact":[2085,889],
     "handle_tip":[2132,888], "rack_top":[2084,867], "rack_bottom":[2080,1035],
     "central_broad_member_left":[1158,1090], "central_broad_member_right":[1555,985]},
    [1077,1313,1535,1740],
)
evidence["ltsv_9345"] = ltsv(
    9345, 25.0, [[415,465],[2170,540]], [[681,1173],[1950,1116]],
    {"handbrake_fulcrum":[1590,1143], "low_dogleg_end":[1714,1140],
     "rack_contact":[2110,1002], "handle_tip":[2165,1000]},
    [1045,1287,1518,1732],
)

calibration = next(p for p in (HERE/"trace_evidence.json", HERE.parent/"trace_evidence.json", ROOT/"research/trace_evidence.json") if p.is_file())
j = json.loads(calibration.read_text())["photo_354966"]
f = j["focal_px_at_1800_width"]
K = np.array([[f,0,900],[0,f,600],[0,0,1.]])
Ki = np.linalg.inv(K)
rx = Ki @ np.r_[j["longitudinal_vanishing_point_px"],1.]
rx /= np.linalg.norm(rx)
rz = Ki @ np.r_[j["vertical_vanishing_point_px"],1.]
rz /= np.linalg.norm(rz)
if rz[1] > 0:
    rz = -rz
R = np.column_stack((rx,np.cross(rz,rx),rz))
evidence["nwpg_354966"] = {
    "image_local": "research/nwpg_354966_view.jpg",
    "calibration_source": "research/trace_evidence.json, photo_354966",
    "image_size": [1800,1200],
    "z_shift_mm": -0.75,
    "z_shift_reason": "Original trace used axle Z7.0; current CAD uses Z6.25.",
    "landmarks": project_landmarks(R, Ki, np.array(j["camera_model_mm"]), {
        "handbrake_fulcrum":[1342,932], "low_dogleg_end":[1445,946],
        "rising_run_end":[1720,821], "rack_contact":[1750,822],
        "handle_tip":[1788,826], "central_broad_member_left":[918,980],
        "central_broad_member_right":[1305,900],
    }, z_shift=-0.75),
}

evidence["recommended_native_controls"] = {
    "handbrake_path_xz": [[13.5,6.0],[21.5,5.5],[47.8,13.0],[51.5,13.0]],
    "rack_x": 48.0, "rack_z_extent": [4.0,14.5],
    "handbrake_longitudinal_span": 38.0,
    "R01_longitudinal_span": 48.5,
    "span_reduction_percent": round((48.5-38)/48.5*100,1),
    "visible_flat_bar_width_estimate": [0.9,1.2],
    "bar_thickness_status": "Y thickness is not measured by these views. Retained printable thickness is manufacturing allowance.",
    "main_v_hangers_x": [-13.5,13.5],
    "v_hanger_apex_z": 6.0,
    "v_hanger_half_spread_top": [3.0,3.5],
    "v_hanger_top_z": "Attach to underside of accepted solebar; modest horizontal crossbrace is visible.",
    "central_broad_member_xz": [[-13.0,3.6],[11.5,8.0]],
    "central_broad_member_width": 1.1,
    "central_broad_member_depth": "Near V-hanger plane or just inboard; CAD |Y| about14..15 is an interpretation, not measured.",
    "upper_four_laps_x": [-20.2,-6.7,6.7,20.2],
}
evidence["uncertainties"] = [
    "Handbrake topology and offset fulcrum are clear. Typical estimated uncertainty about1.5 mm in X and0.8 mm in Z, not a formal confidence interval.",
    "Rack extent is approximate and its attachment may use a small explicit printing allowance.",
    "The LTSV image bottom copyright strip/crop and unknown principal point affect camera calibration. Rim/axle pixel picks, lens distortion and depth offsets also remain.",
    "All visible outer levers in these views point image-right, consistent with opposed handbrakes on opposite sides. Same-wagon opposite-side verification remains incomplete.",
    "The separate central broad strip must not become the outer handbrake. Its apparent inclination differs in9345; exact articulation, depth and mechanical identity remain unresolved.",
    "Four upper seam locations are rectified on accepted100 mm rim length; about1 mm uncertainty. Symmetric controls are an engineering regularisation.",
    "Photo-derived improvement does not establish printer-specific strength, support removal, wheel fit or running performance.",
]

destination = HERE/"brake_trace.json"
destination.write_text(json.dumps(evidence,indent=2)+"\n")
print(destination)

