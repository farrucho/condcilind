# Condensador cilíndrico

- `RPi_Proxy_condcilind/` – proxy do Pi: `main.py` (cópia do da mag3d2w) + `pic_interface/` adaptada ao dsPIC `ELAB_CC_STAMP_V02`.
- Página FREE: app `elab-free-desenvolvimento/condcilind/` (template, schema, `apps.py`).

## Instalar
1. **Pi:** copiar `RPi_Proxy_condcilind/`; criar `server_info.ini` e `video-stream.ini` a partir dos `.example`; `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`; `./start-wp.sh`.
2. **FREE:** `'condcilind',` em `INSTALLED_APPS`; no admin, criar o Protocol com `protocol_schema.json` e associá-lo ao aparelho 30.

## Config → comando
`pos_init pos_final n_points n_measures` → `cfg 1 s e n m\r` (calibrate fixo a 1). A interface só escuta as portas até achar o banner `ELAB_CC_STAMP`; nada é enviado a outras.

## Por confirmar (`pic_interface/experiment_details.py`)
`COLUMN_ORDER` (contagem/posição), factor 16 na frequência, constantes da capacidade (hoje u.a.), unidade da posição (passos), `MAX_MEASURES=20`, e se o firmware instalado é o do fonte.
