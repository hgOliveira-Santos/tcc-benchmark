import csv
from collections import defaultdict


def agregar_despesas_csv(caminho_arquivo: str) -> dict[str, float]:
    totais: dict[str, float] = defaultdict(float)

    with open(caminho_arquivo, mode="r", encoding="utf-8-sig", newline="") as f:
        leitor = csv.DictReader(f)
        for linha in leitor:
            if (linha.get("status") or "").strip() != "APROVADO":
                continue
            departamento = (linha.get("departamento") or "").strip()
            valor = float((linha.get("valor") or "0").strip())
            totais[departamento] += valor

    return {dep: round(total, 2) for dep, total in totais.items()}
