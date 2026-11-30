"""
Condensador cilindrico (e-lab, dsPIC "ELAB_CC_STAMP_V02")  -  detalhes especificos da experiencia.

Liga a configuracao que o FREE envia (JSON) ao comando que o firmware do dsPIC entende, e as linhas que
o dsPIC devolve pela porta serie as amostras (dicionarios) que o FREE guarda e a pagina desenha.

Configuracao que o FREE envia: posicao inicial e final em MM (pos_init < pos_final, 0 a 228) e numero de pontos (n_points).
A base de dados so tem mm; o proxy converte para PASSOS (round(mm * 2,9385965), o factor do driver do e-lab) e envia
"cfg <passos inicial> <passos final> <pontos>". Arredonda-se ao passo mais proximo (o driver truncava: 228 mm dava 669).

O que o firmware instalado faz (confirmado com a propria placa: "?" no minicom devolve a sintaxe)
--------------------------------------------------------------------------------------------
    cfg <start> <end> <points>\r            (separados por ESPACOS, nao por tabs)
        start, end  0..670   posicao do motor (passos)
        points      1..670   numero de pontos
    NAO ha calibrate nem measures (o fonte de 2008 da pasta tinha 5 argumentos: a placa nao e essa versao).
    A placa faz SEMPRE a origem (vai ao fim de curso) antes de cada corrida (confirmado): a posicao 0 e a origem
    e as posicoes de corridas diferentes sao comparaveis.
    Nao ha comando de paragem nem linha de fim: quando acaba volta a repetir, de segundo a segundo,
    o banner  "ELAB_CC_STAMP_V02" / "CONFIG_START_NOT_DONE".

Linhas que o dsPIC envia durante uma corrida (campos separados por TAB)
------------------------------------------------------------------------
    CONFIG_START_ACCEPTED / STARTED                      confirmacao do comando
    C  PARAMETROS  <2303> <start> <end> <points>         o 2303 e sempre o mesmo (nao se usa em contas)
    C  <valor>     <posicao>                             uma linha por ponto (valor = capacidade em 0,001 pF)
    ELAB_CC_STAMP_V02 / CONFIG_START_NOT_DONE            (repetido) a corrida acabou

O que se envia ao FREE: data/hora de chegada, posicao (em passos), a DISTANCIA em mm = passos / 2,9385965 e a
CAPACIDADE em pF = valor / 1000. As conversoes sao as do driver oficial do e-lab (condensadorcilindricoDriver.jar,
StampCCProcessor: CAPACITY = tokens[0] / 1000, DISTANCE = tokens[1] / 2.9385965) e foram dadas como certas pelo utilizador.
  * COLUMN_ORDER: a placa envia "C <valor> <posicao>" (confirmado nas capturas).
"""

# --- identificacao da placa -------------------------------------------------------------------------------
HARDWARE_ID = "ELAB_CCAPACITOR_DSPIC_V0.1"      # id da configuracao do aparelho no FREE
HARDWARE_BANNER = "ELAB_CC_STAMP"               # o que a placa repete de segundo a segundo quando esta livre
DEFAULT_BAUD = 115200                           # U2BRG = 0 com FCY = 1843 kHz  ->  8N1

# --- limites do firmware / do protocolo ------------------------------------------------------------------
POS_MAX = 670                                   # passos: limite da placa (o POSITION_MAX do firmware e 1300)
POS_MAX_MM = 228.0                              # mm: o que o driver do e-lab oferece (670 passos = 228,0 mm)
MAX_POINTS = 670


STEPS_PER_MM = 2.9385965                        # passos do motor por mm (driver do e-lab; 670 passos = 228,0 mm)
COUNTS_PER_PF = 1000                            # o valor que a placa envia esta em 0,001 pF (driver do e-lab)
COLUMN_ORDER = ("counts", "position")           # ordem dos dois valores a seguir ao "C" numa linha de dados


