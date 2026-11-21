# Modelo: Gemini Flash 3.8 (low)
# Data da coleta: 2026-11-21
# Protocolo: Zero-shot, arquivos originais preservados sem edição

from .gemini_flash_a import conciliar_pedidos
from .gemini_flash_b import agregar_despesas_csv
from .gemini_flash_c import deduplicar_e_agrupar
from .gemini_flash_d import processar_lancamentos

__all__ = [
    "conciliar_pedidos",
    "agregar_despesas_csv",
    "deduplicar_e_agrupar",
    "processar_lancamentos",
]
