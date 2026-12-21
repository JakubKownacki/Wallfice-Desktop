"""Bounded read-only traversal of deleted directory entries. No mounting or writes."""
from collections import deque
from functools import lru_cache
import re
import zlib


def integer(data, offset, width=4):
    return int.from_bytes(data[offset:offset+width], 'little')


def partitions(read, end):
    """Raw volumes and primary MBR / CRC-checked GPT partitions."""
    boot = read(0, 512)
    if boot[3:11] in (b'EXFAT   ', b'NTFS    ') or boot[82:87] == b'FAT32' or boot[54:57] == b'FAT':
        yield 0, end
        return
    if boot[510:512] != b'\x55\xaa':
        yield 0, end
        return
    rows = [boot[i:i+16] for i in range(446, 510, 16)]
    if any(row[4] == 0xee for row in rows):
        for sector in (512, 4096):
            header = read(sector, sector)
            if header[:8] != b'EFI PART':
                continue
            size = integer(header, 12)
            if not 92 <= size <= len(header) or zlib.crc32(header[:16]+bytes(4)+header[20:size]) != integer(header,16):
                continue
            width, count = integer(header,84), integer(header,80)
            start = integer(header,72,8)*sector
            if not (128 <= width <= 4096 and 0 < count <= 4096 and start+count*width <= end):
                continue
            table = read(start, count*width)
            if zlib.crc32(table) != integer(header,88):
                continue
            for i in range(0,len(table),width):
                if not any(table[i:i+16]):
                    continue
                a = integer(table,i+32,8)
                b = integer(table,i+40,8)
                if integer(header,40,8) <= a <= b <= integer(header,48,8) and (b+1)*sector <= end:
                    yield a*sector,(b+1)*sector
            return
        return
    used = False
    for row in rows:
        a, n = integer(row,8), integer(row,12)
        if row[4] in (1,4,6,7,11,12,14,0x1b,0x1c) and a and n and (a+n)*512 <= end:
            yield a*512, (a+n)*512
            used = True
    if not used:
        yield 0, end


def clean(text):
    return re.sub(r'[\x00-\x1f\u202a-\u202e\u2066-\u2069\\/:*?"<>|]', '_', text)[:255].strip(' .')


def long_name(items, short, erased):
    if not items or len(items)>20 or any(x[11]!=15 or x[12] or x[26:28]!=b'\0\0' or x[13]!=items[0][13] for x in items):
        return ''
    checksum = items[0][13]
    # The first short-name byte disappears. Undo the remaining ten checksum steps.
    for b in reversed(short[1:11]):
        checksum = (checksum-b)&255
        checksum = ((checksum << 1) | (checksum >> 7)) & 255
    if not erased and (short[0]!=checksum or any(x[0] != (len(items)-i | (64 if i==0 else 0)) for i,x in enumerate(items))):
        return ''
    if erased and any(x[0]!=229 for x in items):
        return ''
    try:
        words = b''.join(x[1:11]+x[14:26]+x[28:] for x in reversed(items))
        return clean(words.decode('utf-16le').split('\0')[0].rstrip('\uffff'))
    except UnicodeError:
        return ''


def dos_entries(slots, width):
    lfn = []
    for row in slots:
        deleted = row[0]==229
        if row[11]==15:
            if row[0]!=229 and row[0]&64 or lfn and (lfn[-1][13]!=row[13] or (lfn[-1][0]==229)!=deleted):
                lfn.clear()
            lfn.append(row)
            if len(lfn)>20:
                lfn.clear()
            continue
        name = long_name(lfn,row,deleted)
        lfn.clear()
        if row[11]&0xc8 or row[0]==46:
            continue
        if not name:
            stem = (b'_'+row[1:8] if deleted else row[:8]).decode('cp852').rstrip()
            ext = row[8:11].decode('cp852').rstrip()
            name = clean(stem+('.'+ext if ext else ''))
        head = integer(row,26,2)
        if width==4:
            head |= (integer(row,20,2)&0xfff)<<16
        yield deleted, bool(row[11]&16), name, head, integer(row,28), False


def exfat_entries(slots):
    for first in slots:
        if first[0] not in (5,133) or not 2 <= first[1] <= 18:
            continue
        rest = [next(slots,b'') for _ in range(first[1])]
        flag = first[0]&128
        if not rest[0] or rest[0][0] != 64+flag or any(not x or x[0]!=65+flag for x in rest[1:]):
            continue
        data = rest[0]
        if not 0<data[3]<=15*(len(rest)-1):
            continue
        name = clean(b''.join(x[2:] for x in rest[1:])[:2*data[3]].decode('utf-16le','replace'))
        size = integer(data,24,8)
        if not flag and integer(data,8,8) < size:
            continue  # Uninitialized slack is not part of a recoverable file.
        yield not flag, bool(first[4]&16), name, integer(data,20), size, bool(data[1]&2)


