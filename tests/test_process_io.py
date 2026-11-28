from src.core.process_io import Ledger, ACTIVITY, ALL, PHYSICAL, CACHED, BOTH


def test_reuse_exit_and_rates():
    l = Ledger()
    l.tick({(9,1):('a','',100,200)},1)
    l.tick({(9,1):('a','',110,240)},2)
    assert l.rates[(9,1),None] == (5,20)
    l.tick({},1)
    l.tick({(9,2):('b','',1,2)},1)
    assert l.total[(9,1),None] == [10,40]
    assert l.total[(9,2),None] == [0,0]
    assert not list(l.rows(CACHED,ALL,ACTIVITY[1],'',{}))


def test_sources_disk_search_and_write_threshold():
    l = Ledger()
    key = 9,1
    l.record(key,0,1,400)
    l.tick({key:('brave.exe','',5,5)},1)
    l.tick({key:('brave.exe','',15,25)},2)
    volumes = {0:'C:'}
    def rows(source,drive,query):
        return list(l.rows(source,drive,ACTIVITY[2],query,volumes))
    assert rows(BOTH,ALL,'BRAVE')[0][-1][3::4] == [400,20]
    assert rows(PHYSICAL,'C:','9')
    assert not rows(CACHED,'C:','')
    assert not rows(PHYSICAL,'F:','')
    assert not rows(BOTH,ALL,'other')


def test_extent_filter_distinguishes_partitions_and_unmapped_io():
    from src.core.process_io import physical_location
    ranges = {0:[(0,100,'C:'),(100,200,'F:')]}
    assert physical_location(ranges,0,110,10)=='F:'
    assert physical_location(ranges,0,95,10)=='Disk 0'
