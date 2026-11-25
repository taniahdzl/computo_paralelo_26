"""Proyecto Clausura: Bolsa de palabras con MPI (version en Python: mpi4py + numpy + requests).

Uso:  mpirun -np <q> python3 bolsa_mpi.py <urls.txt> <salida.csv>

Equivale a src/mpi/bolsa_mpi.cpp. En UNA sola corrida:
  1) El proceso 0 ejecuta la version SERIAL (descarga + conteo + CSV) y mide T_serial.
     Su CSV se guarda en <salida.csv>.serial.csv.
  2) Todos los procesos ejecutan la version PARALELA y se mide T_paralelo.
     Su CSV se guarda en <salida.csv>.
  3) El proceso 0 compara las dos matrices e imprime los tiempos y el speedup.

Regla de limpieza (igual que data/validar_sklearn.py y la version en C++): minusculas; una palabra
son 2 o mas caracteres a-z o 0-9 (solo ASCII). Cualquier otro byte separa palabras.

Version paralela (tres fases):
  1) DESCARGA por libro: el proceso r descarga los libros i con i % q == r (requests.get).
  2) CONTEO por TROZOS: repartir el conteo por libro no balancea (un libro puede ser el 75% del
     texto). Cada dueno corta sus libros en trozos de ~256 KB, en un byte separador para no
     partir palabras, y los reparte por turnos entre los q procesos (comm.alltoall). Cada
     proceso cuenta los trozos que recibe y suma por libro. Contar por trozos y sumar da lo mismo
     que contar el libro completo.
  3) UNION: los conteos se juntan en el proceso 0 (comm.gather), que los suma, arma el
     vocabulario (orden alfabetico) y escribe el CSV con una matriz de numpy (serial: Amdahl).
"""
import os
import re
import sys
from collections import Counter

import numpy as np
import requests
from mpi4py import MPI

TROZO = 256 * 1024  # tamano nominal de un trozo, en bytes
PALABRA = re.compile(rb"[a-z0-9]{2,}")
NO_ALNUM = re.compile(rb"[^A-Za-z0-9]")


def leer_urls(ruta):
    """Una URL por linea; se ignoran las lineas vacias y las que empiezan con '#'."""
    with open(ruta, encoding="utf-8") as f:
        lineas = [l.strip() for l in f]
    return [l for l in lineas if l and not l.startswith("#")]


def obtener_texto(fuente):
    """Devuelve los bytes del libro. 'fuente' puede ser una URL (con o sin esquema) o una ruta
    local que exista (sirve para probar sin internet)."""
    if not fuente.startswith(("http://", "https://")):
        if os.path.exists(fuente):
            with open(fuente, "rb") as f:
                return f.read()
        fuente = "https://" + fuente
    respuesta = requests.get(fuente, timeout=120)
    respuesta.raise_for_status()  # un 503 (bloqueo de Gutenberg) se reporta como error
    return respuesta.content


def contar(datos):
    """Cuenta las palabras de unos bytes (regla del encabezado). bytes.lower() solo toca ASCII."""
    return Counter(PALABRA.findall(datos.lower()))


def cortar_en_trozos(datos):
    """Corta 'datos' en trozos de ~TROZO bytes; cada corte cae en un byte que no es a-z/A-Z/0-9."""
    trozos, pos = [], 0
    while pos < len(datos):
        fin = min(pos + TROZO, len(datos))
        m = NO_ALNUM.search(datos, fin)  # primer separador a partir de 'fin'
        fin = m.start() if m else len(datos)
        trozos.append(datos[pos:fin])
        pos = fin
    return trozos


def escribir_csv(ruta, conteos):
    """CSV: primera fila = palabras (orden alfabetico); una fila por libro. Matriz de numpy."""
    vocab = sorted(set().union(*conteos)) if conteos else []
    indice = {w: j for j, w in enumerate(vocab)}
    matriz = np.zeros((len(conteos), len(vocab)), dtype=np.int64)
    for i, c in enumerate(conteos):
        for palabra, n in c.items():
            matriz[i, indice[palabra]] = n
    np.savetxt(ruta, matriz, fmt="%d", delimiter=",",
               header=",".join(w.decode("ascii") for w in vocab), comments="")
    return vocab


