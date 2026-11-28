import pytest
from src.storage.database import Database

def test_daily_and_serial(tmp_path):
    path=tmp_path/'db'
    db=Database(path)
    db.add('a','2026-11-28',2**64,10)
    db.add('a','2026-11-28',1,20)
    db.add('a','2026-11-29',2,30)
    db.add('b','2026-11-28',100,100)
    db.close()
    db=Database(path)
    assert db.total('a','2026-11-28')==(2**64+1,30)
    assert db.total('a')==(2**64+3,60)
    with pytest.raises(ValueError): db.add('a','x',-1,0)
    db.close()
