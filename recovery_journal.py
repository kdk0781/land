"""Crash-safe per-service checkpoints, bound to the source snapshot."""
import hashlib
import json
import os
import shutil
from pathlib import Path

def encode(obj):
    return json.dumps(obj,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf-8')

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None

def atomic(path, obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+'.tmp')
    with tmp.open('wb') as stream:
        stream.write(encode(obj)); stream.flush(); os.fsync(stream.fileno())
    os.replace(tmp,path)

def read(path):
    return json.loads(path.read_text(encoding='utf-8'))

class Journal:
    def __init__(self, directory, base, targets, parts):
        self.dir=directory;self.meta=directory/'meta.json';self.base=base
        self.resumed=False
        if self.meta.exists():
            meta=read(self.meta)
            if meta['base']!=digest(base):
                if meta.get('completed') and meta['completed']==digest(base):
                    self.clear()
                else:
                    raise ValueError('복구 원본 변경: 체크포인트 보존, 수동 병합 필요')
        if self.meta.exists():
            self.header=read(self.meta);self.resumed=True
        else:
            self.header={'version':1,'base':digest(base),'targets':targets}
            if targets:atomic(self.meta,self.header)
        # Mark originally requested services pending, then overlay durable
        # per-service results (including independent successful zero responses).
        for code,(trade,rent) in self.header['targets'].items():
            part=dict(parts.get(code,{'rows':[],'firstSeen':[],'tradeAt':None,'rentAt':None}))
            if trade:part['tradePending']=True
            if rent:part['rentPending']=True
            p=self.dir/(code+'.json')
            if p.exists():part=read(p)
            parts[code]=part

    def extend(self,targets):
        if not targets:return
        changed=False
        for code,(t,r) in targets.items():
            old=self.header['targets'].get(code,[False,False])
            new=[bool(t or old[0]),bool(r or old[1])]
            if new!=old:self.header['targets'][code]=new;changed=True
        if changed or not self.meta.exists():atomic(self.meta,self.header)

    def record(self,code,part):
        atomic(self.dir/(code+'.json'),part)

    def finalize(self,obj):
        if self.meta.exists():
            self.header['completed']=hashlib.sha256(encode(obj)).hexdigest()
            atomic(self.meta,self.header)

    def clear(self):
        if self.dir.exists():shutil.rmtree(self.dir)
