"""Logical stock FreeCAD groups for reusable OBA component definitions."""
def module_for(ident):
    if ident=='Primary_Chassis':return 'PrimaryChassis','Primary chassis'
    if ident.startswith(('Headstock_','Solebar_')):return 'Beams','Headstocks and solebars'
    if ident.startswith('RG_Suspension_'):return 'Suspension','Suspension and axleboxes'
    if ident.startswith('RG_Carrier_'):return 'Carriers','Removable bearing carriers'
    if ident.startswith(('RG_Buffer_','RG_NEM_','RG_Coupling','Drawhook_')):return 'BufferCoupling','Buffers and couplings'
    if ident.startswith(('RG_','Air_Cock_')):return 'Brakes','Brake equipment and independent controls'
    if ident=='Interior_Deck':return 'Deck','Deck and internal floor fittings'
    if ident.startswith('Extension_'):return 'ConversionEnds','Plasmor end extensions'
    if ident.startswith('End_'):return 'Ends','Steel end structures'
    if ident.startswith('Door_'):return 'Doors','Dropside doors and integral fittings'
    if ident.startswith('Post_'):return 'Posts','Intermediate telescopic stanchions'
    if ident.startswith('Bolster_'):return 'Bolsters','Six turnover bolsters'
    return 'SmallDetails','Small separate fittings'

def organise(doc,rows):
    parent=doc.getObject('ComponentDefinitions')
    if parent is None:return
    groups={}
    for r in rows:
        if r.get('coupon') or r.get('reference') or r.get('optional') or r.get('option'):continue
        key,label=module_for(r['id']);name='Module_'+key
        if name not in groups:
            g=doc.getObject(name) or doc.addObject('App::DocumentObjectGroup',name)
            g.Label=label;parent.addObject(g);groups[name]=g
        obj=r.get('object') or doc.getObject(r['object_name'])
        groups[name].addObject(obj)
    # Integral static door hardware remains in its native construction history.
    # Group the actual source features, keeping their dependency graph intact.
    hist=doc.getObject('Construction')
    fittings=doc.getObject('IntegralDoorFittings') or doc.addObject('App::DocumentObjectGroup','IntegralDoorFittings')
    fittings.Label='Door hinges, catches, stops and metal straps | native operands'
    if hist:hist.addObject(fittings)
    keys=('FixedHinge','OuterStrap','InnerStrap','SquareStop','CatchPlate','CatchPivot','CatchHandle','Bolt','ObservedCircularFitting','CircularFittingCentre','CircularFittingRing')
    for o in list(doc.Objects):
        if o.Name.startswith(('Door1','Door2','Door3','Door4')) and any(k in o.Name for k in keys):fittings.addObject(o)
    for g in list(groups.values())+[fittings]:
        if g.ViewObject:g.ViewObject.Visibility=False
    doc.recompute()
