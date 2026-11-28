#!/usr/bin/python3
"""
Condensador cilindrico  -  pic_interface do proxy do Pi (dsPIC "ELAB_CC_STAMP_V02" por porta serie).

Cumpre o contrato que o main.py da mag3d2w espera de uma pic_interface:

    do_init(config, debug)        -> bool            abre a porta serie certa
    do_config(execution)          -> (razao, ok)     valida e envia o comando  cfg ...
    do_start()                    -> bool            (o firmware arranca logo com o cfg; aqui so se arma a leitura)
    receive_data_from_exp()       -> "DATA_START", depois uma amostra (dict) de cada vez, no fim "DATA_END"
                                     (levanta AcquisitionError se falhar: o main.py marca a execucao como Error)

Cuidados com o hardware
-----------------------
* Ha dois adaptadores USB iguais no Pi (um e de outra experiencia). do_init so ESCUTA cada porta (o condensador repete
  o banner 'ELAB_CC_STAMP_V02' de segundo a segundo) e nunca envia nada a uma porta que nao identificou.
* O firmware nao tem comando de paragem nem linha de fim: o fim e o regresso do banner. Por isso nao ha como abortar
  uma corrida; so ha timeouts para nao ficar preso para sempre.
* Antes de configurar, espera que a placa esteja livre (banner) e esvazia o que ficou no buffer da placa com um '\\r'
  (uma tecla perdida faria o comando seguinte chegar como 'xcfg ...' e ser recusado).
"""

import re
import time
from datetime import datetime

import serial

import pic_interface.experiment_details as exp

serial_port = None
dbuging = "on"

# --- tempos (segundos); o teste de simulacao reduz-os --------------------------------------------------------
PROBE_SECONDS = 4.0              # escuta de cada porta ao procurar a placa (o banner vem de 1 em 1 s)
ACK_TIMEOUT = 5.0                # espera pela confirmacao do comando (CONFIG_START_ACCEPTED / STARTED)
BOARD_IDLE_TIMEOUT = 180.0       # espera que uma corrida anterior acabe antes de configurar
FIRST_SAMPLE_TIMEOUT = 240.0     # calibrar (ate ~13 s) + ir ao inicio (ate ~7 s) + 1.o ponto
SAMPLE_IDLE_TIMEOUT = 90.0       # entre pontos (anda ate 670 passos a ~10 ms cada + medida)
MAX_RUN_SECONDS = 3600.0
READ_SLICE = 0.05

# --- estado da corrida -------------------------------------------------------------------------------------
_state = "idle"                  # idle -> configured -> started -> running -> done | error
_plan = {}
_clock_khz = exp.CLOCK_KHZ_DEFAULT
_measures = exp.MEASURES_ASSUMED
_n_samples = 0
_t_start = 0.0
_last_rx = 0.0
_warned_extra = False


class AcquisitionError(RuntimeError):
    """Falha durante a aquisicao (o main.py marca a execucao como Error)."""


def log(prefix, msg):
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
    print(f"[{stamp}] [{prefix}] {msg}")
    if prefix.endswith("ERROR"):
        try:                                            # o logger existe no proxy do Pi; e opcional aqui
            from pic_interface.logger import ReportLog
            ReportLog(3, f"{prefix}: {msg}")
        except Exception:                               # noqa: BLE001
            pass


def _debug(prefix, msg):
    if dbuging == "on":
        log(prefix, msg)


# --- serie ------------------------------------------------------------------------------------------------
def read_line_from_serial(ser, timeout=1.0):
    """Le uma linha (termina em \\r ou \\n). Devolve "" se nada chegar a tempo."""
    if ser is None or not ser.is_open:
        return ""
    deadline = time.time() + timeout
    buf = bytearray()
    original = ser.timeout
    ser.timeout = READ_SLICE
    try:
        while time.time() < deadline:
            b = ser.read(1)
            if not b:
                continue
            if b in (b"\r", b"\n"):
                if buf:
                    return buf.decode("ascii", errors="replace").strip()
            else:
                buf.extend(b)
    finally:
        ser.timeout = original
    return buf.decode("ascii", errors="replace").strip() if buf else ""


def _write(raw):
    serial_port.write(raw)
    serial_port.flush()


def _is_banner(line):
    return exp.HARDWARE_BANNER in line or "CONFIG_START_NOT_DONE" in line


def _split(line):
    return [t for t in re.split(r"[\t ]+", line.strip()) if t]


def _is_data_prefix(token):
    """'C' (com tolerancia a um caracter perdido antes, como 'aC')."""
    return token == "C" or (token.endswith("C") and len(token) <= 3 and token[:-1].isalpha())


