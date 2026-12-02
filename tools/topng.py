import sys, zlib, struct
def decode(d):
    px=[]
    for i in range(0,len(d)-5,6):
        c=d[i:i+6]
        px+=[((c[0]&0xf)<<8)+c[1],(c[3]<<4)+(c[0]>>4),((c[5]&0xf)<<8)+c[2],(c[4]<<4)+(c[5]>>4)]
    return px
def png(path, W, H, rows):
    raw=b''.join(b'\0'+bytes(r) for r in rows)
    def ch(t,d): return struct.pack('>I',len(d))+t+d+struct.pack('>I',zlib.crc32(t+d)&0xffffffff)
    open(path,'wb').write(b'\x89PNG\r\n\x1a\n'+ch(b'IHDR',struct.pack('>IIBBBBB',W,H,8,0,0,0,0))+ch(b'IDAT',zlib.compress(raw))+ch(b'IEND',b''))
def save(px, W, path, scale=4, sub=None):
    if sub: px=[a-b for a,b in zip(px,sub)]
    H=len(px)//W
    v=sorted(px); lo=v[len(v)//100]; hi=v[len(v)*99//100]; hi=max(hi,lo+1)
    rows=[]
    for y in range(H):
        r=[max(0,min(255,(px[y*W+x]-lo)*255//(hi-lo))) for x in range(W) for _ in range(scale)]
        rows += [r]*scale
    png(path, W*scale, H*scale, rows)
if __name__=='__main__':
    d=open(sys.argv[1],'rb').read()
    sub=decode(open(sys.argv[4],'rb').read()[8:-5]) if len(sys.argv)>4 else None
    save(decode(d[8:-5]), int(sys.argv[2]), sys.argv[3], sub=sub)
