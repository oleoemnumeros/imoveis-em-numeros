"""Robô temporário: baixa as páginas e tabelas de emolumentos de cada estado (sementes.json),
segue links que parecem tabela de emolumentos e salva em coleta/<UF>/ com um indice.json."""
import json, re, sys, hashlib, urllib.parse as up
from pathlib import Path
import requests, urllib3
urllib3.disable_warnings()
AQUI = Path(__file__).resolve().parent
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36",
      "Accept-Language": "pt-BR,pt;q=0.9"}
CHAVE = re.compile(r"emolument|tabela|custas|extrajudic", re.I)
ARQ = re.compile(r"\.(pdf|xlsx?|docx?|ods)(\?|$)|/documents/d/|/arquivo/|gedcacheweb|download|anexo", re.I)
MAX_POR_UF = 25
sementes = json.loads((AQUI / "sementes.json").read_text())
so = set(sys.argv[1:])

def nome(url, ct):
    h = hashlib.md5(url.encode()).hexdigest()[:8]
    base = re.sub(r"[^\w.-]+", "_", up.unquote(up.urlparse(url).path.rsplit("/", 1)[-1] or "index"))[:60]
    ext = ".pdf" if "pdf" in ct else ".xlsx" if "sheet" in ct else ".xls" if "excel" in ct else ".html" if "html" in ct else ""
    if ext and not base.lower().endswith(ext):
        base += ext
    return f"{h}_{base}"

for uf, urls in sementes.items():
    if so and uf not in so:
        continue
    pasta = AQUI / uf
    pasta.mkdir(exist_ok=True)
    s = requests.Session()
    indice, vistos, fila = [], set(), [(u, 0, "semente") for u in urls]
    while fila and len(indice) < MAX_POR_UF:
        url, nivel, texto = fila.pop(0)
        if url in vistos:
            continue
        vistos.add(url)
        try:
            r = s.get(url, headers=UA, timeout=60, verify=False)
        except Exception as e:
            indice.append({"url": url, "erro": str(e)[:200], "texto": texto})
            continue
        ct = r.headers.get("content-type", "").lower()
        if r.status_code != 200 or len(r.content) > 40_000_000:
            indice.append({"url": url, "status": r.status_code, "tamanho": len(r.content), "texto": texto})
            continue
        arq = nome(r.url, ct)
        (pasta / arq).write_bytes(r.content)
        indice.append({"url": url, "final": r.url, "arquivo": arq, "tipo": ct, "tamanho": len(r.content), "texto": texto, "nivel": nivel})
        print(uf, nivel, len(r.content), r.url[:120], flush=True)
        if "html" in ct and nivel < 2:
            for m in re.finditer(r'<a\b[^>]*href=["\']([^"\'#]+)["\'][^>]*>(.*?)</a>', r.text, re.I | re.S):
                alvo = up.urljoin(r.url, m.group(1).strip())
                txt = re.sub(r"<[^>]+>|\s+", " ", m.group(2)).strip()
                if not alvo.startswith("http") or alvo in vistos:
                    continue
                junto = f"{alvo} {txt}"
                if not CHAVE.search(junto):
                    continue
                if ARQ.search(alvo) and ("2026" in junto or nivel == 0):
                    fila.insert(0, (alvo, nivel + 1, txt[:200]))
                elif nivel == 0 and up.urlparse(alvo).netloc == up.urlparse(r.url).netloc and re.search(r"emolument", junto, re.I):
                    fila.append((alvo, nivel + 1, txt[:200]))
    (pasta / "indice.json").write_text(json.dumps(indice, ensure_ascii=False, indent=1))
