# Fleet migration native readback

The one-off migration smoke used the pinned FreeCAD 1.1.4 runtime. The report binds each input to its historical
native master SHA-256. Log paths in the summary are relative to this directory. The source digest retains the
identity of the original, local report. The smoke opens and recomputes only. It supplies no geometry acceptance,
manufacturing acceptance or physical validation.

SPA and BBA have separate verification records. Of 23 other native masters, 19 passed the smoke. OCA and OTA-C
contain serialized Python proxy records, so safe preflight blocked them. VBB and VCA opened with their saved
inventories and exceeded the 300-second recompute limit.
