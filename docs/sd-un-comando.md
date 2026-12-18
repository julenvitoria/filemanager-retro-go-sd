# Un comando de tarjeta por transferencia (rama `sd-un-comando`)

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
- **Escritura:** el bloque se entrega al `FILE` como búfer lleno y `fflush()` lo
  escribe en un comando. Solo en el montaje SPI1 (RCC APB2ENR bit 12, la misma
  prueba que hace DosAT): en el otro montaje el firmware escribe sector a sector
  igualmente. Nunca desde la flash externa (0x90000000 en adelante), que en ese
  montaje se desconecta mientras se escribe la tarjeta.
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
| `src/main.c`, `src/tools.c` | solo con `FM_SELFTEST` (no en la compilación normal): el gancho que usa la prueba de gwemu |
| `tools/test/gwemu_sd_onecmd.py` | la prueba de gwemu |

El File Manager no abre `.7z` (el encargo lo nombraba): solo `.zip`.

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
fuerza la escritura entera para poder probarla en gwemu. En la consola, con el
montaje SPI1, el modo 1 ya escribe entero.

Tamaños vistos: las lecturas son casi todas de 16-64 KB (143 de 147) y las
escrituras también (74 de 89).

`tools/test/run.sh` (las pruebas de PC de sumas y zip) sigue pasando: 0 fallos.

## Medido en la consola

TODAVÍA NO: hace falta la consola. Pendiente (pasos 1 y 4 del encargo), cada
carga con `sd_onecmd` = 1 y 0 (la sonda lo cambia en la misma compilación):

| Carga | stdio (1 KB) | un comando | llamadas / tamaños |
|---|---|---|---|
| copiar un fichero de ~100 MB | | | |
| CRC32/MD5/SHA-1 de ese fichero | | | |
| descomprimir un .zip grande | | | |
| vídeo MJPEG (fps) | | | |

## Recomendación

Aún no: después de las medidas en la consola. En gwemu está probado que los
datos llegan bien; la ganancia en este proyecto todavía no está medida.
