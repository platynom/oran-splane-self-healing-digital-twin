"""Packet-level attacker transforms on recorded pcaps. Only the attacker's own frames are changed or removed."""
import dpkt, struct
ATT=bytes.fromhex('8cdcd4541d1f'); GM=bytes.fromhex('2c58b9943fba'); GMID=bytes.fromhex('2c58b9fffe943fba')
def is_att(buf):
    if len(buf)<14+34 or buf[12:14]!=b'\x88\xf7': return False
    if buf[6:12]==ATT: return True
    p=buf[14:]
    return buf[6:12]==GM and (p[0]&0x0F)==0x0B and len(p)>=46 and p[44:46]==b'\x00\x00'   # c3 forged Announce
def transform(pin,pout,name,state):
    w=dpkt.pcap.Writer(open(pout,'wb')); r=dpkt.pcap.Reader(open(pin,'rb')); k=0; t0=None
    gmseq={}  # last genuine GM sequenceId per messageType
    for ts,buf in r:
        ts=float(ts); t0=ts if t0 is None else t0
        if len(buf)>=14+34 and buf[12:14]==b'\x88\xf7' and buf[6:12]==GM and not is_att(buf):
            gmseq[buf[14]&0x0F]=struct.unpack('!H',buf[14+30:14+32])[0]
        if not is_att(buf): w.writepkt(buf,ts); continue
        k+=1; b=bytearray(buf); p=14; mt=b[p]&0x0F
        keep=True
        if name.startswith('thin'):
            pct=float(name[4:]); keep=((k*pct)%100)<pct          # deterministic keep of pct %
        elif name.startswith('duty'):
            period=float(name[4:]); keep=((ts-t0)%period)<1.0
        elif name=='spoofmac':
            b[6:12]=GM
        elif name=='spoofid':
            b[6:12]=GM; b[p+20:p+28]=GMID
            s=gmseq.get(mt); 
            if s is not None: b[p+30:p+32]=struct.pack('!H',(s+1)&0xFFFF)
        elif name=='legalcontent':
            if mt==0x0B:
                if b[6:12]==GM:                              # c3 forged Announce made legal-looking
                    b[p+44:p+46]=struct.pack('!H',37); b[p+7]&=~0x03 & 0xFF
                else:                                        # a2 rogue Announce: priority1 128, win BMCA with clockClass 6 / priority2 0
                    b[p+47]=128; b[p+48]=6; b[p+52]=0
        elif name=='worst':
            keep=((k*10)%100)<10 and ((ts-t0)%5.0)<1.0
            b[6:12]=GM; b[p+20:p+28]=GMID
        if keep: w.writepkt(bytes(b),ts)
    w.close()
VARIANTS=['orig','thin50','thin25','thin10','thin5','thin2','thin1','duty3','duty5','duty10','spoofmac','spoofid','legalcontent','worst']
