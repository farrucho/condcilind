"""
Condensador cilindrico (e-lab, dsPIC "ELAB_CC_STAMP_V02")  -  detalhes especificos da experiencia.

Liga a configuracao que o FREE envia (JSON) ao comando que o firmware do dsPIC entende, e as linhas que
o dsPIC devolve pela porta serie as amostras (dicionarios) que o FREE guarda e a pagina desenha.

O que o firmware faz (condensador_exp.c) e a sua linha de comandos
--------------------------------------------------------------------
    cfg <calibrate> <start> <end> <points> <measures>\\r         (separados por ESPACOS, nao por tabs)
        calibrate  0 ou 1   (1 = o motor vai primeiro ao fim de curso, posicao 0)
        start, end 0..670   posicao do motor (passos)
        points     1..670   numero de pontos
        measures   1..60    periodos do oscilador medidos em cada ponto (aqui: 1..20, ver MAX_MEASURES)
    O firmware NAO tem comando de paragem e nao envia nenhuma linha de fim: quando acaba volta a repetir,
    de segundo a segundo, o banner  "ELAB_CC_STAMP_V02" / "CONFIG_START_NOT_DONE".

Linhas que o dsPIC envia durante uma corrida (campos separados por TAB)
------------------------------------------------------------------------
    CONFIG_START_ACCEPTED / STARTED                      confirmacao do comando
    C  PARAMETROS  <clock> <calibrate> <start> <end> [<points> <measures>]
                                                         <clock> em unidades de 100 Hz (2303 = 230,3 kHz)
    C  <contagem>  <posicao>                             uma linha por ponto
    ELAB_CC_STAMP_V02 / CONFIG_START_NOT_DONE            (repetido) a corrida acabou

SUPOSICOES A CONFIRMAR (estao todas aqui, num so sitio):
  * COLUMN_ORDER: a placa que foi testada envia "C <contagem> <posicao>" (como o programa Java antigo lia), mas o
    fonte da pasta imprime "C <posicao> <contagem>". Mudar COLUMN_ORDER se a placa usada for a outra.
  * EDGES_PER_CAPTURE = 16: o fonte (capture.c, ICM=5) captura de 16 em 16 flancos; o Java antigo ignorava o fator 16.
    Confirmar com um condensador de capacidade conhecida.
  * capacitance: sem as constantes do circuito do oscilador nao ha capacidade em pF. Para um oscilador RC
    (f = 1/(k R C)) a capacidade e proporcional ao periodo; por isso e enviada em unidades arbitrarias
    = CAP_OFFSET + CAP_PER_MS * periodo[ms]. Para pF: ajustar CAP_PER_MS (pF/ms) e CAP_OFFSET (pF).
"""

# --- identificacao da placa -------------------------------------------------------------------------------
HARDWARE_ID = "ELAB_CCAPACITOR_DSPIC_V0.1"      # id da configuracao do aparelho no FREE
HARDWARE_BANNER = "ELAB_CC_STAMP"               # o que a placa repete de segundo a segundo quando esta livre
DEFAULT_BAUD = 115200                           # U2BRG = 0 com FCY = 1843 kHz  ->  8N1

# --- limites do firmware / do protocolo ------------------------------------------------------------------
CALIBRATE = 1                                   # sempre: o motor vai ao fim de curso antes de cada varrimento (nao e configuravel)
POS_MAX = 670                                   # o Java antigo limitava a 670 (POSITION_MAX do firmware e 1300)
MAX_POINTS = 670
MIN_MEASURES, MAX_MEASURES = 1, 20              # o firmware aceita ate 60, o Java antigo limitava a 20 (contador de 16 bits)

# --- constantes de calibracao (ver o cabecalho) -----------------------------------------------------------
CLOCK_KHZ_DEFAULT = 230.3                       # FCY/8: relogio do timer 3 (a placa diz 2303 = 230,3 kHz)
EDGES_PER_CAPTURE = 16                          # flancos entre capturas (ICM = 5)
CAP_PER_MS = 1.0                                # unidades da capacidade por ms de periodo (1.0 = unidades arbitrarias)
CAP_OFFSET = 0.0
COLUMN_ORDER = ("counts", "position")           # ordem dos dois valores a seguir ao "C" numa linha de dados


