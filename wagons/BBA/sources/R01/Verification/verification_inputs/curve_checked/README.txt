MEASURED CURVE INPUT — NOT THE FINAL PRODUCTION MODEL

Open, edit, manufacture and export the main ../../BR_BBA_R01.FCStd master.
The FCStd in this directory is the exact saved input used for the complete
35-state curve sweep. A later hidden headstock relief and hose-route correction
is verified by an explicit targeted amendment; these two files are not claimed
to be byte-identical.

Measured input SHA-256:
2114a7acc4cb50824702006d95ecee008730b0c79a5f2162e92ecd7ce922137b
Final delivery master SHA-256:
dd1ba7d49fc42bbd40e1fe0bda1c61d8c1cb1662269263206383cc319cba8995

The matching component manifest, exact executed verifier source and completed
checkpoint are included. SHA256SUMS.txt covers those four inputs. The measured
configuration had already received the corrected headstock depth, end
structures/fittings and rectangular buffer bases. Only the later concealed
flange relief and 0.30 mm inboard hose routing separate it from the final master.

The checkpoint contains 35 native bogie-yaw states, 10 coupling states, two
service-tool probes and the wheel/disc interface distances. Physical printing,
fitting and running remain NOT RUN. curve_assessment_executed.py is an archive
of the actual code used; use the current source/ entry points for normal work.

From the project root, replay the supplied evidence without external files:

  /usr/bin/python3 source/verify_curve_amendment.py --project .
  /usr/bin/python3 source/finish_curve_assessment.py --project .

The first compares native moving/buffer geometry and articulation controls,
proves that the headstocks only lose material within the relevant scope, and
freshly excludes both relocated hoses from conservative continuous-angle and
service envelopes. It reads saved BREP members and recorded link placements;
no complete FreeCAD document is opened. The result is written to
records/curve_scope_equivalence.json with a targeted-amendment schema.

The second verifies the measured native, manifest, executed-source and
checkpoint hashes, then repeats the 24 buffer scenarios using the four supplied
native VBA extracts. Omitting --vba-donor correctly records that the original
full VBA donor is not re-read during replay. If that donor is available, add:

  --vba-donor /absolute/path/to/VBA_R01.FCStd

The separate conditional 14.22 mm No.17 assessment uses the delivered BBA buffer
BREP members saved in the FCStd archive and supplied VBA BREP extracts:

  /usr/bin/python3 source/assess_kadee_gap.py --project .

For a completely fresh sweep of the main model, run current
source/curve_assessment.py. Replaying a frozen checkpoint is not a fresh
measurement of modified geometry. Any further revision needs renewed relevant
checks; the limited amendment does not authorise arbitrary geometric changes.
