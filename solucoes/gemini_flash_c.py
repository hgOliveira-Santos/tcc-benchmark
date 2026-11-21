def deduplicar_e_agrupar(registros: list[dict]) -> tuple[list[dict], dict[str, float]]:
    registros_unicos = []
    vistos = set()
    total_por_cliente = {}

    for r in registros:
        chave = (r["cliente_id"], r["data"], r["valor"])
        if chave not in vistos:
            vistos.add(chave)
            registros_unicos.append(r)
            
            cliente_id = r["cliente_id"]
            total_por_cliente[cliente_id] = total_por_cliente.get(cliente_id, 0.0) + r["valor"]

    total_por_cliente = {k: round(v, 2) for k, v in total_por_cliente.items()}

    return registros_unicos, total_por_cliente
