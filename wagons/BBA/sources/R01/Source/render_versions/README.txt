RENDER EXECUTION PROVENANCE

render_bba_44051a0.py is the exact earlier program that produced retained landscape views. Its SHA-256 is recorded per view. Keep it for traceability; use source/render_bba.py for new render runs.

The earlier automatic sensor fit clipped the two portrait end views. Those views are superseded and rerendered with the current program, which explicitly selects horizontal sensor fit and checks silhouette margins. Retained landscape views were correctly framed. No native geometry changed.

To reproduce a retained landscape view with the historical program, run from the project root, supplying --root . explicitly, for example:
/usr/bin/python3 source/render_versions/render_bba_44051a0.py --root . --views assembled --cache /tmp/br_bba_r01_historical_render

Do not use this historical program for the end views. It is not the main regeneration source.
