# VCA livery and photographic detail record

Research date: 25 November 2026. Production geometry follows the original BR VC010D drawing. The principal close photographic reference is the departmental/preserved survivor ADC 200480 at York on 15 September 2010. A dated revenue-service red/grey condition and literal Speedlink lettering remain unsubstantiated.

## Identified photographs

| Reference | Identity and condition | Source | Permitted use in this project |
|---|---|---|---|
| P-L01 | VCA 200359, Warrington, 11 April 1980; original brown livery. Photographer's image overlay identifies diagram 1/262, VC010A, lot 3764, Ashford 1971. | Paul Bartlett, https://paulbartlett.zenfolio.com/vca/h3acdb62b ; linked and dated by https://www.ltsv.com/w_profile_027.php | Same-design first-batch period comparator. The locally accessible 150-pixel thumbnail is insufficient for individual fixing counts. |
| P-L02 | ADC 200480, NRM York, 15 September 2010. Weathered red/grey Railfreight treatment survives on the photographed wagon. | Hugh Llewelyn, https://www.flickr.com/photos/camperdown/32549294347/ ; https://commons.wikimedia.org/wiki/File:VCA_No.200480.jpg | Main clear photographic detail/paint reference. This is a departmental/preservation condition, not proof of its appearance on a particular revenue-service date. |
| P-L03 | Wagon carrying VCA 200453, Bitton, April 2022, restored red/grey Railfreight livery. | Hugh Llewelyn, https://www.flickr.com/photos/camperdown/52050537027/ | Secondary check of visible construction and plain end. Caption mixes identities with MODA 7454 / 200398, and its written date differs from the Flickr taken-date field; therefore do not use it to select number/batch/date. |
| P-L04 | Unnumbered red/grey VCA shown in the N Gauge Society instructions. | https://files.ekmcdn.com/dec4p0d/resources/other/kit-75-br-vca-van.pdf | Supporting livery/construction reference only; number and date are not supplied. |

The P-L02 caption also contains a number typo (200180) and the unsupported phrase “later VDA”. The full-resolution photograph shows 200480 with a faded ADC prefix. The upper TOPS patch has VC clearly visible, but the complete current code is not legible enough to reconstruct. Do not copy the caption's type-history claim or quietly erase the departmental prefix. The supplied finishing sheet leaves revenue number/data blank and identifies the clean production layout as a reconstruction.

## Branding decision

No examined primary photograph substantiated a literal Speedlink wordmark on a VCA. This is an evidence gap, not a claim that no VCA ever carried one. The available red/grey examples carry **Railfreight** and the BR double-arrow. The N Gauge Society independently describes flame red/rail grey, a dark roof, black chassis, and boxed Railfreight/BR branding. Service on the Speedlink network does not demonstrate Speedlink lettering.

Do not apply the documented red/grey treatment to 200359 as a dated historical fact. The direct period photograph of 200359 shows brown. The closest strongly photographed red/grey condition recovered in this search is ADC 200480 at York in 2010. It supports broad paint placement and structure, while the original BR diagram defines the production geometry. A clean, numbered revenue-service reconstruction remains unverified.

## Geometric tracing of P-L02

The measurement source was downloaded at 1600 × 1071 pixels. The original 3872 × 2592 image was subsequently recovered from the photographer's public size page and used to check the ADC prefix. Four manually identified side-plane corners were mapped to a rectangle: top-left (179,380), top-right (1356,312), bottom-right (1363,649), bottom-left (174,616). Normalised u increases left-to-right; v increases upwards from the floor edge. The transform is saved in `vca200480_homography.csv` and its reproducible calculation in `trace_vca_photo.py`.

The perspective correction reduces the obvious trapezoidal distortion. It does not remove lens distortion, correct the slight displacement between sliding doors and fixed panels, or make the original photograph orthographic. Calibration uses the original BR diagram's 4876 mm central opening and 1994 mm doorway height, not the model's dimensions. End-panel proportions retain a residual mismatch of roughly three percentage points of total width; use the original diagram for principal geometry.

The resulting approximate well centres, from the wagon centre, are −2080, −650, +350 and +1820 mm; useful OO starting values are −27.30, −8.53, +4.59 and +23.88 mm. A conservative uncertainty is ±100 mm prototype (±1.31 mm model). Approximate well width is 280–305 mm, height 500–540 mm, and bottom edge 460–510 mm above the floor: 3.7–4.0 mm wide × 6.6–7.1 mm high at OO, with the bottom 6.0–6.7 mm above floor. These are photographic estimates cross-checked against the diagram, not works dimensions.

There are two operating leaves per side, two fixed outer panels, four tall mechanism wells, three fine internal vertical strips in each panel, and eight internal horizontal ribs plus top/bottom framing. The wells lie to the left of their associated vertical mechanism strips in the viewed side. Translate the leaf treatment; do not mirror all its local details across the central joint. Opposite-side handedness remains unverified.

Visible round-headed fixings repeat along ribs and vertical strips. A relatively clear door row suggests about 30–32 heads at approximately 75–85 mm pitch. Weathering and image resolution prevent a reliable complete count or confident rivet-versus-bolt classification. Do not represent this as a documented manufacturing schedule.

## Red/grey placement estimates from P-L02

These positions describe 200480 in the 2010 photograph, not proven placement on another wagon.

| Feature | Normalised side-plane location | Qualification |
|---|---|---|
| Red/grey boundary | v ≈ 0.73 | Red upper band, grey beneath; photo-estimated position. |
| BR / Railfreight box | u ≈ 0.004–0.232; v ≈ 0.73–0.96 | Upper left fixed panel. White marking, roughly 30 × 6 mm in OO when scaled to the standard body. |
| TOPS data area | Left door, between the two wells, below mid-height | Worn and incomplete: no invented tiny text. |
| Number | Under the data area on the left door | ADC 200480 visible with faded prefix; do not reduce this to a revenue number without qualification. |
| End | Plain red surface | No external VDA-style structural posts; small fitted brackets require separate confirmation. |
| Roof / chassis | Dark weathered roof; black/dark chassis | Photo colours are not calibrated paint standards. |

No colour swatches in this work should be presented as measured BR paint formulations. Flame red and rail grey names come from the NGS supporting reference; RGB render values are presentation choices.

## Rights and source handling

P-L02 is licensed CC BY-SA 2.0 on Flickr and Wikimedia Commons. Credit: “VCA No.200480”, Hugh Llewelyn, 15 September 2010, https://www.flickr.com/photos/camperdown/32549294347/ , https://creativecommons.org/licenses/by-sa/2.0/ . The rectified and cropped analytical versions are adaptations and must retain attribution and the same licence if distributed. They were cropped, perspective-corrected, resized and, for the grid version, annotated. Neither photographer endorses this model.

Paul Bartlett's photograph and the NGS instruction illustration are linked as research sources; do not bundle their images as if newly licensed. The build and engineering trace are independently created geometry. Preserve source URLs and evidence qualifications in any delivered pack.

## Unresolved coverage

- Literal Speedlink lettering: not substantiated.
- Dated revenue-service red/grey photograph of a standard production numbered VCA: not recovered.
- Both sides and both ends of 200480 in a dated revenue-service condition: not recovered.
- Exact fastening types/counts, tiny TOPS text and opposing-side local handedness: open.
- The 200480 preservation photograph supports surviving structure, but does not establish that later departmental changes are absent. The model's production arrangement follows the original drawing.
