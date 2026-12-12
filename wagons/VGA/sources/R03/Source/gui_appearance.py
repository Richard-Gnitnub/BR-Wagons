"""Standard FreeCAD GUI appearance for the delivered VGA document.

This module changes display properties and visibility only. It has no Qt,
offscreen-runtime or construction dependency. Use it inside FreeCAD's GUI.
"""
import FreeCAD as App


def colour(name):
    name = name.lower()
    if name.startswith('metal'):
        return (.46, .49, .50)
    if name.startswith('panel'):
        return (.67, .68, .64)
    if name.startswith('end'):
        return (.58, .085, .055)
    if 'roof' in name:
        return (.12, .14, .15)
    if 'buffer' in name:
        return (.25, .27, .27)
    if 'wheel' in name:
        return (.22, .23, .24)
    if name.startswith('fit') or name.startswith('resin'):
        return (.73, .49, .16)
    return (.12, .14, .16)


def apply_appearance(doc, reset_visibility=True):
    """Saveable 0.01% View Deviation / 5 degree Angular Deflection.

    Links inherit their source display tessellation. Applying settings to all
    available view providers includes the definitions behind links-to-links.
    This percentage is unrelated to the absolute export tolerance in mm.
    """
    if not App.GuiUp:
        raise RuntimeError('Run this display helper inside the FreeCAD GUI.')
    for obj in doc.Objects:
        view = obj.ViewObject
        if view is None:
            continue
        props = view.PropertiesList
        if 'Deviation' in props:
            view.Deviation = .01
        if 'AngularDeflection' in props:
            view.AngularDeflection = 5.
        if 'LineWidth' in props:
            view.LineWidth = 1.
        if 'LineColor' in props:
            view.LineColor = (.12, .13, .14)
        if 'ShapeAppearance' in props:
            material = App.Material()
            material.DiffuseColor = (*colour(obj.Name), 1.)
            view.ShapeAppearance = [material]
        elif 'ShapeColor' in props:
            view.ShapeColor = colour(obj.Name)
        if reset_visibility:
            view.Visibility = False
    if reset_visibility:
        for name in ('ReadFirst', 'D', 'Fit', 'BodyDetails', 'UFrame', 'ResinCouponControls',
                     'AssemblyControls', 'PrintedComponents', 'BoughtInReferences', 'MetalDetails'):
            obj = doc.getObject(name)
            if obj is not None:
                obj.ViewObject.Visibility = True
        for name in ('PrintedComponents', 'BoughtInReferences', 'MetalDetails'):
            group = doc.getObject(name)
            if group is not None:
                for obj in group.Group:
                    obj.ViewObject.Visibility = True
    doc.recompute()
