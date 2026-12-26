"""Small, deterministic FAT16 ESP with EFI/BOOT/BOOTX64.EFI as its only file."""
from pathlib import Path
from struct import pack_into
import sys

block, clustersize, sectors, fatsize = 512, 1024, 16384, 32
image = bytearray(block * sectors)
image[:11] = b'\xeb\x3c\x90LINDEN  '
pack_into('<HBHBHHBHHHII',image,11,512,2,1,2,512,sectors,248,fatsize,32,64,0,0)
pack_into('<BBBI11s8s', image,36,128,0,41,0x4c494e44,b'LINDENEFI  ',b'FAT16   ')
image[510:512] = b'\x55\xaa'
root=(1+fatsize*2)*block
data=root+512*32
fat=bytearray(fatsize*block)
pack_into('<HHHH',fat,0,0xfff8,0xffff,0xffff,0xffff)
payload=Path(sys.argv[1]).read_bytes()
assert 0 < len(payload) < len(image)-data-2*clustersize
count=(len(payload)+clustersize-1)//clustersize
for i in range(4,4+count):
    pack_into('<H',fat,2*i,i+1 if i<3+count else 0xffff)
for start in (block,(1+fatsize)*block):
    image[start:start+len(fat)]=fat
def entry(pos,name,cluster,length=0):
    pack_into('<11sB',image,pos,name.encode(),32 if length else 16)
    pack_into('<HHI',image,pos+24,0x5c21,cluster,length)
entry(root,'EFI        ',2)
for current,parent,offset in [(2,0,data),(3,2,data+clustersize)]:
    entry(offset,'.          ',current)
    entry(offset+32,'..         ',parent)
entry(data+64,'BOOT       ',3)
entry(data+clustersize+64,'BOOTX64 EFI',4,len(payload))
start=data+clustersize*2
image[start:start+len(payload)]=payload
Path(sys.argv[2]).write_bytes(image)
