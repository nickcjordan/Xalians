// Conservative broad phase for the original quad BVH diagnostic. Refit once per pose.
// Skip adjacent quads, which the original test always discards.
#include <algorithm>
#include <vector>
using namespace std;
struct Point {float x[3];};
struct Face {int v[4];};
struct Box {
    Point lo,hi;
    void grow(const Box &b) {
        for(int k=0;k<3;k++) {
            lo.x[k]=min(lo.x[k],b.lo.x[k]);
            hi.x[k]=max(hi.x[k],b.hi.x[k]);
        }
    }
    bool meets(const Box &b) const {
        for(int k=0;k<3;k++)
            if(lo.x[k]>b.hi.x[k] || hi.x[k]<b.lo.x[k]) return false;
        return true;
    }
};
struct Node {Box box;int a,b;};
struct Tree {
    vector<Node> nodes;
    vector<int> ids;
    vector<Face> faces;
    vector<Box> boxes;
    int build(int begin,int end) {
        int id=int(nodes.size());
        nodes.emplace_back();
        if(end-begin==1) {
            nodes[id].a=-1;
            nodes[id].b=ids[begin];
        }else{
            Box b=boxes[ids[begin]];
            for(int j=begin+1;j<end;j++) b.grow(boxes[ids[j]]);
            int k=0;
            for(int j=1;j<3;j++) if(b.hi.x[j]-b.lo.x[j]>b.hi.x[k]-b.lo.x[k]) k=j;
            int mid=(begin+end)/2;
            nth_element(ids.begin()+begin,ids.begin()+mid,ids.begin()+end,
                        [&](int x,int y){return boxes[x].lo.x[k]<boxes[y].lo.x[k];});
            nodes[id].a=build(begin,mid);
            nodes[id].b=build(mid,end);
        }
        return id;
    }
    void refit(const Point *points){
        for(size_t i=0;i<faces.size();i++) {
            Point p=points[faces[i].v[0]];
            Box b{p,p};
            for(int j=1;j<4;j++) {
                Point q=points[faces[i].v[j]];
                b.grow({q,q});
            }
            boxes[i]=b;
        }
        if(nodes.empty()) build(0,int(ids.size()));
        for(int i=int(nodes.size())-1;i>=0;i--){
            Node &n=nodes[i];
            if(n.a<0) n.box=boxes[n.b];
            else {n.box=nodes[n.a].box;n.box.grow(nodes[n.b].box);}
        }
    }
    void visit(int i,int j,unsigned char *flag) const {
        const auto &l=nodes[i],&r=nodes[j];
        if(i==j) {
            if(l.a>=0) {visit(l.a,l.a,flag);visit(l.b,l.b,flag);visit(l.a,l.b,flag);}
        } else if(l.box.meets(r.box)){
            if(l.a<0 && r.a<0){
                for(int a:faces[l.b].v) for(int b:faces[r.b].v) if(a==b) return;
                flag[l.b]=flag[r.b]=1;
            } else if(l.a>=0&&(r.a<0||l.b-l.a>=r.b-r.a)){
                visit(l.a,j,flag);visit(l.b,j,flag);
            } else {visit(i,r.a,flag);visit(i,r.b,flag);}
        }
    }
};
extern "C" __declspec(dllexport) void candidates(int count,Face *faces,Point *points,unsigned char *flag){
    static Tree tree;
    if(tree.faces.empty()){
        tree.faces.assign(faces,faces+count);
        tree.boxes.resize(count);
        for(int i=0;i<count;i++) tree.ids.push_back(i);
    }
    tree.refit(points);
    tree.visit(0,0,flag);
}
