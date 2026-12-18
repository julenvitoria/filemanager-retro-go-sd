# Un comando de tarjeta por transferencia

[English](sd-one-command.md)

## Qué y por qué

El stdio del firmware (newlib-nano) da a cada `FILE` un búfer de 1 KB, y un
`fread()`/`fwrite()` grande pasa por él a trozos de 1 KB: un comando de tarjeta
por KB. Copiar, sumar y descomprimir mueven 16-32 KB cada vez, así que pagaban
16-32 comandos donde basta uno. En DosAT el mismo arreglo dejó la escritura de
4 KB en 3,5 ms en vez de 11,3 ms (consola, 2026-12-18).

`src/sd_onecmd.c` es ese arreglo, sacado de `sd_fread`/`sd_fwrite` de DosAT
(`src/main.c`, "ONE CARD COMMAND PER TRANSFER"; `docs/12_memory_tiers.md` §9g):

- **Lectura:** si la transferencia es al menos tan grande como el búfer del
  `FILE`, primero se copia lo que el `FILE` ya tenía leído; luego su búfer pasa a
  ser la memoria de destino y `fread()` lo llena con UN `f_read` de ese tamaño.
  El búfer original vuelve siempre (`fclose()` lo libera), con `_r = 0`.
- **Escritura:** el bloque se entrega al `FILE` como búfer lleno, en piezas de
  4 KB, y `fflush()` escribe cada pieza en un comando (abajo, por qué 4 KB y no
  el bloque entero). Solo en el montaje SPI1 (RCC APB2ENR bit 12, la misma
  prueba que hace DosAT): en el otro montaje el firmware escribe sector a sector
  igualmente. Nunca desde la flash externa (0x90000000 en adelante), que en ese
  montaje se desconecta mientras se escribe la tarjeta.
- Un `FILE` recién abierto todavía no tiene búfer: un byte pasa primero por
  stdio para que lo tenga, y el resto va entero.
- Lo pequeño, los flujos sin búfer y los que van en el otro sentido siguen por
  stdio. En el PC (tools/test) `sd_fread`/`sd_fwrite` son stdio sin más.
- El driver SPI de la tarjeta copia cada bloque por su propio búfer de DMA
  (`user_diskio_spi.c`), así que la memoria de destino puede estar en cualquier
  sitio.

## Qué cambia

| Fichero | Cambio |
|---|---|
| `src/sd_onecmd.c`, `.h` | el módulo; `sd_onecmd` (interruptor en marcha, por defecto `SD_ONECMD`=1), `sd_onecmd_mount`, `sd_rd_stats`/`sd_wr_stats` (llamadas, enteras, bytes, ciclos/256, tamaños) |
| `src/fsops.c` | `copy_file()`: `sd_fread`/`sd_fwrite` (32 KB); el título de la barra muestra los MB/s (`op_header()`) |
| `src/tools.c` | las sumas leen con `sd_fread` (32 KB) |
| `src/unzip.c` | datos guardados y comprimidos: `sd_fread` (16 KB) al leer, `sd_fwrite` al escribir; las cabeceras siguen por stdio |
| `src/video.c` | fotogramas MJPEG: `sd_fread` |
| `Makefile` | `src/sd_onecmd.c`; `FM_DEFS` para definiciones extra |
| `src/main.c`, `src/tools.c` | solo con `FM_SELFTEST` (no en la compilación normal): el gancho que usan las pruebas |
| `tools/test/gwemu_sd_onecmd.py` | la prueba de gwemu |
| `tools/test/console_sd_onecmd.py` | la prueba en la consola, por la sonda ST-Link |

## Probado en gwemu (nivel 2; sin tiempos)

`tools/test/gwemu_sd_onecmd.py`, con una compilación `FM_SELFTEST`, con el
truco y sin él:

Fichero de 2.097.929 B aleatorio, zip con 4 entradas (guardada de 70.001 B,
comprimidas de 208.008, 300 y 100.003 B). Las tres comprobaciones pasan en los
tres modos: la copia es idéntica byte a byte, el CRC32 coincide con el del PC
(7ab2a321) y las 4 entradas del zip salen idénticas.

| Modo (`SD_ONECMD`) | lecturas (enteras / total) | escrituras (enteras / total) | resultado |
|---|---|---|---|
| 0, stdio | 0 / 147 | 0 / 89 | PASA |
| 1, normal | 146 / 147 | 0 / 89 (*) | PASA |
| 2, escritura entera en cualquier montaje | 146 / 147 | 83 / 89 | PASA |

(*) gwemu no pone el bit SPI1EN del RCC, así que en el emulador el modo 1 trata
la tarjeta como el otro montaje y escribe por stdio. Por eso existe el modo 2:
fuerza la escritura entera para poder probarla en gwemu (no es para el otro
montaje de la consola). En la consola, con el
montaje SPI1, el modo 1 ya escribe entero.

Tamaños vistos: las lecturas son casi todas de 16-64 KB (143 de 147) y las
escrituras también (74 de 89).

`tools/test/run.sh` (las pruebas de PC de sumas y zip) sigue pasando: 0 fallos.

## Las escrituras van en piezas de 4 KB

Una lectura grande sigue siendo UN comando. Una escritura grande se manda en
piezas de 4 KB (`SD_WR_PIECE`), cada una de un comando: en DosAT, el
guardado escrito en piezas de 32 KB rompió Doom al cargarlo en la consola
(2026-12-18), y el mismo fichero escrito en piezas de 4 KB no. 4 KB es el
tamaño probado en la consola (5.600 escrituras leídas de vuelta, todas bien).
gwemu no puede verlo: nunca toma el camino de la escritura entera en el modo
normal.

## Medido en la consola (2026-12-18)

`tools/test/console_sd_onecmd.py`, las mismas tres tareas sobre un fichero
de 8.389.385 B y el mismo zip, la misma consola (montaje SPI1), una
compilación con el truco y otra sin él. Tiempos del reloj de la consola
(`HAL_GetTick`), no del PC.

| Tarea | stdio (1 KB) | un comando | |
|---|---|---|---|
| copiar 8 MB (leer + escribir) | 33,1 s (0,24 MB/s) | 11,1 s (0,72 MB/s) | x3,0 |
| CRC32 de la copia (leer) | 4,7 s (1,70 MB/s) | 2,7 s (2,98 MB/s) | x1,8 |
| descomprimir el zip (4 ficheros, 378 KB) | 2,2 s | 1,3 s | x1,7 |

Las tres tareas salen bien en los dos casos: el CRC32 de la copia coincide con
el del PC y los 4 ficheros del zip, leídos de vuelta por la sonda, son
idénticos. Llamadas: 530 de 531 lecturas y 275 de 281 escrituras enteras, casi
todas de 16-64 KB.

No medido: el vídeo MJPEG (sus lecturas pasan por el mismo `sd_fread`).

## Riesgo

El cambio se apoya en los campos internos del `FILE` de newlib-nano; si el
firmware cambia de biblioteca C, hay que volver a pasar
`tools/test/console_sd_onecmd.py` (o compilar con `SD_ONECMD=0`). Lo limpio
sería una llamada del firmware que lea o escriba un bloque entero.
