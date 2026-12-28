"""Removes the text chunk holding the local file path from finished frames. Pixel data (IDAT) is copied byte for byte."""
import struct,pathlib,os,sys,time,hashlib
R=pathlib.Path(__file__).resolve().parent.parent/"04_render"; n=0
def chunks(b):
    p=8
    while p<len(b):
        l=struct.unpack(">I",b[p:p+4])[0]; yield b[p+4:p+8],b[p+8:p+8+l],b[p:p+12+l]; p+=12+l
idat=lambda b:hashlib.sha256(b"".join(d for t,d,_ in chunks(b) if t==b"IDAT")).digest()
for f in sorted(R.glob("S*/S*.png")):
    if time.time()-f.stat().st_mtime<20: continue
    with open(f,"rb") as h: head=h.read(8192)
    if b"tEXtFile\0" not in head: continue
    b=f.read_bytes(); new=b[:8]+b"".join(raw for t,d,raw in chunks(b) if not(t==b"tEXt" and d.startswith(b"File\0")))
    assert idat(b)==idat(new) and new.endswith(b"IEND\xaeB`\x82"),f
    st=f.stat(); t=f.with_suffix(".tmp"); t.write_bytes(new); os.utime(t,(st.st_atime,st.st_mtime)); os.replace(t,f); n+=1
print("stripped",n)
