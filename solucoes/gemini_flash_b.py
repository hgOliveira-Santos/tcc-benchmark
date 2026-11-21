import csv

def agregar_despesas_csv(caminho_arquivo: str) -> dict[str, float]:
    totais = {}
    with open(caminho_arquivo, mode='r', encoding='utf-8') as arquivo:
        leitor = csv.DictReader(arquivo)
        for linha in leitor:
            if linha.get('status') == 'APROVADO':
                departamento = linha['departamento']
                valor = float(linha['valor'])
                totais[departamento] = totais.get(departamento, 0.0) + valor

    return {dept: round(soma, 2) for dept, soma in totais.items()}
