"""Indian PII detection and masking; reports contain categories/counts only."""
import hashlib,re
from typing import Any
PATTERNS={
 "aadhaar":re.compile(r"(?<!\d)(?:\d{4}[ -]?){2}\d{4}(?!\d)"),
 "pan":re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b",re.I),
 "phone":re.compile(r"(?<!\d)(?:\+91[ -]?)?[6-9]\d{9}(?!\d)"),
 "email":re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",re.I),
 "address":re.compile(r"(?im)\b(?:address|street|residential address|pin code)\s*[:=-]\s*[^\n,;]+"),
}
TOKENS={"aadhaar":"[AADHAAR_MASKED]","pan":"[PAN_MASKED]","phone":"[PHONE_MASKED]","email":"[EMAIL_MASKED]","address":"[ADDRESS_MASKED]"}
def detect(text:str)->dict[str,int]:
    """Return category counts without disclosing matched values."""
    return {kind:len(pattern.findall(text)) for kind,pattern in PATTERNS.items() if pattern.search(text)}
def mask(text:str,salt:str)->tuple[str,dict[str,int],dict[str,list[str]]]:
    """Mask matches and return category counts plus salted hashes for joins."""
    counts={}; hashes={}
    for kind,pattern in PATTERNS.items():
        found=list(pattern.finditer(text))
        if not found: continue
        counts[kind]=len(found); hashes[kind]=[hashlib.sha256((salt+m.group().encode() .decode()).encode()).hexdigest() for m in found]
        text=pattern.sub(TOKENS[kind],text)
    return text,counts,hashes
def mask_value(value:Any,salt:str)->Any:
    if isinstance(value,str): return mask(value,salt)[0]
    if isinstance(value,list): return [mask_value(v,salt) for v in value]
    if isinstance(value,dict): return {k:mask_value(v,salt) for k,v in value.items()}
    return value
