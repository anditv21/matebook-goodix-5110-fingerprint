#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <stdint.h>
#include "sigfm.h"
#define W 132
#define H 112
#define NP (W*H)
static int BOOST = 4, CROP = 2, EQ = 0;
static int rd(const char *p, uint16_t *px) {
  FILE *f = fopen(p, "rb"); if (!f) return -1;
  static uint8_t b[30000]; int n = fread(b, 1, sizeof b, f); fclose(f);
  uint8_t *d = b + 8; int k = 0;
  for (int i = 0; k < NP; i += 6) {
    uint8_t *c = d + i;
    px[k++] = ((c[0] & 0xf) << 8) + c[1]; px[k++] = (c[3] << 4) + (c[0] >> 4);
    px[k++] = ((c[5] & 0xf) << 8) + c[2]; px[k++] = (c[4] << 4) + (c[5] >> 4);
  }
  return n;
}
static int cmp(const void *a, const void *b) { return *(uint16_t*)a - *(uint16_t*)b; }
static void unsharp(uint8_t *img, int w, int h, int boost) {
  uint8_t *bl = malloc(w*h);
  for (int y=0;y<h;y++) for (int x=0;x<w;x++) { int s=0,wt=0;
    for (int dy=-1;dy<=1;dy++){int ny=y+dy; if(ny<0||ny>=h)continue;
      for(int dx=-1;dx<=1;dx++){int nx=x+dx; if(nx<0||nx>=w)continue; int q=(dx==0?2:1)*(dy==0?2:1); s+=q*img[ny*w+nx]; wt+=q;}}
    bl[y*w+x]=s/wt; }
  for (int i=0;i<w*h;i++){int v=boost*img[i]-(boost-1)*bl[i]; img[i]=v<0?0:v>255?255:v;}
  free(bl);
}
/* local contrast normalisation: (x - mean_r) / sd_r over a box window */
static void localnorm(float *f, int w, int h, int r) {
  float *o = malloc(sizeof(float)*w*h);
  for (int y=0;y<h;y++) for(int x=0;x<w;x++){ double s=0,q=0; int n=0;
    for(int yy=y-r;yy<=y+r;yy++){ if(yy<0||yy>=h)continue; for(int xx=x-r;xx<=x+r;xx++){ if(xx<0||xx>=w)continue; double v=f[yy*w+xx]; s+=v;q+=v*v;n++;}}
    double m=s/n, sd=sqrt(q/n-m*m)+1e-3; o[y*w+x]=(f[y*w+x]-m)/sd; }
  memcpy(f,o,sizeof(float)*w*h); free(o);
}
static uint8_t out[NP]; static int ow, oh;
static void process(uint16_t *fr, uint16_t *cal) {
  static uint16_t r[NP]; static uint8_t sq[NP];
  for (int i=0;i<NP;i++){ int v=(int)fr[i]-(int)cal[i]+0x8000; r[i]=v<0?0:v>65535?65535:v; }
  if (EQ) {
    static float f[NP]; for(int i=0;i<NP;i++) f[i]=r[i];
    localnorm(f, W, H, EQ);
    for(int i=0;i<NP;i++){ int v=(int)(128+f[i]*50); sq[i]=v<0?0:v>255?255:v; }
  } else {
    static uint16_t s[NP]; memcpy(s,r,sizeof s); qsort(s,NP,2,cmp);
    int lo=s[NP/200], hi=s[NP-1-NP/200];
    for(int i=0;i<NP;i++){ int v=(int)r[i]-lo; v=v*255/(hi-lo); sq[i]=v<0?0:v>255?255:v; }
  }
  if (BOOST>1) unsharp(sq, W, H, BOOST);
  ow=W-2*CROP; oh=H-2*CROP;
  for(int y=0;y<oh;y++) for(int x=0;x<ow;x++) out[y*ow+x]=sq[(y+CROP)*W+x+CROP];
}
int main(int argc, char **argv) {
  /* argv[1]=dir ; prints score matrix: rows = all images */
  if (getenv("BOOST")) BOOST=atoi(getenv("BOOST"));
  if (getenv("EQ")) EQ=atoi(getenv("EQ"));
  const char *dir=argv[1]; char p[512];
  static uint16_t cal[NP], fr[NP];
  const char *tags[4]={"r","o","t","m"}; int cnt[4]={20,6,3,3};
  SigfmImgInfo *info[64]; int n=0;
  for (int t=0;t<4;t++){
    snprintf(p,sizeof p,"%s/cal_%s.bin",dir,tags[t]); rd(p,cal);
    for(int i=0;i<cnt[t];i++){ snprintf(p,sizeof p,"%s/%s_%02d.bin",dir,tags[t],i); rd(p,fr); process(fr,cal);
      if (getenv("PGM")) { char q[512]; snprintf(q,sizeof q,"%s/%s_%02d.pgm",getenv("PGM"),tags[t],i); FILE*f=fopen(q,"wb"); fprintf(f,"P5 %d %d 255\n",ow,oh); fwrite(out,1,ow*oh,f); fclose(f);}
      info[n++]=sigfm_extract(out,ow,oh); }
  }
  for(int i=0;i<n;i++){ for(int j=0;j<n;j++) printf("%d ", i==j?-1:sigfm_match_score(info[i],info[j])); printf("\n"); }
  return 0;
}
