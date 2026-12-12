// CPU triangle rasteriser for the actual exported CAD meshes.
// No mesh decimation, invented detail or geometry modification is performed.
#include <cmath>
#include <algorithm>
#include <cstddef>
extern "C" void raster_triangles(const double* triangles,const double* colours,
                                std::size_t count,int width,int height,
                                double* depth,double* canvas) {
    for(std::size_t n=0;n<count;++n) {
        const double *a=triangles+9*n,*b=a+3,*c=a+6,*rgb=colours+3*n;
        int x0=std::max(0,int(std::floor(std::min({a[0],b[0],c[0]}))));
        int x1=std::min(width-1,int(std::ceil(std::max({a[0],b[0],c[0]}))));
        int y0=std::max(0,int(std::floor(std::min({a[1],b[1],c[1]}))));
        int y1=std::min(height-1,int(std::ceil(std::max({a[1],b[1],c[1]}))));
        const double den=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1]);
        if(std::abs(den)<1e-12)continue;
        for(int y=y0;y<=y1;++y)for(int x=x0;x<=x1;++x) {
            double xx=x+.5, yy=y+.5;
            double u=((b[1]-c[1])*(xx-c[0])+(c[0]-b[0])*(yy-c[1]))/den;
            double v=((c[1]-a[1])*(xx-c[0])+(a[0]-c[0])*(yy-c[1]))/den;
            double t=1-u-v;
            if(u< -1e-8 || v< -1e-8 || t< -1e-8)continue;
            double z=u*a[2]+v*b[2]+t*c[2];
            auto i=std::size_t(y)*width+x;
            if(z>depth[i]) {
                depth[i]=z;
                canvas[3*i]=rgb[0];canvas[3*i+1]=rgb[1];canvas[3*i+2]=rgb[2];
            }
        }
    }
}
