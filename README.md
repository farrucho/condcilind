# Condensador cilíndrico

- `RPi_Proxy_condcilind/` – proxy do Pi: `main.py` (cópia do da mag3d2w) + `pic_interface/` adaptada ao dsPIC `ELAB_CC_STAMP_V02`.
- Página FREE: app `elab-free-desenvolvimento/condcilind/` (template, schema, `apps.py`).

## Instalar
1. **Pi:** copiar `RPi_Proxy_condcilind/`; criar `server_info.ini` e `video-stream.ini` a partir dos `.example`; `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`; `./start-wp.sh` (usa `.venv` se existir, senão `python3`).
