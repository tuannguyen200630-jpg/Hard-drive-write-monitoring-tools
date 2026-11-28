from src.core.interfaces import Disk, Sample
from src.core.monitor import Monitor, format_bytes
from src.core.mock_disk import MockDiskProvider

def s(n): return Sample(Disk(0,'serial','model','SSD','C:'),n,n)
def test_large_delta():
    m=Monitor()
    p=MockDiskProvider([[s(2**62)],[s(2**62+100)]])
    assert m.update(p.sample(),0)[0].read_delta==0
    r=m.update(p.sample(),1)[0]
    assert r.read_delta==r.write_delta==r.read_speed==100

def test_reset_sleep_disconnect():
    m=Monitor()
    m.update([s(100)],0)
    assert m.update([s(10)],1)[0].read_delta==0
    r=m.update([s(200)],100)[0]
    assert r.read_delta==190 and r.read_speed==0
    m.update([],101)
    assert m.update([s(300)],102)[0].read_delta==0

def test_units():
    for n,u in [(1,'B'),(1000,'KB'),(10**6,'MB'),(10**9,'GB')]: assert format_bytes(n)=='1.00 '+u
