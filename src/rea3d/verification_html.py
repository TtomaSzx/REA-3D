"""Small offline summary without image bytes, filenames or executable scripts."""
from html import escape

LABELS = {"repeated": "Pontos repetidos", "rejected": "Sem candidato nas duas",
          "one_scale": "Candidato em uma só", "weak": "Pouco apoio comum",
          "model_change": "Modelo mudou", "error": "Erro de análise",
          "same_resolution": "Tamanho repetido", "empty_region": "Região vazia",
          "conflict": "Conflito", "consistent": "Ciclo consistente",
          "insufficient": "Apoio insuficiente"}

STYLE = """
*{box-sizing:border-box}body{margin:0;background:#f4f6f7;color:#192e3a;font:16px/1.5 system-ui}
main{max-width:1020px;margin:auto;padding:26px 4% 55px}
header,section{padding:clamp(14px,3vw,30px);border-radius:16px;margin-bottom:18px;background:white}
header{background:#102f3f;color:#e4f2f6}h1,h2,h3,p{margin:0 0 10px}h1{font-size:clamp(23px,4vw,36px)}
h2{font-size:21px}h3{font-size:17px;margin-top:22px}small{letter-spacing:1.2px;color:#8ae8cc}
nav{display:flex;gap:8px;flex-wrap:wrap}a{padding:7px 10px;color:#fff;background:#285164;border-radius:7px}
table{border-collapse:collapse;width:100%;font-size:14px;font-variant-numeric:tabular-nums}
th,td{text-align:left;padding:9px 6px;border-bottom:1px solid #d9e4ea}
th{color:#496371;font-size:13px}td:first-child{font-weight:650}summary{cursor:pointer;padding:10px 0}
.good{color:#006d53;font-weight:650}.warn{color:#984506;font-weight:650}
.help{color:#455d6d;font-size:14px}.alert{background:#ffeac8;color:#723600;padding:8px}
@media(max-width:610px){thead{display:none}tr{display:block;padding:8px 0;border-top:1px solid #d9e4ea}
td{display:flex;justify-content:space-between;gap:10px;border:0;padding:3px 0;text-align:right}
td:before{content:attr(data-label);font-weight:400;color:#496371;text-align:left}}
"""


def _table(columns, rows):
    head = "".join(f"<th>{col}</th>" for col in columns)
    body = []
    for row in rows:
        cells = []
        for column, value in zip(columns, row):
            color = "good" if value in ("consistent", "repeated") else (
                "warn" if value in ("error", "conflict", "one_scale", "model_change") else "")
            text = escape(str(LABELS.get(value, value)))
            cells.append(f'<td class="{color}" data-label="{column}">{text}</td>')
        body.append("<tr>" + "".join(cells) + "</tr>")
    return f'<table><thead><tr>{head}</tr></thead><tbody>{"".join(body)}</tbody></table>'


def _ids(row):
    return " · ".join(str(int(key.split("-")[1])) for key in row["images"])


