# Guion de la presentación

Proyecto Clausura: Bolsa de palabras con MPI. Tania Hernandez y Tamara Schnaas. 1 de diciembre de 2026.

Duración sugerida: **10 minutos + preguntas**. Cada diapositiva dice **qué va** (lo que se ve) y
**qué decir** (lo que se explica). Los números vienen de
[`evaluacion-experimental.md`](evaluacion-experimental.md); las respuestas a preguntas difíciles
están en [`descripcion-codigo.md`](descripcion-codigo.md), sección 6.

> ⚠️ Pendiente: decidir quién presenta cada parte. Sugerencia: Tania 1–4 y 9, Tamara 5–8 y 10.
> Las dos deben poder contestar preguntas de **cualquier** parte del código.

---

## 1. El problema (1 min)

**Qué va:** "k libros de Gutenberg → matriz k x V". Un pedazo de la matriz (filas = libros,
columnas = palabras) como en la p2 del enunciado.

**Qué decir:** contamos cuántas veces aparece cada palabra en cada libro. Con los 7 libros de prueba
salen 30,236 palabras distintas. Entrada: número de procesos y listado de URLs. Salida: un CSV.

## 2. Requisitos y cómo los cumplimos (1 min)

| Requisito (PDF del proyecto) | Cómo |
|---|---|
| Serial y MPI | `bolsa_serial.cpp` y `bolsa_mpi.cpp`, con las mismas funciones de conteo |
| k libros y q procesos | Reparto cíclico `i mod q` y trozos; probado con q = 1 a 11 |
| Descarga dinámica | `curl` desde el programa |
| Imprimir el speedup | Una sola corrida mide serial y paralelo e imprime los dos |
| Speedup > 1.2x | 1.58x a 3.87x con descarga real |

**Qué decir:** además de medir, el programa **compara** la matriz paralela con la serial en cada
corrida: 82 de 82 idénticas.

## 3. Versión serial: dónde se va el tiempo (1 min)

**Qué va:** la tabla de costo (contar ~70% del procesamiento) y "con red, la descarga es ~90%".

**Qué decir:** las dos cosas que vale la pena paralelizar son la descarga y el conteo. La palabra es
de 2 o más caracteres `a-z0-9`, igual que `CountVectorizer`; lo validamos contra sklearn.

## 4. Estrategia MPI: tres fases (1.5 min)

**Qué va:** el diagrama de fases de `descripcion-codigo.md` (sección 3): descarga → trozos con
`MPI_Alltoallv` → conteo → `MPI_Gatherv` → unión en el rank 0.

**Qué decir:** cada proceso descarga sus libros (cíclico, como en primos, p36). Luego los corta en
trozos de 256 KB y los reparte entre todos. Cada uno cuenta lo que recibe y el proceso 0 junta y
escribe el CSV.

## 5. La idea clave: repartir trozos, no libros (1.5 min)

**Qué va:** dos barras. Por libro: un proceso con `pg100` (5.4 MB) y los demás casi vacíos. Por
trozos: todos con la misma altura.

**Qué decir:** `pg100` pesa más que los otros 6 libros juntos. Si repartiéramos por libro, quien lo
recibe tardaría casi lo mismo que la serial: es el desbalance de carga que vimos con `static`
contra `dynamic` y con primos. Cortamos en un byte que no es letra ni número, así que contar por
trozos y sumar da exactamente lo mismo. El experimento B (libros parejos) da casi el mismo speedup:
el programa no depende de cómo estén repartidos los libros.

## 6. Comunicación (1 min)

**Qué va:** `MPI_Alltoall` (tamaños) + `MPI_Alltoallv` (trozos); `MPI_Gather` + `MPI_Gatherv`
(conteos). Nota: "no hay `Send`/`Recv` → no hay deadlock".

**Qué decir:** MPI no manda un `map`, así que lo aplanamos a bytes. `Alltoallv` es un `Scatter` que
hacen todos a la vez, con tamaños variables. No usamos `Reduce` porque cada proceso tiene palabras
distintas: no hay un arreglo común que sumar posición por posición.

## 7. Resultados (1.5 min)

**Qué va:** la gráfica `experiments/speedup_red.png` y la tabla del experimento C.

| q | Speedup total | Eficiencia |
|---|---|---|
| 2 | 1.58x | 0.79 |
| 4 | 2.69x | 0.67 |
| 8 | 3.87x | 0.48 |

**Qué decir:** Gutenberg estuvo en mantenimiento, así que descargamos los mismos 7 libros de un
espejo oficial; el programa no cambió, solo el listado de URLs. Con archivos locales (sin red) el
speedup va de 1.6x a 2.6x.

## 8. Por qué se aplana: Amdahl (1 min)

**Qué va:** la tabla "Amdahl contra medido" de la sección 4.1 de la evaluación.

**Qué decir:** la unión en el proceso 0 es ~20% del procesamiento y no se reparte. Por Amdahl el
procesamiento no puede pasar de ~5x. Lo medido queda debajo porque cortar, empaquetar y mandar
mensajes también cuesta ("Amdahl, pero…", p94).

## 9. Demostración en vivo (1 min)

Ver el plan de abajo.

## 10. Qué mejoraríamos (0.5 min)

- Repartir también la unión: cada proceso se queda con un rango alfabético de palabras.
- Descargar los libros grandes por pedazos con peticiones de rango HTTP.
- Traslapar descarga y conteo con `MPI_Isend`/`MPI_Irecv`.

---

## Plan para la demostración en vivo

**Antes de clase** (en la máquina con la que van a presentar):

```bash
cd proyectos/bolsa-palabras
mpic++ -O2 -std=c++17 src/mpi/bolsa_mpi.cpp -o bolsa_mpi
bash data/preparar_libros_locales.sh                     # por si no hay red
curl -sI https://www.gutenberg.org/cache/epub/100/pg100.txt | head -1   # ¿ya volvió Gutenberg?
```

**En clase, en este orden** (si uno falla, pasar al siguiente):

| Opción | Comando | Cuándo |
|---|---|---|
| 1 | `mpirun -np 4 ./bolsa_mpi data/urls.txt salida.csv` | Si `gutenberg.org` ya no responde 503 |
| 2 | `mpirun -np 4 ./bolsa_mpi data/urls_espejo.txt salida.csv` | Espejo (tarda ~5 s en total) |
| 3 | `mpirun -np 4 ./bolsa_mpi data/urls_locales.txt salida.csv` | Sin red (tarda < 1 s) |

Qué señalar en la salida: la línea `matrices serial y paralela identicas: si`, la tabla por fase y
`SPEEDUP (total, con descarga)`. Luego abrir `salida.csv` y mostrar el encabezado y una fila.

- **Si el profesor trae sus propias URLs:** se ponen en un archivo, una por línea, y se corre igual.
  Acepta URLs con o sin `https://` y rutas locales.
- **No correr varias veces seguidas contra `gutenberg.org`:** bloquea con 503 a quien hace muchas
  peticiones. Cada corrida descarga todo dos veces (serial y paralela).
