# Shared T05 body presentation; caller supplies build manifest.
import re
def side_sign(name):
    if 'Left' in name: return -1
    if 'Right' in name: return 1
    raise ValueError(name)

def exploded_offset(name):
    if name == manifest['floor_part']:
        return (0, 0, 40)
    if name in manifest['door_parts']:
        return (0, 14 * side_sign(name), 14)
    if name in manifest['stanchion_parts']:
        return (0, 10 * side_sign(name), 28)
    if name in manifest['end_parts']:
        return (-20 if name.endswith('A') else 20, 0, 10)
    return (0, 0, 0)


def material_key(name, reference=False, coupon=False):
    if reference: return 'metal'
    if coupon: return 'coupon'
    if name == manifest['floor_part']: return 'floor'
    if name in manifest['door_parts']+manifest['stanchion_parts']+manifest['end_parts']: return 'body'
    if name == 'MainFrame': return 'frame'
    if name.startswith('Solebar'): return 'sideframe'
    if name in ('FixedCarrier','RockingCarrier'): return 'carrier'
    return 'holder'

PALETTE = {
    'frame': (0.20,0.24,0.25), 'sideframe': (0.22,0.25,0.26),
    'carrier': (0.26,0.29,0.30), 'holder': (0.25,0.28,0.29),
    'body': (0.38,0.12,0.075), 'floor': (0.38,0.33,0.25),
    'metal': (0.30,0.33,0.35), 'coupon': (0.76,0.55,0.23),
}