def render(report):
    runs = report["runs"]
    coverage = runs[0]["coverage"]
    navigation = "".join(f'<a href="#c{i}">{a} × {b} px</a>'
                         for i, (a, b) in enumerate(c["sizes"] for c in report["comparisons"]))
    parts = [f'''<!doctype html><html lang="pt-BR"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>Verificação entre vistas · REA Vision</title><style>{STYLE}</style>
<main><header><small>REA VISION · {report["software"]}</small>
<h1>Verificação entre vistas</h1>
<p>{len(runs[0]["dimensions"])} fotos únicas · {coverage["possible"]} pares possíveis ·
{coverage["not_evaluated"]} fora da comparação por janela ou grupo</p>
<p>Compare a repetição dos pontos e das formas. Os ciclos verificam se um detalhe passa por três fotos e volta à posição inicial.</p>
<nav>{navigation}</nav></header>''']
    if report["incomplete"]:
        parts.append('<p class="alert">Verificação incompleta. Confira tamanhos, seleções e erros.</p>')
    totals = []
    for i, check in enumerate(report["comparisons"]):
        stable = check["counts"].get("repeated", 0)
        common = [p for p in check["pairs"] if p["shapes"]]
        best = max(common, key=lambda p: len(p["shapes"])) if common else None
        value = f'{len(best["shapes"])} (fotos {_ids(best)})' if best else (
            "0" if any(p["shapes"] is not None for p in check["pairs"]) else "—")
        consistent = sum(c["status"] == "consistent" for c in check["cycles"])
        totals.append([" × ".join(map(str, check["sizes"])), stable,
                       f'{consistent} / {len(check["cycles"])}' if check["cycles"] else "—", value])
    parts.append("<section><h2>Resumo por resolução</h2>")
    parts.append(_table(["Limites em px", "Pares repetidos", "Trios consistentes / testados",
                         "Máximo de formas comuns por par"], totals))
    parts.append('<p class="help">O traço indica que o teste não se aplica. Cada linha compara as mesmas fotos. Não some as linhas como observações independentes.</p></section>')
    parts.append('''<section><h2>Leitura dos resultados</h2>
<p>Os números das fotos seguem os IDs de cada relatório de pontos. Os tamanhos são limites do lado maior. Uma foto menor conserva a resolução original.</p>
<p class="help">Pontos repetidos têm apoio geométrico nas duas execuções. Formas são sugestões visuais independentes. A repetição pode vir do fundo e não comprova identidade, profundidade ou precisão física.</p>
<details><summary>Dimensões efetivas por foto</summary>''')
    parts.append(_table(["Foto"] + [f'{r["size"]} px' for r in runs],
                        [[int(key.split("-")[1])] + [" × ".join(map(str, r["dimensions"][key]))
                          for r in runs] for key in runs[0]["dimensions"]]))
    parts.append("</details></section>")
    by_size = {r["size"]: {tuple(p["images"]): p for p in r["pairs"]} for r in runs}
    for i, check in enumerate(report["comparisons"]):
        a, b = check["sizes"]
        rows = []
        for p in check["pairs"]:
            left, right = [by_size[n][tuple(p["images"])] for n in (a, b)]
            forms = "—" if p["shapes"] is None else len(p["shapes"])
            rows.append([_ids(p), p["status"], p["points"] if p["points"] is not None else "—",
                         f'{left["shapes"]} / {right["shapes"]}', forms])
        rows.sort(key=lambda r: (r[1] != "repeated", r[4] in ("—", 0), r[3] == "0 / 0"))
        parts.append(f'<section id="c{i}"><h2>{a} × {b} px</h2>')
        if report["labels"]:
            s = check["overlap_scores"]
            parts.append(f'<p>Sobreposição anotada · {s["labelled"]} pares avaliados · '
                         f'{check["labels_without_comparison"]} sem comparação. '
                         f'Positivos corretos {s["tp"]}, falsos positivos {s["fp"]}, '
                         f'negativos corretos {s["tn"]}, falsos negativos {s["fn"]}.</p>')
        if check["cycles"]:
            parts.append(_table(["Trio", "Resultado", "Caminhos fechados / testados"],
                                [[_ids(c), c["status"], f'{c["closed"]} / {c["paths"]}']
                                 for c in check["cycles"]]))
        else:
            parts.append("<p>Sem trio com três pares repetidos para testar.</p>")
        parts.append('''<h3>Comparação por par</h3><p class="help">As formas aparecem na ordem das duas resoluções. O traço indica que a verificação não se aplica.</p>''')
        parts.append(_table(["Fotos", "Geometria", "Pontos comuns", "Formas por tamanho",
                             "Formas comuns"], rows) if rows else "<p>Nenhum par avaliado.</p>")
        parts.append("</section>")
    parts.append("</main></html>")
    return "".join(parts)
