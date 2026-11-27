# Condensador cilíndrico – página FREE + `pic_interface`

## O que há aqui
| Onde | O quê |
|---|---|
| `condcilind/pic_interface/{experiment_details.py,interface.py,__init__.py}` | `pic_interface` do proxy (Pi) adaptada ao dsPIC `ELAB_CC_STAMP_V02` |
| `condcilind/tests/test_interface_sim.py` | simulação sem hardware (62 verificações; inclui o `main.py` verdadeiro da mag3d2w) |
| `elab-free-desenvolvimento/condcilind/` | app Django: `apps.py`, `protocol_schema.json`, `templates/free/experiments/cilindric-capacitor.html`, `dev_settings.py` |

## Instalar
1. **Pi**: copiar `experiment_details.py` e `interface.py` para a pasta `pic_interface/` do proxy (o `main.py` é o da mag3d2w, sem alterações). Precisa de `pyserial`.
2. **FREE**: acrescentar `'condcilind',` ao fim de `INSTALLED_APPS` em `freeweb/settings.py` (única linha; não foi editado).
3. **Admin do FREE**: criar um Protocol do tipo `Cilindric Capacitor` com o conteúdo de `protocol_schema.json` e associá-lo ao aparelho 30. (O tipo já tem o protocolo 12, antigo, com outros campos: não serve a esta página.)
4. Teste local sem tocar na BD do projecto:
   `CONDCILIND_DEV_DB=/caminho/copia.sqlite3 python manage.py runserver 8011 --settings=condcilind.dev_settings`

## Protocolo (campos da configuração)
`calibrate` (1/0), `pos_init`, `pos_final` (0..670), `n_points` (1..670), `n_measures` (1..20)
→ comando `cfg calibrate pos_init pos_final n_points n_measures\r`. Amostra devolvida:
`datetime, position, counts, frequency [kHz], capacitance [u.a.]`.

## Segurança do hardware
`do_init` só **escuta** as portas (procura o banner `ELAB_CC_STAMP`); nada é enviado a portas não identificadas
(a outra porta USB-série é de outra experiência). Os testes verificam isto.

## Suposições por confirmar (todas em `experiment_details.py`)
* `COLUMN_ORDER`: a placa testada envia `C <contagem> <posição>`; o fonte da pasta envia `C <posição> <contagem>`.
* `EDGES_PER_CAPTURE = 16` (factor 16 do `ICM=5`; o Java antigo ignorava-o) – confirmar com uma capacidade conhecida.
* Capacidade em **unidades arbitrárias** (∝ período): faltam as constantes do circuito (`CAP_PER_MS`, `CAP_OFFSET`) para pF.
* Posição em **passos** (0..670): a conversão para mm/volume (Java: pos/670·24) não é conhecida.
* `MAX_MEASURES = 20` (o firmware aceita 60; o Java limitava a 20).
* Na captura de teste o motor parecia não avançar (posição a alternar 1/0) e a ordem das colunas difere do fonte: o firmware instalado pode não ser o da pasta.
* A página está em inglês (como a mag3d2w); não há traduções em `locale/`.
# condcilind
