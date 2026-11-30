"""Sondagem: colunas de área de cada base de ITBI e medianas para apartamentos (para achar a área privativa)."""
import io, json, re, statistics, sys, zipfile
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import atualizar as A

out = {}


def resumo(nome, linhas, filtro_apto, colunas_valor):
    cab = list(linhas[0].keys()) if linhas else []
    areas = [c for c in cab if "AREA" in c or "FRAC" in c or "PRIVAT" in c or "UTIL" in c]
    apt = [r for r in linhas if filtro_apto(r)]
    med = {}
    for c in areas + colunas_valor:
        xs = [A.num(r.get(c)) for r in apt]
        xs = [x for x in xs if x and x > 0]
        if xs:
            med[c] = {"mediana": statistics.median(xs), "n": len(xs)}
    out[nome] = {"colunas": cab, "colunas_area": areas, "n_apto_amostra": len(apt), "medianas_apto": med}
    print(nome, json.dumps(out[nome], ensure_ascii=False)[:1500])


def amostra(leitor, n=40000):
    xs = []
    for i, r in enumerate(leitor):
        if i >= n:
            break
        xs.append(r)
    return xs

try:
    recs = A.ckan_recursos("https://dados.pbh.gov.br", "itbi-relatorios")
    url = sorted([x["url"] for x in recs if (x.get("url") or "").lower().endswith(".csv")])[-1]
    ls = amostra(A.ler_csv(A.get(url, timeout=600).content))
    resumo("belo-horizonte", ls, lambda r: (r.get("TIPO CONSTRUTIVO PREPONDERANTE") or "").strip() == "AP", ["VALOR DECLARADO", "VALOR BASE CALCULO"])
except Exception as e:
    out["belo-horizonte"] = {"erro": repr(e)}
try:
    recs = A.ckan_recursos("https://dados.fortaleza.ce.gov.br", "dados_abertos_itbi_transacoes_imobiliarias")
    url = next(x["url"] for x in recs if (x.get("url") or "").lower().endswith(".csv"))
    ls = amostra(A.ler_csv(A.get(url, timeout=900).content))
    resumo("fortaleza", ls, lambda r: (A.num(r.get("FRACAO IDEAL")) or 1) < 0.5, ["VL BASE CALCULO", "VL VENAL", "VL TRANSACAO", "VL DECLARADO"])
except Exception as e:
    out["fortaleza"] = {"erro": repr(e)}
try:
    recs = A.ckan_recursos("https://dados.recife.pe.gov.br", "imposto-sobre-transmissao-de-bens-imoveis-itbi")
    url = sorted([x["url"] for x in recs if (x.get("url") or "").lower().endswith(".csv") and re.search(r"itbi[_-]202", x.get("url") or "")])[-1]
    ls = amostra(A.ler_csv(A.get(url, timeout=600).content))
    resumo("recife", ls, lambda r: A.chave(r.get("TIPO IMOVEL") or "") == "APARTAMENTO", ["VALOR AVALIACAO", "VALOR DECLARADO", "VALOR TRANSACAO"])
except Exception as e:
    out["recife"] = {"erro": repr(e)}
try:
    import openpyxl
    r = A.get(A.SP_PAGINA, timeout=120)
    links = sorted(set(re.findall(r'href="([^"]+\.xlsx[^"]*)"', r.text, flags=re.I)))
    url = A.urljoin(r.url, links[-1].replace("&amp;", "&"))
    wb = openpyxl.load_workbook(io.BytesIO(A.get(url, timeout=900).content), read_only=True)
    ws = wb.worksheets[1] if len(wb.worksheets) > 1 else wb.worksheets[0]
    it = ws.iter_rows(values_only=True)
    cab = [A.chave(str(c or "")) for c in next(it)]
    ls = []
    for i, row in enumerate(it):
        if i > 40000:
            break
        ls.append(dict(zip(cab, row)))
    resumo("sao-paulo", ls, lambda r: str(r.get("DESCRICAO DO USO (IPTU)") or r.get("DESCRICAO DO USO") or "").upper().startswith("APART"),
           ["VALOR DE TRANSACAO (DECLARADO PELO CONTRIBUINTE)", "VALOR VENAL DE REFERENCIA"])
except Exception as e:
    out["sao-paulo"] = {"erro": repr(e)}
Path("data/sondagem_colunas.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), "utf-8")