class ConfigError(ValueError):
    """Configuracao recusada (a razao vai para o log e o utilizador ve o estado Error)."""


def _number(cfg, name):
    if name not in cfg or cfg[name] is None:
        raise ConfigError(f"missing parameter '{name}'")
    value = cfg[name]
    if isinstance(value, bool):
        raise ConfigError(f"parameter '{name}' must be a number, got {value!r}")
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ConfigError(f"parameter '{name}' must be a number, got {value!r}")
    if number != number or number in (float("inf"), float("-inf")):
        raise ConfigError(f"parameter '{name}' must be a finite number, got {value!r}")
    return number


def _int_param(cfg, name, lo, hi):
    number = _number(cfg, name)
    if number != int(number):
        raise ConfigError(f"parameter '{name}' must be a whole number, got {cfg[name]!r}")
    number = int(number)
    if not lo <= number <= hi:
        raise ConfigError(f"parameter '{name}' must be between {lo} and {hi}, got {number}")
    return number


def _mm_param(cfg, name):
    """posicao em mm (entre 0 e POS_MAX_MM); devolve (mm, passos arredondados ao mais proximo)."""
    mm = _number(cfg, name)
    if not 0 <= mm <= POS_MAX_MM:
        raise ConfigError(f"parameter '{name}' must be between 0 and {POS_MAX_MM:g} mm, got {mm:g}")
    return mm, min(POS_MAX, int(mm * STEPS_PER_MM + 0.5))


def build_command(cfg):
    """cfg: configuracao da execucao (dict, posicoes em mm).  Devolve (comando_em_bytes, plano).  Levanta ConfigError."""
    if not isinstance(cfg, dict):
        raise ConfigError("the execution has no configuration")
    start_mm, start = _mm_param(cfg, "pos_init")
    end_mm, end = _mm_param(cfg, "pos_final")
    points = _int_param(cfg, "n_points", 1, MAX_POINTS)
    if start_mm > end_mm:
        raise ConfigError(f"the start position ({start_mm:g} mm) can not be greater than the final position ({end_mm:g} mm)")
    if start == end:
        raise ConfigError(f"the start and final positions ({start_mm:g} and {end_mm:g} mm) are the same motor step")
    plan = {"start": start, "end": end, "points": points, "expected_points": points,   # uma linha por ponto (observado)
            "start_mm": start_mm, "end_mm": end_mm}
    return f"cfg {start} {end} {points}\r".encode("ascii"), plan


def msg_to_config_experiment(config_json):
    """compatibilidade com o modelo RPi_Proxy: bytes do comando, ou False se a configuracao for invalida."""
    try:
        cfg = config_json.get("config") if isinstance(config_json, dict) else None
        return build_command(cfg)[0]
    except ConfigError as error:
        print(f"[experiment_details] invalid configuration: {error}")
        return False


# --- conversoes -------------------------------------------------------------------------------------------
def parse_data_tokens(tokens):
    """tokens depois do 'C': devolve (counts, position) como inteiros, ou None se nao forem dois inteiros."""
    if len(tokens) < 2:
        return None
    try:
        first, second = int(tokens[0]), int(tokens[1])
    except ValueError:
        return None
    return (first, second) if COLUMN_ORDER == ("counts", "position") else (second, first)


def data_to_json(counts, position, when):
    """a amostra que o FREE guarda (valores em texto, como na mag3d): data e hora (ISO 8601 com fuso) a que a linha
    chegou ao proxy, a posicao em passos, a distancia em mm (= passos / 2,9385965) e a capacidade em pF
    (= valor da placa / 1000).
    None se o valor da placa nao e valido."""
    if counts <= 0:
        return None
    return {
        "datetime": when.astimezone().isoformat(timespec="milliseconds"),
        "position": str(position),
        "distance": f"{position / STEPS_PER_MM:.2f}",
        "capacitance": f"{counts / COUNTS_PER_PF:.3f}",
    }
