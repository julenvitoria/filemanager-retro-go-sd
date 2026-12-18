# Desarrollo

*[Read in English](development.md) · [Volver al README](../README.es.md)*

## Compilar

Con el Arm GNU Toolchain 15.2.rel1 (el mismo que usa retro-go-sd):

    make GCC_PATH=/ruta/a/arm-gnu-toolchain-15.2.rel1-x86_64-arm-none-eabi/bin

O con Docker: `make docker`. Sale `build/FileManager.bin`.

Para probar la interfaz en español en el emulador sin cambiar el idioma del firmware:
`make CORE_C_DEFS="-DPROJECT_KIND_HOMEBREW=1 -DFM_TEST_ES"`.

`sdk/` es el SDK de cores/homebrews de Retro-Go SD (ABI v2 de 908 bytes, a propósito: así el
programa arranca también en firmwares sin las funciones nuevas).

## Código

Los visores y reproductores son **overlays**: no están en la RAM todo el tiempo. Cada grupo
(visores/editores de texto y hexadecimal; visor de imágenes; reproductores de vídeo y audio) se
enlaza en la misma ventana de RAM y va guardado detrás del programa en `FileManager.bin`; al abrir
un archivo se carga en esa ventana el que necesita. Sigue siendo un solo archivo para instalar y
deja unos 75 KiB de RAM libres para cosas nuevas (la ventana mide 74 KiB, lo que ocupa el overlay
más grande, el de vídeo y audio con OGG). Ver `ld/filemanager.ld`, `src/ovl.c` y
`tools/append_overlays.py`.

- `src/main.c`: lista, menús, portapapeles, acciones, entrada.
- `src/ovl.c`: carga los overlays; `src/filetypes.c`: qué visor abre cada archivo.
- `src/fsops.c`: rutas y operaciones recursivas (copiar, mover, borrar, contar) con progreso.
- `src/sd_onecmd.c`: un bloque leído o escrito con un comando de tarjeta en vez de uno por KB
  (copiar x3, sumar x1,8 en la consola); ver [sd-one-command.es.md](sd-one-command.es.md).
- `src/osk.c`: teclado de nombres (pantalla completa).
- `src/kbd.c`: teclado acoplado abajo (texto, hexadecimal y columna de texto del editor hex).
- `src/editor.c`: editor de texto.
- `src/viewer.c`: visores de texto y hexadecimal (con el editor hexadecimal).
- `src/image.c`: visor de imágenes (JPEG, PNG, GIF, BMP) con un escalado por bandas.
- `src/video.c`: reproductor de vídeo AVI/MJPEG.
- `src/audio.c`: reproductor de audio MP3/FLAC/OGG/WAV; `src/flac.c`: un decodificador FLAC propio y
  pequeño; `src/ogg.c`: OGG Vorbis con stb_vorbis, con su memoria en el búfer compartido.
- Overlay de herramientas: `src/tools.c` (la parte de la consola: diálogos, resultados), `src/hash.c`
  (CRC32, MD5, SHA-1), `src/extract.c` + `src/unzip.c` (zip). Se compilan también en el PC:
  `tools/test/run.sh` los comprueba contra `zipfile` y `hashlib` de Python.
- `src/third_party/`: [picojpeg](https://github.com/richgel999/picojpeg) (dominio público) y la
  parte de descompresión de [miniz](https://github.com/richgel999/miniz) (MIT), para JPEG y PNG;
  [minimp3](https://github.com/lieff/minimp3) (CC0) para MP3;
  [stb_vorbis](https://github.com/nothings/stb) (dominio público, la copia del
  [pce-go-retro-go-sd](https://github.com/sylverb/pce-go-retro-go-sd) de sylverb) para OGG.

## Estado

Probado en el emulador gwemu, con el firmware `external_cores` con el cambio y sin él:

- navegación;
- visores de texto y hexadecimal;
- visor de imágenes: JPEG grande (a 1/8) y normal, JPEG en grises, aviso de JPEG progresivo, PNG
  (pequeño ampliado, RGBA, paleta, 16 bits, entrelazado), GIF animado, BMP, pasar de imagen con
  izquierda/derecha;
- reproductor de vídeo: reproducción con sonido, pausa, saltos adelante y atrás, final del
  archivo, vídeo sin sonido, sonido estéreo a 24 kHz (convertido) y los avisos de MPEG-4,
  tamaño excesivo y MP4;
- reproductor de audio: MP3 CBR/VBR/mono/22-48 kHz, MP2, WAV de 8/16/24 bits, flotante, A-law,
  µ-law, FLAC de 16/24 bits, mono, todos los modos estéreo y bloques de 8192 muestras (todos
  comparados muestra a muestra con ffmpeg), títulos ID3v1/v2, saltos, pausa,
  siguiente/anterior y final de archivo, el menú de Retro-Go y el indicador de volumen;
  OGG Vorbis de 11 a 48 kHz, mono y estéreo, calidad 0 a 10 (comparado con ffmpeg), sus
  etiquetas, una carátula dentro de las etiquetas, un archivo cortado y los avisos de Opus y de 6
  canales; WAV ADPCM IMA/MS y AIFF/AIFC (también comparados con ffmpeg); vídeo AVI con
  sonido MP3;
- copia de carpetas con subcarpetas: resultado idéntico byte a byte;
- mover (instantáneo y por copia + borrado);
- renombrar con el teclado;
- crear y borrar carpetas;
- selección múltiple;
- pegar en la misma carpeta;
- información, tarjeta SD y menú de PAUSE;
- editor hexadecimal: escribir cifras con el teclado, escribir texto en la columna de texto,
  guardar y descartar;
- editor de texto: escribir, borrar, mover, Mayús, guardar (CRLF y UTF-8 intactos), salir sin
  guardar y crear un archivo nuevo.

Todo se ha probado también en la consola: la parte de archivos (navegar, copiar y sobrescribir,
mover, renombrar, borrar…), los editores de texto y hexadecimal con sus teclados, el visor de
imágenes, el reproductor de vídeo (sonido PCM y MP3) y el de audio.