class ConfigError(ValueError):
    """Configuracao recusada (a razao vai para o log e o utilizador ve o estado Error)."""


def _int_param(cfg, name, lo, hi):
    if name not in cfg or cfg[name] is None:
        raise ConfigError(f"missing parameter '{name}'")
    value = cfg[name]
    if isinstance(value, bool):
        raise ConfigError(f"parameter '{name}' must be a number, got {value!r}")
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ConfigError(f"parameter '{name}' must be a number, got {value!r}")
    if number != int(number):
        raise ConfigError(f"parameter '{name}' must be a whole number, got {value!r}")
    number = int(number)
    if not lo <= number <= hi:
        raise ConfigError(f"parameter '{name}' must be between {lo} and {hi}, got {number}")
    return number


def _c_div(a, b):
    """divisao inteira do C (trunca para zero), igual a do firmware."""
    q = abs(a) // abs(b)
    return q if (a < 0) == (b < 0) else -q


def plan_scan(start, end, points):
    """Reproduz o calculo do firmware: devolve (interval, numero_real_de_pontos)."""
    interval = _c_div(end - start, points)
    if not interval:
        interval = 1 if end > start else -1
    return interval, _c_div(end - start, interval)


def build_command(cfg):
    """cfg: configuracao da execucao (dict).  Devolve (comando_em_bytes, plano).  Levanta ConfigError."""
    if not isinstance(cfg, dict):
        raise ConfigError("the execution has no configuration")
    calibrate = CALIBRATE
    start = _int_param(cfg, "pos_init", 0, POS_MAX)
    end = _int_param(cfg, "pos_final", 0, POS_MAX)
    points = _int_param(cfg, "n_points", 1, MAX_POINTS)
    measures = _int_param(cfg, "n_measures", MIN_MEASURES, MAX_MEASURES)
    if start == end:
        raise ConfigError("the start and final positions must be different")
    interval, expected = plan_scan(start, end, points)
    plan = {"calibrate": calibrate, "start": start, "end": end, "points": points, "measures": measures,
            "interval": interval, "expected_points": expected}
    return f"cfg {calibrate} {start} {end} {points} {measures}\r".encode("ascii"), plan


def msg_to_config_experiment(config_json):
    """compatibilidade com o modelo RPi_Proxy: bytes do comando, ou False se a configuracao for invalida."""
    try:
        cfg = config_json.get("config") if isinstance(config_json, dict) else None
        return build_command(cfg)[0]
    except ConfigError as error:
        print(f"[experiment_details] invalid configuration: {error}")
        return False


# --- conversoes -------------------------------------------------------------------------------------------
def counts_to_frequency_khz(counts, measures, clock_khz=CLOCK_KHZ_DEFAULT):
    """frequencia do oscilador (kHz).  `measures` capturas = EDGES_PER_CAPTURE*measures periodos em `counts` tiques."""
    return EDGES_PER_CAPTURE * measures * clock_khz / counts


def parse_data_tokens(tokens):
    """tokens depois do 'C': devolve (counts, position) como inteiros, ou None se nao forem dois inteiros."""
    if len(tokens) < 2:
        return None
    try:
        first, second = int(tokens[0]), int(tokens[1])
    except ValueError:
        return None
    return (first, second) if COLUMN_ORDER == ("counts", "position") else (second, first)


def data_to_json(counts, position, measures, clock_khz, elapsed_s):
    """a amostra que o FREE guarda (todos os valores em texto, como na mag3d).  None se a contagem nao e valida."""
    if counts <= 0:
        return None
    frequency = counts_to_frequency_khz(counts, measures, clock_khz)
    period_ms = 1.0 / frequency
    return {
        "datetime": f"{elapsed_s:.3f}",
        "position": str(position),
        "counts": str(counts),
        "frequency": f"{frequency:.4f}",
        "capacitance": f"{CAP_OFFSET + CAP_PER_MS * period_ms:.6f}",
    }
