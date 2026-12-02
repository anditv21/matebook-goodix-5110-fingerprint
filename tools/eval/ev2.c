#define main ev_main
#include "ev.c"
#undef main
/* usage: ev2 dir:tag:count ... ; prints label row then score matrix */
int main(int argc,char**argv){
  static uint16_t cal[NP], fr[NP]; char p[512], lab[64][8]; SigfmImgInfo *info[128]; int n=0;
  for(int a=1;a<argc;a++){ char dir[400], tag[8]; int cnt; sscanf(argv[a],"%399[^:]:%7[^:]:%d",dir,tag,&cnt);
    snprintf(p,sizeof p,"%s/cal_%s.bin",dir,tag); rd(p,cal);
    for(int i=0;i<cnt;i++){ snprintf(p,sizeof p,"%s/%s_%02d.bin",dir,tag,i); rd(p,fr); process(fr,cal); snprintf(lab[n],8,"%s",tag); info[n++]=sigfm_extract(out,ow,oh);} }
  for(int i=0;i<n;i++) printf("%s ",lab[i]); printf("\n");
  for(int i=0;i<n;i++){ for(int j=0;j<n;j++) printf("%d ", i==j?-1:sigfm_match_score(info[i],info[j])); printf("\n"); }
}
