#!/bin/bash
# Experimento CON DESCARGA REAL: corre bolsa_mpi varias veces para cada q sobre un listado de URLs
# y guarda la salida en el formato que lee experiments/analizar_corridas.py ("q=<q> rep=<r>" y
# luego la tabla que imprime bolsa_mpi).
#
# Uso (desde proyectos/bolsa-palabras):
#   bash experiments/correr_red.sh                          # data/urls_espejo.txt, q = 1 2 4 8, 3 reps
#   bash experiments/correr_red.sh data/urls_espejo_pglaf.txt "2 4" 5
#
# Cada corrida descarga los libros DOS veces (serial y paralela, ~9 MB cada vez), por eso hay pocas
# repeticiones y una pausa entre corridas: para no cargar de mas al servidor espejo.
# Si una descarga falla, bolsa_mpi termina con MPI_Abort y el script se detiene (set -e).
set -e
URLS="${1:-data/urls_espejo.txt}"
QS="${2:-1 2 4 8}"
REPS="${3:-3}"
SALIDA="experiments/corridas_red.txt"
PAUSA=3  # segundos entre corridas

mpic++ -O2 -std=c++17 src/mpi/bolsa_mpi.cpp -o bolsa_mpi
: > "$SALIDA"
for q in $QS; do
  for r in $(seq 1 "$REPS"); do
    echo "q=$q rep=$r" | tee -a "$SALIDA"
    mpirun -np "$q" ./bolsa_mpi "$URLS" salida_red.csv | tee -a "$SALIDA"
    sleep "$PAUSA"
  done
done
echo "Listo: $SALIDA. Resumen:"
echo "  python3 experiments/analizar_corridas.py $SALIDA experiments/resultados_red.csv \\"
echo "      experiments/speedup_red.png \"Bolsa de palabras: 7 libros de un espejo de Gutenberg\""
