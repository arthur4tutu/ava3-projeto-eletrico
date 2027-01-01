/* Contas de distância do traçado dos eletrodutos, em C (o fiacao.py compila e usa se houver gcc;
   sem gcc ele usa a versão em numpy, com o mesmo resultado). */
#include <math.h>
static double pt_seg(double px,double py,double ax,double ay,double bx,double by){
  double dx=bx-ax,dy=by-ay,L2=dx*dx+dy*dy,t=0;
  if(L2!=0){t=((px-ax)*dx+(py-ay)*dy)/L2; if(t<0)t=0; if(t>1)t=1;}
  dx=px-(ax+t*dx); dy=py-(ay+t*dy); return dx*dx+dy*dy;}
static double o(double px,double py,double qx,double qy,double rx,double ry){
  return (qx-px)*(ry-py)-(qy-py)*(rx-px);}
static double seg2(const double*a,const double*b,const double*c,const double*d){
  if(o(a[0],a[1],b[0],b[1],c[0],c[1])*o(a[0],a[1],b[0],b[1],d[0],d[1])<0 &&
     o(c[0],c[1],d[0],d[1],a[0],a[1])*o(c[0],c[1],d[0],d[1],b[0],b[1])<0) return 0;
  double m=pt_seg(a[0],a[1],c[0],c[1],d[0],d[1]),x;
  x=pt_seg(b[0],b[1],c[0],c[1],d[0],d[1]); if(x<m)m=x;
  x=pt_seg(c[0],c[1],a[0],a[1],b[0],b[1]); if(x<m)m=x;
  x=pt_seg(d[0],d[1],a[0],a[1],b[0],b[1]); if(x<m)m=x; return m;}
static int fora(const double*p,const double*z,int nz){
  for(int i=0;i<nz;i++) if(!(hypot(p[0]-z[3*i],p[1]-z[3*i+1])>z[3*i+2])) return 0; return 1;}
double d_poli(const double*P,int n,const double*Q,int m,const double*z,int nz){
  double best=1e18; char oq[4096]; if(m>4096) return -1;
  for(int j=0;j<m;j++) oq[j]=fora(Q+2*j,z,nz);
  for(int i=0;i+1<n;i++){ if(!fora(P+2*i,z,nz)||!fora(P+2*i+2,z,nz)) continue;
    for(int j=0;j+1<m;j++) if(oq[j]&&oq[j+1]){ double d=seg2(P+2*i,P+2*i+2,Q+2*j,Q+2*j+2);
      if(d<best){best=d; if(d==0) return 0;} } }
  return best>=1e18?1e9:sqrt(best);}
static int no_ret(const double*p,const double*q,const double*r){
  double t0=0,t1=1,dx=q[0]-p[0],dy=q[1]-p[1];
  double pp[4]={-dx,dx,-dy,dy},qq[4]={p[0]-r[0],r[2]-p[0],p[1]-r[1],r[3]-p[1]};
  for(int i=0;i<4;i++){ if(pp[i]==0){ if(qq[i]<0) return 0; }
    else{ double t=qq[i]/pp[i]; if(pp[i]<0){if(t>t0)t0=t;} else if(t<t1)t1=t; if(t0>t1) return 0; } }
  return 1;}
/* S = n segmentos (x0,y0,x1,y1) */
int algum_no_ret(const double*S,int n,const double*r){
  for(int i=0;i<n;i++) if(no_ret(S+4*i,S+4*i+2,r)) return 1; return 0;}
int algum_perto(const double*S,int n,const double*ab,double lim){
  for(int i=0;i<n;i++) if(sqrt(seg2(ab,ab+2,S+4*i,S+4*i+2))<lim) return 1; return 0;}