# --- ligacao ----------------------------------------------------------------------------------------------
def _candidate_ports(config):
    ports, baud = [], exp.DEFAULT_BAUD
    sp = config.get("serial_port", {}) if isinstance(config, dict) else {}
    if isinstance(sp, dict):
        try:
            baud = int(sp.get("baud", baud))
        except (TypeError, ValueError):
            pass
        restrict = sp.get("ports_restrict", [])
        ports += [restrict] if isinstance(restrict, str) else list(restrict)
    return ports, baud


def _probe(candidate):
    """So ESCUTA: a placa do condensador repete o banner enquanto esta livre."""
    deadline = time.time() + PROBE_SECONDS
    while time.time() < deadline:
        line = read_line_from_serial(candidate, timeout=0.5)
        if line:
            _debug("PROBE-RX", f"{candidate.port}: '{line}'")
            if _is_banner(line) or line == "START":
                return True
    return False


def do_init(config, debug_mode="on"):
    """Procura a placa do condensador nas portas serie e fica com a porta."""
    global serial_port, dbuging
    dbuging = str(debug_mode).lower()
    ports, baud = _candidate_ports(config)
    if not ports:
        log("INIT-ERROR", "serial_port.ports_restrict is empty or missing in the apparatus configuration: "
                          "no port to look at (the proxy only uses the ports listed there)")
        return False
    log("INIT", f"Looking for the capacitor board ('{exp.HARDWARE_BANNER}') on {ports} at {baud} baud, 8N1 "
                f"(listening only, nothing is sent to ports that are not identified)")
    for port in ports:
        try:
            cand = serial.Serial(port=port, baudrate=baud, bytesize=serial.EIGHTBITS, parity=serial.PARITY_NONE,
                                 stopbits=serial.STOPBITS_ONE, timeout=1)
        except Exception as error:                      # noqa: BLE001
            log("INIT-WARN", f"Could not open {port}: {error}")
            if "Permission denied" in str(error):
                log("INIT-HINT", f"Permission denied on {port}: sudo usermod -a -G dialout $USER, then log in again")
            continue
        if _probe(cand):
            serial_port = cand
            log("INIT-SUCCESS", f"Capacitor board found on {port}")
            return True
        log("INIT", f"{port} is not the capacitor board, closing it")
        cand.close()
    log("INIT-ERROR", "Capacitor board not found on any serial port")
    return False


def get_status():
    if serial_port is not None and serial_port.is_open:
        return {"status": "online", "hardware_id": exp.HARDWARE_ID, "port": serial_port.port}
    return {"status": "offline", "hardware_id": exp.HARDWARE_ID}


# --- configuracao -----------------------------------------------------------------------------------------
def _wait_board_idle():
    """Esvazia o buffer da placa com '\\r' e espera pelo banner (placa livre). (ok, razao)"""
    serial_port.reset_input_buffer()
    _write(b"\r")                                            # uma tecla perdida na placa nao estraga o comando
    deadline = time.time() + BOARD_IDLE_TIMEOUT
    warned = False
    while time.time() < deadline:
        line = read_line_from_serial(serial_port, timeout=1.0)
        if not line:
            continue
        if _is_banner(line):
            return True, ""
        if not warned and _is_data_prefix(_split(line)[0]):
            log("CONFIG-WARN", "The board is still finishing a previous run; waiting for it to be free")
            warned = True
    return False, f"the board did not become free within {BOARD_IDLE_TIMEOUT:.0f} s"


def do_config(myjson):
    """Valida a configuracao e envia  cfg ... .  Devolve (comando, True) ou (razao, False)."""
    global _state, _plan, _clock_khz, _measures, _n_samples, _warned_extra
    _state = "idle"
    if serial_port is None or not serial_port.is_open:
        return "the serial port is not open", False
    try:
        cmd, plan = exp.build_command(myjson.get("config") if isinstance(myjson, dict) else None)
    except exp.ConfigError as error:
        log("CONFIG-REFUSED", str(error))
        return str(error), False

    try:
        idle, why = _wait_board_idle()
        if not idle:
            return why, False
        _debug("CONFIG-TX", repr(cmd))
        _write(cmd)
        deadline = time.time() + ACK_TIMEOUT
        while time.time() < deadline:
            line = read_line_from_serial(serial_port, timeout=0.5)
            if not line:
                continue
            _debug("CONFIG-RX", line)
            if "EXPECTING" in line:
                return f"the board rejected the command ({line})", False
            if "STARTED" in line or "CONFIG_START_ACCEPTED" in line:
                _plan, _clock_khz, _measures = plan, exp.CLOCK_KHZ_DEFAULT, exp.MEASURES_ASSUMED
                _n_samples, _warned_extra, _state = 0, False, "configured"
                log("CONFIG-SUCCESS", f"board accepted: {cmd.decode().strip()}  "
                                      f"(expected {plan['expected_points']} points, interval {plan['interval']})")
                return cmd.decode("ascii").strip(), True
        return f"no confirmation from the board within {ACK_TIMEOUT:.0f} s", False
    except Exception as error:                              # noqa: BLE001
        log("CONFIG-ERROR", f"serial error while configuring: {error}")
        return f"serial error while configuring: {error}", False


