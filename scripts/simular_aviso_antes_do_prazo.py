import csv
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from statistics import median

sys.path.insert(0, str(Path(__file__).parent))
from calendario_forense import contar_dias_uteis
from classificacao_de_atos_do_juiz import CATEGORIA_POR_CODIGO, CODIGO_CONCLUSAO, PRAZO_LEGAL_EM_DIAS

PRAZO_DA_SENTENCA = PRAZO_LEGAL_EM_DIAS["sentenca"]
DIAS_DE_AVISO_SIMULADOS = (15, 20, 25)
FAIXAS_DE_ATRASO = ((31, 45), (46, 60), (61, 90), (91, None))


def ler_data(texto):
    return datetime.fromisoformat(texto.replace("Z", "+00:00"))


def percentual(parte, total):
    return f"{parte} de {total} ({100 * parte / total:.1f}%)"


eventos_por_processo = defaultdict(set)
tipo_da_conclusao = {}
with open(Path(sys.argv[1]), encoding="utf-8") as arquivo:
    for linha in csv.DictReader(arquivo):
        numero_processo = linha["numero_processo"]
        momento = ler_data(linha["movimento_data_hora"])
        codigo = int(linha["movimento_codigo"])
        eventos_por_processo[numero_processo].add((momento, codigo))

        if codigo == CODIGO_CONCLUSAO:
            tipo_da_conclusao[(numero_processo, momento)] = linha["complementos"].replace("tipo_de_conclusao=", "")

fim_dos_dados = max(momento for eventos in eventos_por_processo.values() for momento, _ in eventos)


def desfecho_da_conclusao(eventos_seguintes):
    for momento, codigo in eventos_seguintes:
        if codigo == CODIGO_CONCLUSAO:
            return "nova Conclusão", momento

        if codigo in CATEGORIA_POR_CODIGO:
            return CATEGORIA_POR_CODIGO[codigo], momento

    return "sem desfecho até o fim dos dados", fim_dos_dados


conclusoes = []
for numero_processo, conjunto_de_eventos in eventos_por_processo.items():
    eventos = sorted(conjunto_de_eventos)
    for posicao, (data_da_conclusao, codigo) in enumerate(eventos):
        if codigo != CODIGO_CONCLUSAO:
            continue

        desfecho, data_do_desfecho = desfecho_da_conclusao(eventos[posicao + 1:])
        conclusoes.append({
            "tipo": tipo_da_conclusao[(numero_processo, data_da_conclusao)],
            "desfecho": desfecho,
            "dias_uteis": contar_dias_uteis(data_da_conclusao, data_do_desfecho),
        })

sentencas = [conclusao for conclusao in conclusoes if conclusao["desfecho"] == "sentenca"]
atrasadas = [sentenca for sentenca in sentencas if sentenca["dias_uteis"] > PRAZO_DA_SENTENCA]
para_julgamento = [conclusao for conclusao in conclusoes if conclusao["tipo"] == "para julgamento"]

print(f"Conclusões: {len(conclusoes)}; sentenças medidas: {len(sentencas)}")
print(f"Sentenças acima de {PRAZO_DA_SENTENCA} dias úteis: {percentual(len(atrasadas), len(sentencas))}; mediana {median(sentenca['dias_uteis'] for sentenca in atrasadas):.0f}")
print()
print("De quanto é o atraso (dias úteis da Conclusão à sentença):")
for inicio, fim in FAIXAS_DE_ATRASO:
    na_faixa = sum(1 for sentenca in atrasadas if sentenca["dias_uteis"] >= inicio and (fim is None or sentenca["dias_uteis"] <= fim))
    nome_da_faixa = f"{inicio} a {fim}" if fim else f"{inicio} ou mais"
    print(f"  {nome_da_faixa:>12}: {percentual(na_faixa, len(atrasadas))}")

print()
print("Tipo da Conclusão:", dict(Counter(conclusao["tipo"] for conclusao in conclusoes).most_common()))
print("Tipo da Conclusão nas sentenças atrasadas:", dict(Counter(sentenca["tipo"] for sentenca in atrasadas).most_common()))
print()
print("Aviso simulado nas Conclusões para julgamento:")
for dia_do_aviso in DIAS_DE_AVISO_SIMULADOS:
    avisadas = [conclusao for conclusao in para_julgamento if conclusao["dias_uteis"] > dia_do_aviso]
    passam_do_prazo = [conclusao for conclusao in avisadas if conclusao["dias_uteis"] > PRAZO_DA_SENTENCA]
    alcancadas = [conclusao for conclusao in passam_do_prazo if conclusao["desfecho"] == "sentenca"]

    print(f"  no {dia_do_aviso}º dia útil: avisos em {percentual(len(avisadas), len(para_julgamento))} Conclusões")
    print(f"    sem ato do juiz até o {PRAZO_DA_SENTENCA}º dia: {percentual(len(passam_do_prazo), len(avisadas))}")
    print(f"    sentenças atrasadas alcançadas: {percentual(len(alcancadas), len(atrasadas))}")