def main():
    comm = MPI.COMM_WORLD
    rank, q = comm.Get_rank(), comm.Get_size()
    if len(sys.argv) != 3:
        if rank == 0:
            print(f"Uso: mpirun -np <q> python3 {sys.argv[0]} <urls.txt> <salida.csv>")
        return 1
    ruta_urls, ruta_salida = sys.argv[1], sys.argv[2]
    urls = leer_urls(ruta_urls)
    k = len(urls)

    # ------------------------ 1) SERIAL (solo el proceso 0) ------------------------
    conteos_serial, s_descarga, s_proceso = None, 0.0, 0.0
    if rank == 0:
        t0 = MPI.Wtime()
        textos = [obtener_texto(u) for u in urls]
        t1 = MPI.Wtime()
        conteos_serial = [contar(t) for t in textos]
        escribir_csv(ruta_salida + ".serial.csv", conteos_serial)
        t2 = MPI.Wtime()
        s_descarga, s_proceso = t1 - t0, t2 - t1
        del textos

    # ------------------------ 2) PARALELO (todos) ------------------------
    comm.Barrier()
    p0 = MPI.Wtime()

    # 2a) descargar los libros propios (libro i si i % q == rank)
    mis_libros = list(range(rank, k, q))
    mis_textos = [obtener_texto(urls[i]) for i in mis_libros]
    comm.Barrier()
    p1 = MPI.Wtime()

    # 2b) repartir trozos entre todos los procesos, por turnos (cada dueno empieza en otro destino)
    para = [[] for _ in range(q)]
    turno = rank
    for i, datos in zip(mis_libros, mis_textos):
        for trozo in cortar_en_trozos(datos):
            para[turno % q].append((i, trozo))
            turno += 1
    del mis_textos
    recibidos = comm.alltoall(para)

    # 2c) contar los trozos recibidos, sumando por libro
    mios = {}
    for lista in recibidos:
        for i, trozo in lista:
            mios.setdefault(i, Counter()).update(contar(trozo))
    comm.Barrier()
    p15 = MPI.Wtime()

    # 2d) juntar en el proceso 0, que suma, arma el vocabulario y escribe el CSV
    todos = comm.gather(mios, root=0)
    conteos_par = None
    if rank == 0:
        conteos_par = [Counter() for _ in range(k)]
        for d in todos:
            for i, c in d.items():
                conteos_par[i].update(c)
        escribir_csv(ruta_salida, conteos_par)
    comm.Barrier()
    p2 = MPI.Wtime()

    # ------------------------ 3) RESULTADOS (proceso 0) ------------------------
    if rank == 0:
        p_descarga, p_proceso, p_union = p1 - p0, p2 - p1, p2 - p15
        t_serial, t_par = s_descarga + s_proceso, p_descarga + p_proceso
        iguales = all(dict(a) == dict(b) for a, b in zip(conteos_serial, conteos_par))
        print(f"libros={k} procesos={q}")
        print(f"matrices serial y paralela identicas: {'si' if iguales else 'NO'}")
        print("                      serial    paralelo   speedup")
        print(f"descarga (s)       {s_descarga:.6g}   {p_descarga:.6g}   {s_descarga / p_descarga:.6g}")
        print(f"procesamiento (s)  {s_proceso:.6g}   {p_proceso:.6g}   {s_proceso / p_proceso:.6g}")
        print(f"  de ello, union serial en el proceso 0 (sumar + vocabulario + CSV): {p_union:.6g} s")
        print(f"TOTAL (s)          {t_serial:.6g}   {t_par:.6g}   {t_serial / t_par:.6g}")
        print(f"SPEEDUP (total, con descarga) = {t_serial / t_par:.6g}")
        if not iguales:
            print("ERROR: las matrices no coinciden", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
