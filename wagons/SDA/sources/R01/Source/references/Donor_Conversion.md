# Donor conversion

The verified SPA R01 release supplied the editable FreeCAD master. The BDA R01 release supplied fitting geometry and comparison data. The source folder contains a byte-identical SPA input master and the part manifest needed to run the builder. The builder never saves to that input.

| Input | SHA-256 |
| --- | --- |
| BR_SPA_R01_Complete_Project.zip | `ef9444ec6f05d915c7b2bcda2b93cd94c0d7a6dd5dea2b5d1e65967c28d46d22` |
| BR_SPA_R01.FCStd | `c8ccf385ea514bd70ee6b80444c250650df4e2b2186fd5860524b512d660f95d` |
| BR_BDA_R01_Complete_Project.zip | `bded19570099eaec49b3bb904bfb9ce5e9ad088431f9e9e4770bd743c77f251d` |
| BR_BDA_R01.FCStd | `6e4c6a419ee689b62e20d7fd31eeca04d205b7aa79e0874c131d50c48d042985` |
| BR_3D_Modelling_Reference_Pack_R01.zip | `477af3d26c9b9b18b85e92f4216fdfbd4ebb7a430db7e379c15dab45f8bdb2ce` |

## SPA reuse

- Retained the native floor blank and solebar construction, crossmembers, fixed ends and headstocks, buffers, 82.940 mm rigid axle spacing, suspension and bearing carrier assemblies, disc-brake and air equipment, hand levers and the adjustable coupling carriers.
- Removed all six dropsides, four dividing posts, the SPA door spring and catch representations, their deck recesses, SPA lettering and the old plate-load and peg interfaces.
- Preserved the four end-tab cuts in the deck. Added six blind bolster key seats and low deck edge stubs. The stubs approximate the projections in the SD001A elevation and visible remnants in the photograph. Their exact relationship with former hinges, lash points and spring brackets remains open.
- The underlying SPA deck survives. The SPA arrangement of two timber battens and the decorative raised texture on the display model would interfere with the SDA seat treatment or imply unverified surface details. The SDA model uses a plain structural deck surface and the low projections. The photograph obscures much of the loaded deck.
- Retained the verified fixed end width of 33.520 mm as built. The diagram quotes 2,555 mm overall, giving 33.530 mm in OO. Actual end height is 25.112 mm at the cap of the SPA donor. SD001A quotes 25.092 mm. The 0.020 mm difference comes from the donor's cap allowance.

## BDA fitting comparison

| Feature measured or read | BDA R01 comparison | SDA implementation |
| --- | --- | --- |
| Cross bolster | 33.561 mm across, 4.10 mm fore and aft, 4.829 mm nominal rise | 31.234 mm across from SD001A. Reused 4.10 mm section width. Shorter deck-mount stack, 2.65 mm rise inferred from diagram and photo |
| Bolster profile | Timber cap, 2.20 mm runner, 3.30 mm flange, end bolt groups | Same section pattern and bolt grouping, rebuilt as native editable features with the SDA deck seat |
| BDA peg interface | Ø0.95 mm pin, 0.17 mm total diametral allowance, integral ferrules | Reused pin, allowance and ferrule strategy. Peg engagement shortened to 1.18 mm for SDA |
| Stanchion | Tapered upright, 0.84 mm thickness, widened foot | Adapted section and toe. Set crown 32.336 mm above rail to SD001A. The outer toe is offset to represent the clear spread while keeping the socket inside the 31.234 mm beam |
| Removable load | Separate BDA-specific load | New single lift-out slab pack on three relieved packing seats with two diagonal pins |

The loaded and unloaded arrangements use the same bolsters and six removable posts. The top pale slab edges and the faded solebar graphics are painting references in the display model. The photograph shows worn and irregular marks, which the model approximates with patches and a reconstructed identity board.

[SPA R01 release](https://chatgpt.com/library?file_id=libfile_fde3_f-e061ca700580819191c035229f6bd526_70bf8b2512dc8191ac3bdbde9b4d5fe7&account_id=personal) · [BDA R01 release](https://chatgpt.com/library?file_id=libfile_fde3_f-03e9e92637f881919c323e0cdddbe035_70bf8b2512dc8191ac3bdbde9b4d5fe7&account_id=personal) · [BR SD001A Issue 1](http://www.barrowmoremrg.co.uk/BRBDocuments/Book320part4Issue.pdf#page=10)
