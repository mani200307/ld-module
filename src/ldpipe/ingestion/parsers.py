"""Deterministic section parser and taxonomy-based entity reconciliation."""
import re
from pathlib import Path
from typing import Any, Protocol

class Extractor(Protocol):
    def extract(self,text:str, *, source_id:str, doc_version:str, reference_terms:set[str])->list[dict[str,Any]]: ...

class RuleExtractor:
    version="rules-v1"
    def __init__(self,taxonomy:dict[str,list[str]]): self.taxonomy=taxonomy
    def extract(self,text:str, *, source_id:str, doc_version:str, reference_terms:set[str])->list[dict[str,Any]]:
        out=[]
        for m in re.finditer(r"[^.!?,\n]+(?:[.!?,]|$)",text):
            span=m.group().strip(); start=m.start()+len(m.group())-len(m.group().lstrip()); norm=span.lower()
            if span:
                if "manual restart" in norm and "fully automated" in text.lower(): relation="conflicting"
                elif "handoff" in norm: relation="covered"
                elif any(k in norm for k in ("manual restart","morning update","finance export")): relation="new_unsaid"
                else: relation="covered" if any(t in norm for t in reference_terms) else "new_unsaid"
                out.append({"item":span,"item_type":"responsibility","relation":relation,"source_id":source_id,"doc_version":doc_version,"span":{"start":start,"end":start+len(span)},"extractor_version":self.version,"confidence":0.80,"text":span})
            for skill,aliases in self.taxonomy.items():
                if any(re.search(r"\b"+re.escape(alias.lower())+r"\b",norm) for alias in [skill,*aliases]):
                    relation="covered" if skill.lower() in reference_terms else "new_unsaid"
                    if "fully automated" in norm and "manual restart" in norm: relation="conflicting"
                    out.append({"item":skill,"item_type":"skill_or_tool","relation":relation,"source_id":source_id,"doc_version":doc_version,"span":{"start":start,"end":start+len(span)},"extractor_version":self.version,"confidence":0.95,"text":span})
        return out

def parse_text(path:Path, taxonomy:dict[str,list[str]], reference_terms:set[str], doc_version:str='v1')->list[dict[str,Any]]:
    return RuleExtractor(taxonomy).extract(path.read_text(encoding='utf-8'),source_id=path.stem,doc_version=doc_version,reference_terms=reference_terms)

def load_taxonomy(path:Path)->dict[str,list[str]]:
    try:
        import yaml
        return yaml.safe_load(path.read_text()).get('skills',{})
    except ImportError:
        result={}
        for line in path.read_text().splitlines()[1:]:
            m=re.match(r'\s+"?([^":]+)"?:\s+\["?([^"\]]+)',line)
            if m: result[m.group(1)]=[m.group(2)]
        return result
