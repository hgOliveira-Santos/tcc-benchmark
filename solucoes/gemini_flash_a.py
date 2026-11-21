def conciliar_pedidos(pedidos: list[dict], pagamentos: list[dict]) -> tuple[list[dict], list[dict]]:
    pedidos_pagos_ids = {
        pagamento["pedido_id"]
        for pagamento in pagamentos
        if pagamento.get("status") == "CONFIRMADO"
    }

    pedidos_pagos = []
    pedidos_pendentes = []

    for pedido in pedidos:
        if pedido.get("pedido_id") in pedidos_pagos_ids:
            pedidos_pagos.append(pedido)
        else:
            pedidos_pendentes.append(pedido)

    return pedidos_pagos, pedidos_pendentes
