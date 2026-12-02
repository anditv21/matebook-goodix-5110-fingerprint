#define main ev_main
#include "ev.c"
#undef main
static uint8_t IM[32][NP];
int main(int argc,char**argv){
  static uint16_t cal[NP], fr[NP]; char p[512]; static uint8_t tmp[NP];
  SigfmImgInfo *g[20], *fx[20], *fy[20], *rot[20];
  snprintf(p,sizeof p,"%s/cal_r.bin",argv[1]); rd(p,cal);
  for(int i=0;i<20;i++){ snprintf(p,sizeof p,"%s/r_%02d.bin",argv[1],i); rd(p,fr); process(fr,cal); memcpy(IM[i],out,ow*oh);
    g[i]=sigfm_extract(IM[i],ow,oh);
    for(int y=0;y<oh;y++)for(int x=0;x<ow;x++) tmp[y*ow+x]=IM[i][y*ow+(ow-1-x)]; fx[i]=sigfm_extract(tmp,ow,oh);
    for(int y=0;y<oh;y++)for(int x=0;x<ow;x++) tmp[y*ow+x]=IM[i][(oh-1-y)*ow+x]; fy[i]=sigfm_extract(tmp,ow,oh);
    for(int y=0;y<oh;y++)for(int x=0;x<ow;x++) tmp[y*ow+x]=IM[i][(oh-1-y)*ow+(ow-1-x)]; rot[i]=sigfm_extract(tmp,ow,oh); }
  /* print rows: probe kinds: genuine i vs j ; mirrorX i vs j ; mirrorY ; rot180 */
  for(int i=0;i<20;i++){ for(int j=0;j<20;j++) printf("%d ", i==j?-1:sigfm_match_score(g[i],g[j])); printf("\n"); }
  for(int i=0;i<20;i++){ for(int j=0;j<20;j++) printf("%d ", sigfm_match_score(fx[i],g[j])); printf("\n"); }
  for(int i=0;i<20;i++){ for(int j=0;j<20;j++) printf("%d ", sigfm_match_score(fy[i],g[j])); printf("\n"); }
  for(int i=0;i<20;i++){ for(int j=0;j<20;j++) printf("%d ", sigfm_match_score(rot[i],g[j])); printf("\n"); }
}