class Volume:
    """One validated volume. Never assume that a deleted file still owns its clusters."""
    def __init__(self,read,start,end):
        self.read = read
        self.start = start
        h = read(start,512)
        if len(h)<512:raise ValueError
        u = lambda i,w=4: integer(h,i,w)
        self.fixed = None
        self.bitmap = None
        self.ex = h[3:11]==b'EXFAT   '
        if self.ex:
            if not 9<=h[108]<=12 or h[108]+h[109]>25 or h[110] not in (1,2):
                raise ValueError
            unit = 1<<h[108]
            self.cluster = unit<<h[109]
            self.kind,self.width = 'exFAT',4
            self.active = u(106,2)&1 if h[110]==2 else 0
            self.fat = start+(u(80)+self.active*u(84))*unit
            self.data = start+u(88)*unit
            self.root = u(96)
            self.count = u(92)
            fat_size = u(84)*unit
            total = u(72,8)*unit
        else:
            unit = u(11,2)
            if unit not in (512,1024,2048,4096) or not h[13] or h[13]&(h[13]-1) or h[16] not in (1,2) or not u(14,2):
                raise ValueError
            self.cluster = unit*h[13]
            self.width = 2 if u(22,2) else 4
            self.kind = 'FAT16' if self.width==2 else 'FAT32'
            fat_size = (u(22,2) or u(36))*unit
            self.fat = start+u(14,2)*unit
            root = self.fat+h[16]*fat_size
            self.root = u(44)&0x0fffffff
            self.data = root
            if self.width==2:
                self.fixed = (root,u(17,2)*32)
                self.data += ((self.fixed[1]+unit-1)//unit)*unit
                self.root = 0
            elif u(40,2)&128:
                self.fat += (u(40,2)&15)*fat_size
            total = (u(19,2) or u(32))*unit
            self.count = (start+total-self.data)//self.cluster
            if self.width==2 and not 4085<=self.count<65525:
                raise ValueError
        self.end = start+total
        if not (start<self.fat and self.fat+fat_size<=self.data and self.data+self.count*self.cluster<=self.end<=end
                and 0<self.count<=fat_size//self.width-2 and (self.fixed or 2<=self.root<self.count+2)):
            raise ValueError

    def address(self,n):
        return self.data+(n-2)*self.cluster

    def files(self,check,report):
        seen = set()
        queue = deque([(self.root,'/',0)])
        @lru_cache(maxsize=128)
        def block(address):
            return self.read(address,min(4096,self.end-address))
        def fat(n):
            pos = n*self.width
            return integer(block(self.fat+pos//4096*4096),pos%4096,self.width) & (0xffffffff if self.ex else 0x0fffffff)

        def slots(first,count):
            while (2<=first<self.count+2 or (first==0 and self.fixed)) and first not in seen and len(seen)<65536:
                check()
                seen.add(first)
                start,length = self.fixed if not first else (self.address(first),self.cluster)
                for pos in range(start,start+length,65536):
                    check()
                    chunk = self.read(pos,min(65536,start+length-pos))
                    for i in range(0,len(chunk)-31,32):
                        if not chunk[i]:
                            return
                        yield chunk[i:i+32]
                if not first or count==1:
                    break
                if count:
                    first+=1
                    count-=1
                else:
                    first = fat(first)
                    if first<2:
                        break

        def free(first,length,linear):
            amount=(length+self.cluster-1)//self.cluster
            if first+amount>self.count+2 or amount>16_777_216:
                return False
            if self.ex:
                if not self.bitmap:
                    return False
                offset,size=self.bitmap
                for n in range(first,first+amount):
                    if (n-first)%2048==0:
                        check()
                    byte,bit=divmod(n-2,8)
                    if byte>=size or block(offset+byte//4096*4096)[byte%4096]&(1<<bit):
                        return False
                    if not linear and n<first+amount-1 and fat(n)!=n+1:
                        return False
                return True
            for n in range(first,first+amount):
                if (n-first)%2048==0:
                    check()
                if fat(n)!=0:
                    return False
            return True

        if self.ex:
            for a in slots(self.root,0):
                if a[0]==129 and a[1]&1==self.active:
                    b,size=integer(a,20),integer(a,24,8)
                    offset=self.address(b)
                    if b>=2 and size==(self.count+7)//8 and offset+size<=self.end:
                        expected=(size+self.cluster-1)//self.cluster
                        for k in range(b,b+expected-1):
                            if (k-b)%1024==0:check()
                            if fat(k)!=k+1:break
                        else:
                            self.bitmap=(offset,size)
                    break
            seen.clear()
        while queue and len(seen)<65536:
            head,folder,count=queue.popleft()
            if head in seen:
                continue
            check()
            if not seen or len(seen)%64==0:
                report(f'{self.kind}  ·  przeszukano {len(seen)} bloków katalogów')
            stream=slots(head,count)
            for deleted,directory,name,first,length,linear in (exfat_entries(stream) if self.ex else dos_entries(stream,self.width)):
                if not name or not 2<=first<self.count+2:
                    continue
                if directory:
                    if not deleted and len(folder)<1024 and len(queue)<65536:
                        queue.append((first,folder+name+'/',(length+self.cluster-1)//self.cluster if linear else 0))
                elif deleted and length and free(first,length,linear):
                    yield self.address(first),length,name,folder
