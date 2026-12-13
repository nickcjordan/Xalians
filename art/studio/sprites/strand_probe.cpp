// CPU centerline tests for the evaluated coat. Coordinates are millimeters.
#include <algorithm>
#include <atomic>
#include <cmath>
#include <thread>
#include <vector>

struct Point {
    float x, y, z;
    Point operator-(Point b) const { return {x-b.x, y-b.y, z-b.z}; }
    float dot(Point b) const { return x*b.x + y*b.y + z*b.z; }
    Point cross(Point b) const { return {y*b.z-z*b.y, z*b.x-x*b.z, x*b.y-y*b.x}; }
    float axis(int i) const { return i == 0 ? x : i == 1 ? y : z; }
};

struct Box {
    Point lo{1e9f,1e9f,1e9f}, hi{-1e9f,-1e9f,-1e9f};
    void add(Point p) {
        lo = {std::min(lo.x,p.x),std::min(lo.y,p.y),std::min(lo.z,p.z)};
        hi = {std::max(hi.x,p.x),std::max(hi.y,p.y),std::max(hi.z,p.z)};
    }
    bool overlaps(const Box &b) const {
        return hi.x>=b.lo.x && hi.y>=b.lo.y && hi.z>=b.lo.z &&
               lo.x<=b.hi.x && lo.y<=b.hi.y && lo.z<=b.hi.z;
    }
};

struct Triangle {
    Point a, b, c;
    float hit(Point p, Point d) const {
        Point e=b-a, f=c-a, h=d.cross(f), s=p-a, q=s.cross(e);
        float det=e.dot(h);
        if (std::abs(det)<1e-10f) return -1;
        float u=s.dot(h)/det, v=d.dot(q)/det, t=f.dot(q)/det;
        return u>=0 && v>=0 && u+v<=1 && t>=0 && t<=1 ? t : -1;
    }
};

struct Node : Box {
    int begin, end, left=-1, right=-1;
};

struct Surface {
    std::vector<Node> nodes;
    Triangle *tri;
    int build(int a, int b) {
        int id=int(nodes.size());
        nodes.emplace_back();
        Node &node=nodes[id];
        node.begin=a;
        node.end=b;
        for (int i=a; i<b; ++i) {
            node.add(tri[i].a);
            node.add(tri[i].b);
            node.add(tri[i].c);
        }
        if (b-a>8) {
            Point span=node.hi-node.lo;
            int axis=span.x>span.y ? 0 : 1;
            if (span.z>span.axis(axis)) axis=2;
            int m=(a+b)/2;
            std::nth_element(tri+a,tri+m,tri+b,[axis](const Triangle &u,const Triangle &v) {
                return u.a.axis(axis)<v.a.axis(axis);
            });
            int l=build(a,m), r=build(m,b);
            nodes[id].left=l;
            nodes[id].right=r;
        }
        return id;
    }
    void cast(int id, const Box &bounds, Point p, Point d, float base,
              float length, float &first, float &last) const {
        const auto &n=nodes[id];
        if (!n.overlaps(bounds)) return;
        if (n.left>=0) {
            cast(n.left,bounds,p,d,base,length,first,last);
            cast(n.right,bounds,p,d,base,length,first,last);
        } else {
            for (int i=n.begin; i<n.end; ++i) {
                float t=tri[i].hit(p,d);
                if (t>=0) {
                    float distance=base+t*length;
                    first=std::min(first,distance);
                    last=std::max(last,distance);
                }
            }
        }
    }
};

// Return one byte per curve per surface. A shared triangle edge counts only once.
extern "C" __declspec(dllexport) void probe(int count, const int *offset, const Point *points,
    const int *mask, int groups, const int *starts, Triangle *triangles, const Point *eyes,
    unsigned char *hits, float *eye2, int threads) {
    std::vector<Surface> surfaces(groups);
    for (int j=0; j<groups; ++j) {
        surfaces[j].tri=triangles+starts[j];
        surfaces[j].build(0, starts[j+1]-starts[j]);
    }
    auto test=[&](int i) {
        Box curve;
        int a=offset[i], b=offset[i+1];
        for (int k=a; k<b; ++k) curve.add(points[k]);
        float closest=1e10f;
        for (int j=0; j<2; ++j) {
            Point eye=eyes[j];
            Box nearEye;
            nearEye.add(eye-Point{60,60,60});
            nearEye.add(eye-Point{-60,-60,-60});
            if (!curve.overlaps(nearEye)) continue;
            for (int k=a; k<b-1; ++k) {
                Point d=points[k+1]-points[k], u=eye-points[k];
                float t=std::clamp(u.dot(d)/std::max(d.dot(d),1e-12f),0.f,1.f);
                Point v=u-Point{t*d.x,t*d.y,t*d.z};
                closest=std::min(closest,v.dot(v));
            }
        }
        eye2[i]=closest;
        for (int j=0; j<groups; ++j) {
            if (!(mask[i] & (1<<j))) continue;
            auto &surface=surfaces[j];
            if (!curve.overlaps(surface.nodes[0])) continue;
            float base=0, first=1e9f, last=-1;
            for (int k=a; k<b-1; ++k) {
                Box segment;
                segment.add(points[k]);
                segment.add(points[k+1]);
                Point d=points[k+1]-points[k];
                float length=std::sqrt(d.dot(d));
                surface.cast(0,segment,points[k],d,base,length,first,last);
                base+=length;
            }
            hits[j*count+i]=(last>=0)+(last-first>(j==0 ? .01f : .015f));
        }
    };
    // Blender and NumPy can pin the OpenMP pool to one worker.
    // Partition by strand. Each result byte has exactly one writer.
    std::atomic<int> next{0};
    auto worker=[&]() {
        constexpr int batch=1024;
        for (int a=next.fetch_add(batch); a<count; a=next.fetch_add(batch))
            for (int i=a; i<std::min(a+batch,count); ++i) test(i);
    };
    std::vector<std::thread> pool;
    for (int t=1; t<threads; ++t) pool.emplace_back(worker);
    worker();
    for (auto &thread:pool) thread.join();
}
