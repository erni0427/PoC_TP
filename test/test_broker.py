import pytest
from broker import Broker

class Dummy:
    def __init__(self):
        self.received = []
    def cb(self, message):
        self.received.append(message)

def test_publish_delivers_to_neighbors():
    b = Broker(radio=2)
    d1 = Dummy(); d2 = Dummy(); d3 = Dummy()
    b.register_agent('a1',(0,0),'t1',d1.cb)
    b.register_agent('a2',(1,0),'t2',d2.cb)
    b.register_agent('a3',(10,10),'t3',d3.cb)
    msg = {'header':{'type':'test','origin':'a1','origin_pos':[0,0],'msg_id':'m1','timestamp':0,'seq':1}, 'payload':{}}
    res = b.publish('a1','t1',msg)
    assert 'a2' in res.get('delivered')
    assert 'a3' not in res.get('delivered')

def test_duplicate_blocking():
    b = Broker()
    d = Dummy()
    b.register_agent('a1',(0,0),'t1',d.cb)
    b.register_agent('a2',(1,0),'t2',d.cb)
    msg = {'header':{'msg_id':'dup1','type':'x','origin':'a1','origin_pos':[0,0],'timestamp':0}}
    r1 = b.publish('a1','t1',msg)
    r2 = b.publish('a1','t1',msg)
    assert r1['status'] == 'ok'
    assert r2['status'] == 'duplicate'
