"""Read an x64 PE's resource-101 cabinet without running the executable."""
import struct,sys,hashlib,json
from pathlib import Path
def read_pe(path):
 data=Path(path).read_bytes();pe=struct.unpack_from('<I',data,0x3c)[0]
 assert data[:2]==b'MZ' and data[pe:pe+4]==b'PE\x00\x00'
 machine,nsects,_,_,_,opt_size,_=struct.unpack_from('<HHIIIHH',data,pe+4)
 opt=pe+24;assert machine==0x8664 and struct.unpack_from('<H',data,opt)[0]==0x20b
 subsystem=struct.unpack_from('<H',data,opt+68)[0]
 sections=[]
 for i in range(nsects):
  off=opt+opt_size+40*i;size,rva,rawsize,raw=struct.unpack_from('<IIII',data,off+8);sections.append((rva,max(size,rawsize),raw))
 def offset(rva):
  for start,size,raw in sections:
   if start<=rva<start+size:return raw+rva-start
  raise ValueError('Unmapped RVA '+hex(rva))
 resource_rva,resource_size=struct.unpack_from('<II',data,opt+112+16);root=offset(resource_rva)
 def entries(rel):
  count=sum(struct.unpack_from('<HH',data,root+rel+12));return [struct.unpack_from('<II',data,root+rel+16+8*i) for i in range(count)]
 def child(rel,id):
  return next(v&0x7fffffff for name,v in entries(rel) if name==id)
 lang=entries(child(child(0,10),101))[0][1]&0x7fffffff
 rva,size=struct.unpack_from('<II',data,root+lang)
 payload=data[offset(rva):offset(rva)+size]
 assert payload[:4]==b'MSCF' and struct.unpack_from('<I',payload,8)[0]==size
 return payload,dict(PE64=machine==0x8664,GUI=subsystem==2,cab_size=size,cab_sha256=hashlib.sha256(payload).hexdigest())
if __name__=='__main__':
 cab,report=read_pe(sys.argv[1]);Path(sys.argv[2]).write_bytes(cab);print(json.dumps(report))
