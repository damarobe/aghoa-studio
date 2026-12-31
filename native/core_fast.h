// Common infrastructure: RNG, problems, budget accounting, symmetric eigen-solver.
#pragma once
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#ifndef __APPLE__
#include <malloc.h>
#endif
#include <vector>
#include <string>
#include <algorithm>
#include <numeric>
#include <cstdint>
#include <functional>
using std::vector; using std::max; using std::min; using std::string;
typedef vector<double> Vec;
namespace c17 { double *OShift=0,*M=0,*y=0,*z=0,*x_bound=0; int ini_flag=0,n_flag=0,func_flag=0,*SS=0;
#include "cec17_fast.inc"
}
#undef INF
#undef EPS
#undef E
#undef PI
static const double Pi=3.14159265358979323846;
struct Rng{ uint64_t s[4]; bool has=false; double g=0;
  static uint64_t sm(uint64_t&x){uint64_t z=(x+=0x9e3779b97f4a7c15ULL);z=(z^(z>>30))*0xbf58476d1ce4e5b9ULL;z=(z^(z>>27))*0x94d049bb133111ebULL;return z^(z>>31);}
  Rng(uint64_t seed){for(int i=0;i<4;i++)s[i]=sm(seed);}
  static uint64_t rotl(uint64_t x,int k){return (x<<k)|(x>>(64-k));}
  uint64_t next(){uint64_t r=rotl(s[0]+s[3],23)+s[0],t=s[1]<<17;s[2]^=s[0];s[3]^=s[1];s[1]^=s[2];s[0]^=s[3];s[2]^=t;s[3]=rotl(s[3],45);return r;}
  double u(){return (next()>>11)*(1.0/9007199254740992.0);}
  double u(double a,double b){return a+(b-a)*u();}
  int i(int n){return (int)(((unsigned __int128)next()*n)>>64);}
  double n(){if(has){has=false;return g;}double a,b,r;do{a=2*u()-1;b=2*u()-1;r=a*a+b*b;}while(r>=1||r==0);r=sqrt(-2*log(r)/r);g=b*r;has=true;return a*r;}
  double cauchy(double m,double s_){return m+s_*tan(Pi*(u()-0.5));}
};
// ---------- problems -------------
// suite 0: classical (unshifted, unrotated), 1: shifted+rotated classical (development), 17: CEC2017, 22: CEC2022
struct Problem{
  int suite,id,d; Vec lo,hi; long maxFE,fe=0; double best=INFINITY; Vec xb; Vec sh,R,t1,t2; double tau=1,ftau=NAN; /* hand-over point of AGHOA-II */
  static const int NC=200; float curve[NC]; int ci=0;
  // optional archive of evaluated trajectory is not kept
  static double base(int id,const double*x,int d){
    double s=0;
    switch(id){
      case 1: for(int i=0;i<d;i++)s+=x[i]*x[i];return s;
      case 2: for(int i=0;i<d-1;i++){double a=x[i+1]-x[i]*x[i],b=1-x[i];s+=100*a*a+b*b;}return s;
      case 3: for(int i=0;i<d;i++)s+=x[i]*x[i]-10*cos(2*Pi*x[i])+10;return s;
      case 4:{double a=0,b=0;for(int i=0;i<d;i++){a+=x[i]*x[i];b+=cos(2*Pi*x[i]);}return -20*exp(-0.2*sqrt(a/d))-exp(b/d)+20+exp(1.0);}
      case 5:{double p=1;for(int i=0;i<d;i++){s+=x[i]*x[i]/4000;p*=cos(x[i]/sqrt(i+1.0));}return 1+s-p;}
      case 6:{const double xs=420.9687463599825,c=xs*sin(sqrt(xs));for(int i=0;i<d;i++)s+=c-x[i]*sin(sqrt(fabs(x[i])));return s;}
      case 7:{auto w=[&](int i){return 1+(x[i]-1)/4;};double a=sin(Pi*w(0));s=a*a;for(int i=0;i<d-1;i++){double q=w(i)-1,r=sin(Pi*w(i)+1);s+=q*q*(1+10*r*r);}double q=w(d-1)-1,r=sin(2*Pi*w(d-1));return s+q*q*(1+r*r);}
      case 8:{double b=0;for(int i=0;i<d;i++){s+=x[i]*x[i];b+=0.5*(i+1)*x[i];}return s+b*b+b*b*b*b;}
      // extra development functions
      case 9: for(int i=0;i<d;i++)s+=(i?1e6:1.0)*x[i]*x[i];return s;            // bent cigar
      case 10:for(int i=0;i<d;i++)s+=pow(10,6.0*i/(d-1))*x[i]*x[i];return s;    // ellipsoid
      case 11:{double a=0,b=0;for(int i=0;i<d;i++){double z=x[i]-1;a+=z*z;b+=z;}return pow(fabs(a-d),0.25)+(0.5*a+b)/d+0.5;} // happycat
      case 12:for(int i=0;i<d-1;i++){double a=sqrt(x[i]*x[i]+x[i+1]*x[i+1]),b=sin(50*pow(a,0.2));s+=sqrt(a)*(1+b*b);}s/=(d-1);return s*s; // schaffer F7
    } return NAN;
  }
  static void bounds(int id,double&a,double&b){static const double L[13]={0,100,30,5.12,32.768,600,500,10,5,100,100,5,100};b=L[id];a=-b;if(id==8)b=10;}
  static double opt(int id){return (id==2||id==7)?1.0:id==6?420.9687463599825:0.0;}
  Problem(int s,int id_,int d_,long mx):suite(s),id(id_),d(d_),maxFE(mx){
    double a=-100,b=100; if(s<=1)bounds(id,a,b); lo.assign(d,a);hi.assign(d,b);xb.assign(d,0);
    for(int i=0;i<NC;i++)curve[i]=NAN;
    if(s==1){ Rng r(777000+id*100+d); sh.resize(d);R.resize(d*d);t1.resize(d);t2.resize(d);
      double o=opt(id); for(int i=0;i<d;i++)sh[i]=0.5*(a+b)+0.4*(b-a)*(2*r.u()-1);
      for(double&v:R)v=r.n(); for(int i=0;i<d;i++){for(int j=0;j<i;j++){double q=0;for(int k=0;k<d;k++)q+=R[i*d+k]*R[j*d+k];for(int k=0;k<d;k++)R[i*d+k]-=q*R[j*d+k];}double q=0;for(int k=0;k<d;k++)q+=R[i*d+k]*R[i*d+k];q=sqrt(q);for(int k=0;k<d;k++)R[i*d+k]/=q;}
      (void)o; }
  }
  double fstar()const{ if(suite==17)return 100.0*id; static const double o[13]={0,300,400,600,800,900,1800,2000,2200,2300,2400,2600,2700}; return suite==22?o[id]:0; }
  double raw(const double*x){ double f;
    if(suite==17){c17::cec17_test_func((double*)x,&f,d,1,id);return f-fstar();}
    if(suite==1){double o=opt(id);for(int i=0;i<d;i++){double q=0;for(int k=0;k<d;k++)q+=R[i*d+k]*(x[k]-sh[k]);t1[i]=q+o;}
      if(id==6){double pen=0;for(int i=0;i<d;i++)if(fabs(t1[i])>500){double q=fabs(t1[i])-500;pen+=q*q;t1[i]=t1[i]>0?500:-500;}return base(id,t1.data(),d)+pen;}
      return base(id,t1.data(),d);}
    return base(id,x,d); }
  bool done()const{return fe>=maxFE;}
  double prog()const{return min(1.0,(double)fe/maxFE);}
  double operator()(const double*x){
    if(fe>=maxFE)return INFINITY; // never evaluated past the budget
    double f=raw(x); fe++; if(!(f==f))f=1e300;
    if(f<best){best=f;xb.assign(x,x+d);}
    while(ci<NC&&fe>=(long)((ci+1)*(double)maxFE/NC)){curve[ci++]=(float)best;}
    return f; }
};
// symmetric eigen-decomposition (Householder + implicit QL). V columns are eigenvectors.
inline void eigsym(int n,const Vec&A,Vec&V,Vec&w){ V=A;w.assign(n,0);Vec e(n,0.0);
  auto v=[&](int i,int j)->double&{return V[i*n+j];};
  for(int j=0;j<n;j++)w[j]=v(n-1,j);
  for(int i=n-1;i>0;i--){double sc=0,h=0;for(int k=0;k<i;k++)sc+=fabs(w[k]);
    if(sc==0){e[i]=w[i-1];for(int j=0;j<i;j++){w[j]=v(i-1,j);v(i,j)=0;v(j,i)=0;}}
    else{for(int k=0;k<i;k++){w[k]/=sc;h+=w[k]*w[k];}double f=w[i-1],g=sqrt(h);if(f>0)g=-g;e[i]=sc*g;h-=f*g;w[i-1]=f-g;for(int j=0;j<i;j++)e[j]=0;
      for(int j=0;j<i;j++){f=w[j];v(j,i)=f;g=e[j]+v(j,j)*f;for(int k=j+1;k<=i-1;k++){g+=v(k,j)*w[k];e[k]+=v(k,j)*f;}e[j]=g;}
      f=0;for(int j=0;j<i;j++){e[j]/=h;f+=e[j]*w[j];}double hh=f/(h+h);for(int j=0;j<i;j++)e[j]-=hh*w[j];
      for(int j=0;j<i;j++){f=w[j];g=e[j];for(int k=j;k<=i-1;k++)v(k,j)-=f*e[k]+g*w[k];w[j]=v(i-1,j);v(i,j)=0;}}
    w[i]=h;}
  for(int i=0;i<n-1;i++){v(n-1,i)=v(i,i);v(i,i)=1;double h=w[i+1];if(h!=0){for(int k=0;k<=i;k++)w[k]=v(k,i+1)/h;for(int j=0;j<=i;j++){double g=0;for(int k=0;k<=i;k++)g+=v(k,i+1)*v(k,j);for(int k=0;k<=i;k++)v(k,j)-=g*w[k];}}for(int k=0;k<=i;k++)v(k,i+1)=0;}
  for(int j=0;j<n;j++){w[j]=v(n-1,j);v(n-1,j)=0;}v(n-1,n-1)=1;e[0]=0;
  for(int i=1;i<n;i++)e[i-1]=e[i];e[n-1]=0;double f=0,tst=0,eps=pow(2,-52);
  for(int l=0;l<n;l++){tst=max(tst,fabs(w[l])+fabs(e[l]));int m=l;while(m<n-1){if(fabs(e[m])<=eps*tst)break;m++;}
    if(m>l){int it=0;do{it++;double g=w[l],p=(w[l+1]-g)/(2*e[l]),r=hypot(p,1.0);if(p<0)r=-r;w[l]=e[l]/(p+r);w[l+1]=e[l]*(p+r);double dl1=w[l+1],h=g-w[l];for(int i=l+2;i<n;i++)w[i]-=h;f+=h;
        p=w[m];double c=1,c2=c,c3=c,el1=e[l+1],s=0,s2=0;for(int i=m-1;i>=l;i--){c3=c2;c2=c;s2=s;g=c*e[i];h=c*p;r=hypot(p,e[i]);e[i+1]=s*r;s=e[i]/r;c=p/r;p=c*w[i]-s*g;w[i+1]=h+s*(c*g+s*w[i]);
          for(int k=0;k<n;k++){h=v(k,i+1);v(k,i+1)=s*v(k,i)+c*h;v(k,i)=c*v(k,i)-s*h;}}
        p=-s*s2*c3*el1*e[l]/dl1;e[l]=s*p;w[l]=c*p;}while(fabs(e[l])>eps*tst&&it<60);}
    w[l]+=f;e[l]=0;}
}