def do_start():
    """O firmware ja arrancou com o cfg: so se arma a leitura (nao ha mais nada a enviar)."""
    global _state
    if _state != "configured" or serial_port is None or not serial_port.is_open:
        log("START-ERROR", f"cannot start (state '{_state}')")
        return False
    _state = "started"
    return True


def do_stop():
    """O firmware nao tem comando de paragem."""
    log("STOP", "The capacitor firmware cannot be stopped; waiting for the run to finish")
    return True


def do_reset():
    log("RESET", "Nothing to reset (the firmware has no reset command)")
    return True


# --- aquisicao --------------------------------------------------------------------------------------------
def _fail(message):
    global _state
    _state = "error"
    log("DATA-ERROR", message)
    raise AcquisitionError(message)


def receive_data_from_exp():
    """DATA_START, depois uma amostra de cada vez, por fim DATA_END. Nunca devolve None."""
    global _state, _n_samples, _t_start, _last_rx, _clock_khz, _measures, _warned_extra
    if _state == "started":
        _state, _n_samples, _t_start, _last_rx = "running", 0, time.time(), time.time()
        return "DATA_START"
    if _state in ("done", "idle", "configured"):
        return "DATA_END"
    if _state == "error":
        raise AcquisitionError("the acquisition already failed")

    while True:
        now = time.time()
        if now - _t_start > MAX_RUN_SECONDS:
            _fail(f"the run took more than {MAX_RUN_SECONDS:.0f} s")
        limit = FIRST_SAMPLE_TIMEOUT if _n_samples == 0 else SAMPLE_IDLE_TIMEOUT
        if now - _last_rx > limit:
            _fail(f"no data from the board for {limit:.0f} s (after {_n_samples} points)")
        line = ""
        try:
            line = read_line_from_serial(serial_port, timeout=1.0)
        except Exception as error:                          # noqa: BLE001
            _fail(f"serial error: {error}")
        if not line:
            continue
        _last_rx = time.time()
        _debug("DATA-RX", line)

        if _is_banner(line):                                # a placa voltou ao banner: a corrida acabou
            if _n_samples == 0:
                _fail("the run ended without any data point")
            _state = "done"
            log("DATA-DONE", f"run finished: {_n_samples} points (expected {_plan.get('expected_points')})")
            return "DATA_END"
        if line == "START":
            _fail("the board restarted during the run (watchdog or power)")
        if "EXPECTING" in line:
            _fail(f"the board rejected the configuration: {line}")

        tokens = _split(line)
        if not tokens or not _is_data_prefix(tokens[0]):
            _debug("DATA-IGNORE", f"unknown line: '{line}'")
            continue
        rest = tokens[1:]
        if rest and rest[0] == "PARAMETROS":
            try:
                _clock_khz = int(rest[1]) * 0.1               # unidades de 100 Hz
                asked = [str(_plan.get("start")), str(_plan.get("end")), str(_plan.get("points"))]
                if len(rest) >= 5 and rest[2:5] != asked:
                    log("DATA-WARN", f"the board reports start/end/points {rest[2:5]}, the request was {asked}")
            except (IndexError, ValueError):
                pass
            log("DATA", f"board parameters: clock {_clock_khz:.1f} kHz, line '{line}'")
            continue

        parsed = exp.parse_data_tokens(rest)
        if parsed is None:
            _debug("DATA-IGNORE", f"unreadable data line: '{line}'")
            continue
        counts, position = parsed
        sample = exp.data_to_json(counts, position, _measures, _clock_khz, time.time() - _t_start)
        if sample is None:
            log("DATA-WARN", f"ignoring a point with counts={counts}")
            continue
        _n_samples += 1
        expected = _plan.get("expected_points", 0)
        if expected and _n_samples > expected + 5 and not _warned_extra:
            log("DATA-WARN", f"the board is sending more points than the {expected} expected "
                             f"(firmware different from the source?)")
            _warned_extra = True
        return sample
