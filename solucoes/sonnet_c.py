def deduplicar_e_agrupar(registros: list[dict]) -> tuple[list[dict], dict[str, float]]:
    vistos = set()
    registros_unicos = []
    totais = {}

    for registro in registros:
        chave = (registro["cliente_id"], registro["data"], registro["valor"])
        if chave in vistos:
            continue
        vistos.add(chave)
        registros_unicos.append(registro)
        cliente = registro["cliente_id"]
        totais[cliente] = totais.get(cliente, 0.0) + registro["valor"]

    total_por_cliente = {cliente: round(total, 2) for cliente, total in totais.items()}
    return registros_unicos, total_por_cliente
