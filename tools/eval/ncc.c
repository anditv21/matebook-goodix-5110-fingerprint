#define main ev_main
#include "ev.c"
#undef main
extern float g_last_tx, g_last_ty, g_last_c, g_last_s;
static uint8_t IM[64][NP];
/* NCC of a vs b warped by (c,s,tx,ty): b(x') with x' = R x + t ; returns ncc and overlap fraction */
static float ncc(const uint8_t *a, const uint8_t *b, int w, int h, float c, float s, float tx, float ty, float *ov) {
  double sa=0,sb=0,saa=0,sbb=0,sab=0; int n=0;
  for (int y=0;y<h;y++) for(int x=0;x<w;x++){
    float X=c*x - s*y + tx, Y=s*x + c*y + ty;
    int xi=(int)floorf(X), yi=(int)floorf(Y); if(xi<0||yi<0||xi>=w-1||yi>=h-1) continue;
    float fx=X-xi, fy=Y-yi;
    float bv=(1-fx)*(1-fy)*b[yi*w+xi]+fx*(1-fy)*b[yi*w+xi+1]+(1-fx)*fy*b[(yi+1)*w+xi]+fx*fy*b[(yi+1)*w+xi+1];
    float av=a[y*w+x]; sa+=av; sb+=bv; saa+=av*av; sbb+=bv*bv; sab+=av*bv; n++; }
  *ov=(float)n/(w*h); if(n<100) return 0;
  double ma=sa/n, mb=sb/n; double cov=sab/n-ma*mb, va=saa/n-ma*ma, vb=sbb/n-mb*mb;
  return cov/sqrt(va*vb+1e-9);
}
int main(int argc,char**argv){
  static uint16_t cal[NP], fr[NP]; char p[512];
  const char *tags[4]={"r","o","t","m"}; int cnt[4]={20,6,3,3};
  SigfmImgInfo *info[64]; int n=0;
  for(int t=0;t<4;t++){ snprintf(p,sizeof p,"%s/cal_%s.bin",argv[1],tags[t]); rd(p,cal);
    for(int i=0;i<cnt[t];i++){ snprintf(p,sizeof p,"%s/%s_%02d.bin",argv[1],tags[t],i); rd(p,fr); process(fr,cal); memcpy(IM[n],out,ow*oh); info[n++]=sigfm_extract(out,ow,oh);} }
  for(int i=0;i<n;i++){ for(int j=0;j<n;j++){
      if(i==j){printf("-1:0:0 ");continue;}
      int s=sigfm_match_score(info[i],info[j]); float ov=0, r=0;
      if(s>=5) r=ncc(IM[i],IM[j],ow,oh,g_last_c,g_last_s,g_last_tx,g_last_ty,&ov);
      printf("%d:%.2f:%.2f ",s,r,ov);} printf("\n"); }
}
