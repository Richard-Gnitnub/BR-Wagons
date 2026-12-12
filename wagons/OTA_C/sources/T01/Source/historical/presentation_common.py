"""Shared exact-CAD presentation controls for OTA112380 T01."""
def side_sign(name):
    if 'Left' in name: return -1
    if 'Right' in name: return 1
    raise ValueError(name)

def exploded_offset(name):
    if name in manifest.get('handbrake_parts', []): return (0, -12, 0)
    if name == manifest['floor_part']: return (0, 0, 75)
    if name in manifest['stake_parts']:
        return (0, 12 * side_sign(name), 24)
    if name in manifest['side_furniture_parts']:
        return (0, 12 * side_sign(name), 5)
    if name in manifest['end_parts']:
        return (-22 if name.endswith('A') else 22, 0, 8)
    if name in manifest.get('buffer_parts', []) + manifest.get('coupling_parts', []):
        return (-22 if name.startswith('BufferA') or name.endswith('CouplingA') else 22, 0, 8)
    return (0, 0, 0)

def material_key(name, reference=False, coupon=False):
    if reference: return 'metal'
    if name in manifest.get('handbrake_parts', []): return 'sideframe'
    if name == manifest['floor_part']: return 'floor'
    if name in manifest['end_parts'] + manifest['side_furniture_parts']: return 'body'
    if name in manifest['stake_parts']: return 'stake'
    if name in manifest.get('buffer_parts', []) + manifest.get('coupling_parts', []): return 'metal'
    if name == 'MainFrame': return 'frame'
    if name.startswith('Solebar'): return 'sideframe'
    if name in ('FixedCarrier', 'RockingCarrier'): return 'carrier'
    return 'holder'

PALETTE = {
    'frame':(0.19,0.22,0.23), 'sideframe':(0.22,0.24,0.25),
    'carrier':(0.25,0.28,0.29), 'holder':(0.26,0.27,0.28),
    'body':(0.065,0.34,0.40), 'stake':(0.58,0.64,0.63),
    'floor':(0.36,0.30,0.22), 'metal':(0.22,0.24,0.25),
}
