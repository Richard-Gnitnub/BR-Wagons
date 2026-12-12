"""Native T04 moving leaves, wrapping clamps and paired inclined link cheeks.
Source STL establishes arrangement, not prototype dimensions. Its very thin
terminal grooves are enlarged; LeafGap and LeafThickness are printable minima.
The release increases depth to2.85mm from innerY11.6 (front14.45), placing the
visible grooves ahead of the captive-nut anchor. This is a hardware adaptation.
These rigid parts fuse into the bearing core, not working prototype springs.
"""
import math

def build_spring(env, tag, xx, side):
    P=env['P']; App=env['App']; profile_pad=env['profile_pad']
    traced_pad=env['traced_pad']; cylinder=env['cylinder']; cut=env['cut']
    rot=App.Rotation(App.Vector(1,0,0),90);parts=[]
    def X(e):
        if isinstance(e,(int,float)):e=f'{e:.8f} mm'
        return '100 mm + '+str(side)+' * ('+e+')'
    def pos(inner,depth):
        y='('+inner+') + ('+depth+')' if side>0 else '-('+inner+')'
        return ['('+xx+') - 100 mm',y,'0 mm']
    def pad(suffix,coords,inner,depth):
        return profile_pad(tag+suffix,[(X(x),z) for x,z in coords],pos(inner,depth),rot,depth)
    def curved(suffix,segs,inner,depth):
        return traced_pad(tag+suffix,[[(X(x),z) for x,z in seg] for seg in segs],pos(inner,depth),rot,depth)
    def cyl(suffix,x,z,r,inner,depth):
        if isinstance(x,(int,float)):x=f'{x:.8f} mm'
        return cylinder(tag+suffix,r,depth,'('+xx+') + '+str(side)+' * ('+x+')',str(side)+' * ('+inner+')',z,'y' if side>0 else '-y')
    tip=P('AxleHeight')+' + '+P('SpringTipRise');half=P('SpringSpan')+'/2'
    inner=P('SpringInnerY');depth=P('LeafDepth');front='('+inner+') + ('+depth+')'
    # Progressive curvature; the source upper leaf is almost straight, whereas
    # its lower leaves bow. Equal-depth T03 strips lost this characteristic.
    for i,sf in enumerate([0.0,0.25,0.65,1.0]):
        hh='('+half+')'
        ez='('+tip+') - '+str(i)+' * ('+P('LeafThickness')+' + '+P('LeafGap')+')'
        low='('+ez+') - '+P('LeafThickness');sag=str(sf)+' * '+P('SpringSag')
        up=[('-('+hh+')',ez),('0 mm','('+ez+') - 2 * ('+sag+')'),(hh,ez)]
        lo=[(hh,low),('0 mm','('+low+') - 2 * ('+sag+')'),('-('+hh+')',low)]
        parts.append(curved('Leaf'+str(i+1),[up,[up[-1],lo[0]],lo,[lo[-1],up[0]]],inner,depth))
    # Four faces make a real U-wrap, with no broad rear plate behind the spring.
    stack_low='('+tip+') - 4 * '+P('LeafThickness')+' - 3 * '+P('LeafGap')+' - '+P('SpringSag')
    bl='('+stack_low+') - 0.15 mm';bt='('+tip+') + 0.18 mm'
    buckle=[('-0.62 mm',bl),('0.62 mm',bl),('0.62 mm',bt),('-0.62 mm',bt)]
    parts.append(pad('BuckleFront',buckle,'('+front+') - 0.12 mm','0.40 mm'))
    parts.append(pad('BuckleRear',buckle,inner,'0.30 mm'))
    parts.append(pad('BuckleTopReturn',[('-0.62 mm',tip),('0.62 mm',tip),('0.62 mm',bt),('-0.62 mm',bt)],inner,depth+' + 0.28 mm'))
    parts.append(pad('BuckleLowerReturn',[('-0.62 mm',bl),('0.62 mm',bl),('0.62 mm','('+stack_low+') + 0.15 mm'),('-0.62 mm','('+stack_low+') + 0.15 mm')],inner,depth+' + 0.28 mm'))
    for end in [-1,1]:
        suffix='A' if end<0 else 'B';cc='('+half+') - 1.05 mm';ct='('+tip+') + 0.12 mm'
        lh='('+half+')'
        sag_here=P('SpringSag')+' * (1 - (('+cc+') / ('+lh+')) ^ 2)'
        cl='('+tip+') - 4 * '+P('LeafThickness')+' - 3 * '+P('LeafGap')+' - ('+sag_here+') - 0.17 mm'
        def cx(offset):return str(end)+' * (('+cc+') '+(' + ' if offset>=0 else ' - ')+str(abs(offset))+' mm)'
        clamp=[(cx(-.43),cl),(cx(.43),cl),(cx(.30),ct),(cx(-.56),ct)]
        parts.append(pad('EndClampFront'+suffix,clamp,'('+front+') - 0.12 mm','0.37 mm'))
        parts.append(pad('EndClampRear'+suffix,clamp,inner,'0.27 mm'))
        parts.append(pad('EndClampTopReturn'+suffix,[(cx(-.56),'('+ct+') - 0.23 mm'),(cx(.30),'('+ct+') - 0.23 mm'),(cx(.30),ct),(cx(-.56),ct)],inner,depth+' + 0.25 mm'))
        parts.append(pad('EndClampBottomReturn'+suffix,[(cx(-.43),cl),(cx(.43),cl),(cx(.43),'('+cl+') + 0.27 mm'),(cx(-.43),'('+cl+') + 0.27 mm')],inner,depth+' + 0.25 mm'))
        ux=str(end)+' * (('+half+') + 0.15 mm)';lx=str(end)+' * (('+half+') + 1.40 mm)'
        uz=tip;lz='('+tip+') - 2.16506351 mm'
        eye_inner=P('SpringEyeInnerY')
        eye_depth='('+front+') - ('+eye_inner+')'
        eye=cyl('SpringEyeBlank'+suffix,ux,uz,'0.75 mm',eye_inner,eye_depth)
        # 0.31mm wall; the0.45mm bridge pin overlaps this0.44mm bore by0.01mm
        # to give a positive boolean union in this deliberately rigid assembly.
        bore=cyl('SpringEyeBore'+suffix,ux,uz,'0.44 mm','('+eye_inner+') - 0.02 mm',eye_depth+' + 0.04 mm')
        parts.append(cut(tag+'SpringEye'+suffix,eye,[bore]))
        # Source planform is 4.5 mm overall by 1 mm wide, inclined 60 degrees.
        # Two actual cheeks across Y replace the single flat T03 representation.
        u=(.5,-math.sqrt(3)/2);n=(math.sqrt(3)/2,.5)
        mx='('+half+') + 0.775 mm';mz='('+tip+') - 1.082531755 mm'
        def lp(t,w):
            return (str(end)+' * (('+mx+') + '+str(u[0]*t+n[0]*w)+' mm)','('+mz+') + '+str(u[1]*t+n[1]*w)+' mm')
        outer=[lp(t,w) for t,w in [(-2.17,-.5),(2.17,-.5),(2.25,-.42),(2.25,.42),(2.17,.5),(-2.17,.5),(-2.25,.42),(-2.25,-.42)]]
        h=.49;r=.21;k=.5522847498
        opening=[
            [lp(-h,-r),lp(h,-r)],
            [lp(h,-r),lp(h+k*r,-r),lp(h+r,-k*r),lp(h+r,0)],
            [lp(h+r,0),lp(h+r,k*r),lp(h+k*r,r),lp(h,r)],
            [lp(h,r),lp(-h,r)],
            [lp(-h,r),lp(-h-k*r,r),lp(-h-r,k*r),lp(-h-r,0)],
            [lp(-h-r,0),lp(-h-r,-k*r),lp(-h-k*r,-r),lp(-h,-r)]]
        for ci in [0,1]:
            cy=P('SpringLinkInnerY')+' + '+str(ci)+' * '+P('SpringLinkSpacing');th=P('SpringLinkThickness')
            cheek=pad('LinkCheek'+suffix+str(ci+1),outer,cy,th)
            slot=curved('LinkWindow'+suffix+str(ci+1),opening,'('+cy+') - 0.02 mm',th+' + 0.04 mm')
            parts.append(cut(tag+'OpenLinkCheek'+suffix+str(ci+1),cheek,[slot]))
        pd=P('SpringLinkSpacing')+' + '+P('SpringLinkThickness')+' + 0.15 mm'
        for pi,(x,z) in enumerate([(ux,uz),(lx,lz)]):
            parts.append(cyl('LinkBridgePin'+suffix+str(pi+1),x,z,'0.45 mm',P('SpringLinkInnerY'),pd))
            hy=P('SpringLinkInnerY')+' + '+P('SpringLinkSpacing')+' + '+P('SpringLinkThickness')+' + 0.15 mm'
            parts.append(cyl('LinkPinHead'+suffix+str(pi+1),x,z,'0.30 mm',hy,'0.12 mm'))
    return parts
