# Engineering guide and artwork sources

The editable guide inputs are `Guide_facts.json`, `Manufacturing_notes.json` and the linked native CAD views. The commands below run from the package root. Guide generation needs Python 3 with ReportLab and Pillow. The vector artwork generator uses Pycairo and the installed Nimbus Sans Narrow Bold font. The exported white paths work independently of the font.

```bash
python3 source/build_manufacturing.py . records/native_manifest.json --notes docs/Manufacturing_notes.json
python3 source/build_guide.py . docs/Guide_facts.json docs/BR_BAA_R01_Engineering_Guide.pdf --qa records/guide_layout.json
python3 source/build_lettering.py artwork --qa records/artwork_verification.json
```

The booklet uses PDF Helvetica and Helvetica Bold, with Rail Blue and Flame Red working colours for the layout. Working colours identify the document. Use the separate prototype record for the wagon's historical finish and colour evidence.

The 3MF layouts carry geometry. Check the machine envelope, actual support and material behaviour in the relevant slicer before preparing a print.
