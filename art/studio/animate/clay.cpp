// CPU review rasterizer. Orthographic, interpolated vertex normals and screen-space contact shading.
#include <cmath>
#include <vector>
#include <algorithm>
#include <cstdint>
using namespace std;
struct V {
    float x,y,z;
    V operator+(V b) const {return {x+b.x,y+b.y,z+b.z};}
    V operator-(V b) const {return {x-b.x,y-b.y,z-b.z};}
    V operator*(float k) const {return {x*k,y*k,z*k};}
    float dot(V b) const {return x*b.x+y*b.y+z*b.z;}
    V unit() const {return *this*(1.f/sqrtf(dot(*this)+1.e-20f));}
};
struct Pixel { float depth; V normal; int mat; };
extern "C" __declspec(dllexport) void draw(int size,Pixel *z,int nv,V *pos,V *norm,int nt,int *faces,
                                           int *mat,V *basis,float scale,float center) {
    vector<V> points(nv);
    for(int i=0;i<nv;i++) {
        V a=pos[i];
        points[i]={size*.5f+scale*basis[0].dot(a),size*.5f-scale*(basis[1].dot(a)-center),1+basis[2].dot(a)};
    }
    for(int i=0;i<nt;i++){
        int *t=faces+3*i;
        V a=points[t[0]], b=points[t[1]], c=points[t[2]], u=b-a, v=c-a;
        float det=u.x*v.y-u.y*v.x;
        if(abs(det)<1.e-8f) continue;
        int x0=max(0,(int)ceilf(min({a.x,b.x,c.x}))), x1=min(size-1,(int)max({a.x,b.x,c.x}));
        int y0=max(0,(int)ceilf(min({a.y,b.y,c.y}))), y1=min(size-1,(int)max({a.y,b.y,c.y}));
        for(int y=y0;y<=y1;y++) for(int x=x0;x<=x1;x++){
            float w=((x-a.x)*v.y-(y-a.y)*v.x)/det, h=((y-a.y)*u.x-(x-a.x)*u.y)/det;
            if(w<-.0001f||h<-.0001f||w+h>1.0001f) continue;
            Pixel &p=z[y*size+x];
            float d=a.z+u.z*w+v.z*h;
            if(d>p.depth) p={d,norm[t[0]]*(1-w-h)+norm[t[1]]*w+norm[t[2]]*h,mat[i]};
        }
    }
}
extern "C" __declspec(dllexport) void shade(int s,Pixel *z,V *base,V *basis,float scale,float center,uint8_t *rgb){
    V key=V{.45f,-.72f,.92f}.unit(),halfway=(key+basis[2]).unit();
    int line=(int)(s*.5f+scale*center);
    for(int y=0;y<s;y++) for(int x=0;x<s;x++){
        Pixel p=z[y*s+x];
        V col=abs(y-line)<2?V{171,183,194}:V{244,246,248};
        if(p.depth>0) {
            V n=p.normal.unit();
            float shade=0;
            for(int radius:{4,13,34,71}) for(int i=-1;i<=1;i++) for(int j=-1;j<=1;j++){
                int a=x+i*radius,b=y+j*radius;
                if(a<0||b<0||a>=s||b>=s||(!i&&!j)) continue;
                float d=z[b*s+a].depth-p.depth;
                V dir=(basis[0]*float(i)-basis[1]*float(j))*(radius/scale)+basis[2]*d;
                if(d>0) shade+=max(0.f,n.dot(dir.unit())-.09f)*max(0.f,1.f-d*4.f);
            }
            float spec=max(0.f,halfway.dot(n)),edge=1.f-abs(basis[2].dot(n));
            float a=(.73f+.32f*key.dot(n)+.12f*edge*edge)*max(.42f,1.f-shade*.058f);
            float glint=p.mat?210.f*powf(spec,95.f):13.f*powf(spec,15.f);
            col=base[p.mat]*a+V{glint,glint,glint+5};
        }
        for(float q:{col.x,col.y,col.z}) *rgb++=uint8_t(clamp(q,0.f,255.f));
    }
}
