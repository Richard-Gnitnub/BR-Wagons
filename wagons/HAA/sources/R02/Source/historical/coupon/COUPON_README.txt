HAA RESIN COUPON R01
Supplement to the HAA model. All dimensions in millimetres.

Purpose
Print this small two-part coupon in the same resin, layer profile, orientation
and post-cure process planned for the HAA. It tests joint clearance and fine
feature survival. No print or physical test has been carried out here.

Files
HAA_Resin_Coupon_R01.FCStd: editable native master.
Coupon_Receiver.stl: 36 x 20 mm plate with through sockets and fine features.
Coupon_Male_Gauge.stl: single 3 x 2 mm tab with an 8 x 6 mm handle.
coupon_validation.json: actual CAD, edit, reopen and mesh checks.
build_resin_coupon.py: reproducible builder; ordinary edits do not need it.

Feature map
Look down on the plate, with the three holes nearest you (low Y) and the
three walls furthest away (high Y). X increases from left to right.

Through sockets at Y=5, X=6/16/26:
  A: one marker dot; 3.20 x 2.20; 0.10 clearance PER SIDE.
  B: two marker dots; 3.30 x 2.30; 0.15 clearance PER SIDE.
  C: three marker dots; 3.40 x 2.40; 0.20 clearance PER SIDE.
Use the same male gauge in each socket independently. The gauge tab is
nominally 3.00 x 2.00 with 3.00 depth. The handle stops on the plate.
Clearance is added to both sides of each dimension, not just once overall.
This coupon checks X/Y clearance. Its gauge has 3.00 mm engagement length;
the wagon's locating tabs have 1.20 mm exposed engagement. A successful
coupon fit does not qualify the final body/socket engagement or bearing fit.

U-grabs at Y=11, from left to right:
  A 0.25 diameter, B 0.30, C 0.35, D 0.40.
  All have 3.00 centre-to-centre span and 3.00 crossbar-centre height
  above the plate. Ends have rounded joints. Test removal and handling.

Rivets on the right at X=33, from near to far (Y=4/8/12):
  A 0.20 diameter, B 0.25, C 0.30; all 0.12 high above the plate.

Walls at the rear, starting X=2/12/22, Y=16:
  A 0.60 thick, B 0.80, C 1.00; each 8.00 long and 4.00 high.

Printing and interpretation
STL does not declare units: import in millimetres at 100% scale.
Import the two STLs as independent physical parts. The STLs retain their
assembly coordinates: the male tab extends below Z=0. Place/tilt/support
them in PreForm; the files are geometry, not a prepared print job.
Protect the test features from support contact if the intended test is
feature resolution. Keep supports on the underside or the gauge handle.
Inspect and test after the resin manufacturer's full wash and cure cycle.
Record resin, layer height, orientation, support contact and cure conditions.
Record which sockets slide freely, hold gently or bind; do not force them.
Measure the printed tab and sockets, since cure and exposure can affect both.
Record which grabs survive support removal, cleaning and gentle handling.
Check whether rivets remain distinct after primer and paint.

Editing
Open the FCStd and edit the values in column B of Parameters. The saved
native features recompute normally in standard FreeCAD. Assembly and
exploded presentations use App::Links to those same definitions.
The exploded presentation moves the male gauge by ExplodeGap only; it does
not change joint geometry. Show Assembled_View to inspect the first socket.
Keep other sources hidden. There are no external document dependencies or
custom Python feature proxies.

Verification performed
Both physical parts are valid single native solids.
Four native parameter changes altered geometry; both arrangements followed.
Baseline values/volumes restored, then FCStd saved, closed and reopened.
No positive assembly overlap. Both actual STL files reimport as closed solids.
Meshes use 0.005 mm absolute linear deflection and 2 degrees angular deflection.
FreeCAD 1.0.0 / Open CASCADE 7.8.1. Headless GUI view inspection not performed.
No PreForm slicing, physical printing, fit or strength claim is made.

Rebuild
Tested in the supplied environment with:
  /usr/bin/python3 build_resin_coupon.py
Uses installed standard FreeCAD Python modules; the fallback Debian library
path is included in the script. Run inside FreeCAD or adapt that import path
on other systems. No third-party workbench is required for saved editing.
The builder writes beside itself in the extracted coupon/ directory; it does
not depend on the original workspace. In FreeCAD's Python console, use runpy
so that the builder receives its own filename and output location:
  import runpy
  runpy.run_path('/path/to/coupon/build_resin_coupon.py', run_name='__main__')
Replace that example path with the extracted builder's actual location.
