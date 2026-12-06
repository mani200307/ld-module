"""Persistent vector interface with deterministic TF-IDF fallback."""
import json, math, re
from collections import Counter
from pathlib import Path
from typing import Protocol
from ldpipe.config import VECTOR
class Embedder(Protocol):
    def embed(self,texts:list[str])->list[list[float]]: ...
class TfidfEmbedder:
    def embed(self,texts:list[str])->list[list[float]]:
        tokens=[re.findall(r"[a-z0-9]+",t.lower()) for t in texts]; vocab=sorted({x for row in tokens for x in row}); out=[]
        for row in tokens:
            c=Counter(row); vec=[float(c[w]) for w in vocab]; norm=math.sqrt(sum(x*x for x in vec)) or 1; out.append([x/norm for x in vec])
        return out
class MiniLMEmbedder:
    def __init__(self):
        from sentence_transformers import SentenceTransformer
        self.model=SentenceTransformer('all-MiniLM-L6-v2',local_files_only=True)
    def embed(self,texts:list[str])->list[list[float]]: return self.model.encode(texts).tolist()
def get_embedder()->Embedder:
    try: return MiniLMEmbedder()
    except (ImportError, OSError, RuntimeError): return TfidfEmbedder()

def _chroma_client(path:Path):
    """Create a local Chroma client with product telemetry disabled."""
    import chromadb
    from chromadb.config import Settings
    return chromadb.PersistentClient(path=str(path),settings=Settings(anonymized_telemetry=False))

def init_store(path:Path=VECTOR)->str:
    path.mkdir(parents=True,exist_ok=True)
    try:
        client=_chroma_client(path)
        for name in ('jd_chunks','rubric_chunks','poc_guide_chunks','module_chunks'): client.get_or_create_collection(name)
        return 'chromadb'
    except ImportError:
        # Keep fallback records in a small local JSON store behind the same API.
        for name in ('jd_chunks','rubric_chunks','poc_guide_chunks','module_chunks'):
            f=path/f'{name}.json'
            if not f.exists(): f.write_text('[]\n')
        return 'tfidf-json-fallback'
def add_document(collection:str,doc_id:str,text:str,metadata:dict,path:Path=VECTOR)->None:
    try:
        c=_chroma_client(path).get_or_create_collection(collection)
        c.upsert(ids=[doc_id],documents=[text],metadatas=[metadata])
    except ImportError:
        p=path/f'{collection}.json'; rows=json.loads(p.read_text()) if p.exists() else []
        rows=[r for r in rows if r['id']!=doc_id]; rows.append({'id':doc_id,'text':text,'metadata':metadata})
        p.write_text(json.dumps(rows,sort_keys=True,indent=2)+'\n')

def _tokens(text:str)->list[str]: return re.findall(r'[a-z0-9]+',text.lower())
def index_module_documents(modules:list[dict],path:Path=VECTOR)->None:
    """Index gated module documents using local fixed-vocabulary TF-IDF vectors."""
    path.mkdir(parents=True,exist_ok=True)
    docs=[f"{m['title']} {' '.join(m.get('skills') or [])} tracks {' '.join(m.get('tracks') or [])}" for m in modules]
    token_rows=[_tokens(x) for x in docs]; vocab=sorted({t for row in token_rows for t in row})
    df={t:sum(t in row for row in token_rows) for t in vocab}
    def vec(tokens):
        counts=Counter(tokens); vals=[counts[t]*math.log((len(token_rows)+1)/(df[t]+1)) for t in vocab]
        norm=math.sqrt(sum(x*x for x in vals)) or 1.0; return [x/norm for x in vals]
    vectors=[vec(row) for row in token_rows]
    metadata=[{"source_id":m['module_id'],"source_type":"module","employee_id":"","role_id":"","version":m['version'],"effective_date":"2026-01-01","chunk_index":i,"purpose_tag":"learning_plan","extractor_version":"catalogue-v1"} for i,m in enumerate(modules)]
    (path/'module_vocab.json').write_text(json.dumps({"vocabulary":vocab,"document_frequency":df,"count":len(modules)},sort_keys=True)+'\n')
    try:
        client=_chroma_client(path); collection=client.get_or_create_collection('module_chunks')
        # Re-index atomically at catalogue refresh; IDs are stable module IDs.
        if modules:
            collection.upsert(ids=[m['module_id'] for m in modules],documents=docs,embeddings=vectors,metadatas=metadata)
    except ImportError:
        (path/'module_chunks.json').write_text(json.dumps([{"id":m['module_id'],"document":d,"embedding":v,"metadata":md} for m,d,v,md in zip(modules,docs,vectors,metadata)],sort_keys=True,indent=2)+'\n')

def search_modules(query:str,top_k:int=10,path:Path=VECTOR)->list[tuple[str,float]]:
    """Return module IDs ranked by cosine similarity without network access."""
    index=json.loads((path/'module_vocab.json').read_text()); vocab=index['vocabulary']; df=index['document_frequency']; qtokens=_tokens(query); counts=Counter(qtokens)
    q=[counts[t]*math.log((index['count']+1)/(df[t]+1)) for t in vocab]; norm=math.sqrt(sum(x*x for x in q)) or 1.0; q=[x/norm for x in q]
    try:
        c=_chroma_client(path).get_collection('module_chunks')
        result=c.query(query_embeddings=[q],n_results=top_k,include=['distances'])
        return [(mid,1.0-dist) for mid,dist in zip(result['ids'][0],result['distances'][0])]
    except (ImportError, Exception):
        rows=json.loads((path/'module_chunks.json').read_text()); scores=[]
        for row in rows:
            score=sum(a*b for a,b in zip(q,row['embedding']))
            scores.append((row['id'],score))
        return sorted(scores,key=lambda x:(-x[1],x[0]))[:top_k]
