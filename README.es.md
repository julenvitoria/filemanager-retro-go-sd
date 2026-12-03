# File Manager — explorador de archivos para Game & Watch (Retro-Go SD)

[English](README.md) | **Español**

Homebrew GWHB para el firmware Retro-Go SD 2.x (rama `external_cores`) que permite manejar la
tarjeta SD desde la propia consola: copiar, mover, renombrar, borrar, ver y editar archivos.

## Qué hace

- **Navegar** por toda la SD, con las carpetas primero, en orden alfabético y con los tamaños.
- **Copiar, cortar (mover) y pegar** archivos y **carpetas completas**, con todo su contenido.
- **Renombrar**, **borrar** (con confirmación), **crear carpetas** y **crear archivos de texto**.
- **Selección múltiple**: las acciones se aplican a todo lo seleccionado.
- **Ver** archivos de texto, en hexadecimal e **imágenes**: JPEG, PNG, GIF (también animados) y BMP
  (también las capturas del firmware).
- **Ver vídeos**: AVI con vídeo Motion-JPEG y sonido PCM o MP3 (los tuyos se convierten con un comando de
  ffmpeg).
- **Escuchar música**: MP3 (también MP2), FLAC, OGG Vorbis, WAV y AIFF, siguiendo con el siguiente archivo de la carpeta.
- **Editar texto** (`.txt`, `.cfg`, `.ini`…) con un teclado en pantalla.
- **Editar en hexadecimal** cualquier archivo, con un teclado hexadecimal.
- **Información** de archivos y carpetas, y de la **tarjeta SD** (capacidad, usado, libre).
- **Descomprimir** archivos `.zip`, aquí o en una carpeta propia.
- **Comprobar** un archivo: su CRC32, MD5 y SHA-1 (para compararlos con No-Intro o con la tabla de
  una release).
- **Limpiar archivos de Mac**: los `._`, `.DS_Store`, carpetas `__MACOSX` y la papelera que dejan
  macOS e iPhone/iPad en la tarjeta, en una carpeta, con sus subcarpetas o en toda la tarjeta.
- **Lo que más ocupa**: las carpetas más grandes de la tarjeta, de mayor a menor.

Los textos salen en español o en inglés según el idioma del firmware (cualquier otro idioma usa
el inglés).

## Instalación

Copia `FileManager.bin` a `/homebrews/` en la SD. Aparece en la pestaña **Homebrew** como
"File Manager".

## Firmware

Funciona con cualquier firmware Retro-Go SD 2.x (ABI v2, 908 bytes). El firmware oficial incluye
dos funciones más para él desde el commit
[d2b3868](https://github.com/sylverb/game-and-watch-retro-go-sd/commit/d2b3868c9c7980a0d48c28465234f12902528fdd)
("firmware ABI: expose rg_storage_rename and rg_storage_free_space", rama `external_cores`). Con un
firmware de ese commit en adelante hay estas mejoras:

| | Firmware anterior | Firmware con d2b3868 o posterior |
|---|---|---|
| Renombrar / mover | Copia y borra (lento con archivos grandes) | Instantáneo |
| Guardar en el editor de texto | Directamente sobre el archivo | Copia temporal + sustitución |
| Tarjeta SD (capacidad / libre) | No disponible | Sí |

El programa detecta solo qué firmware tiene. Lo hace leyendo esas dos funciones más allá de los
908 bytes del ABI, solo si el campo `size` del firmware las incluye (`src/fsops.c`).

## Manual

El [manual](docs/manual.es.md) explica cada pantalla y cada botón:

- [1. La lista de archivos](docs/manual.es.md#1-la-lista-de-archivos)
- [2. El menú de acciones (GAME)](docs/manual.es.md#2-el-menú-de-acciones-game)
- [3. Copiar, mover y pegar](docs/manual.es.md#3-copiar-mover-y-pegar)
- [4. El teclado de nombres (renombrar, nueva carpeta, nuevo archivo)](docs/manual.es.md#4-el-teclado-de-nombres-renombrar-nueva-carpeta-nuevo-archivo)
- [5. El editor de texto](docs/manual.es.md#5-el-editor-de-texto)
- [6. El visor y editor hexadecimal](docs/manual.es.md#6-el-visor-y-editor-hexadecimal)
- [7. El visor de imágenes](docs/manual.es.md#7-el-visor-de-imágenes)
- [8. El reproductor de vídeo](docs/manual.es.md#8-el-reproductor-de-vídeo): qué vídeos reproduce, y el comando de ffmpeg para convertir los tuyos
- [9. El reproductor de audio](docs/manual.es.md#9-el-reproductor-de-audio): los formatos, y cómo convertir los demás
- [10. Consejos](docs/manual.es.md#10-consejos)
- [11. Descomprimir](docs/manual.es.md#11-descomprimir)
- [12. Limpiar archivos de Mac](docs/manual.es.md#12-limpiar-archivos-de-mac)

## Más

- [Desarrollo](docs/development.es.md): cómo compilarlo, cómo está organizado el código y qué se ha probado.

## Licencia

MIT (ver `LICENSE`). Las cabeceras de `sdk/include/` mantienen sus licencias originales; picojpeg
es de dominio público, miniz es MIT, minimp3 es CC0 y stb_vorbis es de dominio público (`src/third_party/`).
