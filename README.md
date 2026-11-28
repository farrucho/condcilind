# Condensador cilíndrico

- `RPi_Proxy_condcilind/` – proxy do Pi: `main.py` (cópia do da mag3d2w) + `pic_interface/` adaptada ao dsPIC `ELAB_CC_STAMP_V02`.
- Página FREE: app `elab-free-desenvolvimento/condcilind/` (template, schema, `apps.py`).

## Instalar
1. **Pi:** copiar `RPi_Proxy_condcilind/`; criar `server_info.ini` e `video-stream.ini` a partir dos `.example`; `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`; `./start-wp.sh` (usa `.venv` se existir, senão `python3`).
2. **FREE:** `'condcilind',` em `INSTALLED_APPS`; no admin, criar o Protocol com `protocol_schema.json` e associá-lo ao aparelho 30.

## Página
Dois gráficos só com os pontos medidos (frequência e capacidade vs posição) e a tabela, sem ajustes.

## Config → comando
`pos_init pos_final n_points` → `cfg s e n\r` (sintaxe real da placa, confirmada com `?` no minicom). A interface só escuta as portas até achar o banner `ELAB_CC_STAMP`; nada é enviado a outras.

## Por confirmar (`pic_interface/experiment_details.py`)
factor da frequência (`MEASURES_ASSUMED`, a placa não recebe medições), constantes da capacidade (hoje u.a.), unidade da posição (passos), e se o motor se mexe (a contagem tem de variar com a posição). O firmware instalado não é o do fonte de 2008.
