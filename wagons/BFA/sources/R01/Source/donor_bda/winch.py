"""Native resin load-tensioning winch for BDA 950423.

The BD006C diagram establishes six positions per side and the small
rectangular side silhouette. Drum, bracket and shaft details are inferred.
Mount local X=0 on each indexed station, Y=0 at the solebar side and Z=0
at its lower face. Rotate 180 degrees about Z for the opposing side.
"""

from native import note, xz_solid


def build_winch(B):
    """Return one editable native winch definition."""
    mount = B.box("WinchMountPlate", 4.15, 1.08, .29, -2.075, -.94, -.29)
    drum = B.cyl("WinchStrapDrum", .43, 3.20, -1.60, -.37, -.92, (1, 0, 0))
    axle = B.cyl("WinchAxle", .21, 4.10, -2.05, -.37, -.92, (1, 0, 0))
    cheek_profile = [
        (-2.02, -.22), (-1.20, -.22), (-1.17, -1.21),
        (-1.40, -1.53), (-1.84, -1.53), (-2.02, -1.28),
    ]
    cheeks = [
        xz_solid(B, "WinchLeftCheek", cheek_profile, .14, .99),
        xz_solid(B, "WinchRightCheek", [(-x, z) for x, z in reversed(cheek_profile)], .14, .99),
    ]
    collars = [
        B.cyl("WinchDrumFlange" + str(i), .56, .24, x, -.37, -.92, (1, 0, 0))
        for i, x in enumerate((-1.31, 1.07), 1)
    ]
    journal = B.cyl("WinchSocketBoss", .355, .24, 1.93, -.37, -.92, (1, 0, 0))
    guide = B.box("WinchStrapGuide", 2.65, .38, .32, -1.325, -.72, -1.60)
    rivets = [
        B.cyl("WinchFastener" + str(i), .155, .16, x, .12, -.61, (0, 1, 0))
        for i, x in enumerate((-1.67, 1.67), 1)
    ]
    body = B.fuse("WinchBlank", [mount, drum, axle, *cheeks, *collars, journal, guide, *rivets])
    socket = B.box("WinchSquareSocket", .21, .28, .28, 1.99, -.51, -1.06)
    winch = B.cut("LoadTensioningWinch", body, socket)
    note(winch, "PrototypeEvidence", "BD006C Issue 1 gives 12 load winches and the side outline. Strap drum, ratchet socket and bracket details are inferred.")
    note(winch, "ManufacturingRoute", "Resin. Attach at solebar lower face. A separate fitted strap can thread across the drum for the loaded view.")
    return winch
