# QIANLI iBridge A3 (Tail-QL) hardware notes

Community notes and tools for inspecting and patching fonts and images in the **QIANLI iBridge A3** charge-connector tester (product name **Tail-QL**).

**This repository is not affiliated with, endorsed by, or related to QIANLI (潜力 / 深圳市长顺教育科技有限公司).** It does **not** include vendor firmware, installer binaries (`mAi.exe`, `Updata.exe`), reconstructed or decompiled source, or extracted glyph/image dumps. Bring your own dump from a device you own.

Scripts and documentation in this repository are released under the [MIT License with Anthropic Exclusion](LICENSE).

A related discussion is in [r/hardwarehacking](https://www.reddit.com/r/hardwarehacking/comments/1x3a4hu).

---

## English

### Hardware

- **MCU:** HDSC/XHSC **HC32F460** (Arm Cortex-M4). Official SVD and reference manuals are available from the silicon vendor (HDSC/XHSC); they are not redistributed here.
- **Display:** 240×284 panel driven by an **NV3030B-like** controller. Init and window commands match that family (`0x2A` / `0x2B` / `0x2C` to set a window and stream pixels). Rotation 1 applies a Y offset of `0x24`. Pixel format is RGB565, high byte first. The panel size appears as `0xF0 × 0x11C` in `lcd_set_rotation` at `0x15D74`.

### Memory map

Flash layout deduced from the application image:

| Range | Contents |
|---|---|
| `0x0000`–`0x9FFF` | Bootloader. **Not present** in the official application `.bin`. Needs an SWD dump of the device. |
| `0xA000`–`0xDFFF` | Parameter store (EEPROM emulation), two pages at `0xA000` and `0xC000`. Records are `{0xFF, id, len, bcc}` plus payload. |
| `0xE000`–`0x3694B` | Application (the official `Tail-QL.bin` image). |

SRAM used by the image includes a region at `0x1FFF8000` (RW data is decompressed there at boot; initial SP is `0x1FFFE440` in SRAMH).

### Application image format

- The application **loads at `0xE000`**, not at `0x0`. In a typical official `.bin`, file offset `0` corresponds to address `0xE000` (the reset vector in the file points at `0xE38D`).
- **No image header, no global CRC, no encryption, and no signature.** The file is a raw flash image. ARMCC/armlink scatter-load data runs to the end of the file, so there is no footer either.
- The only check performed by the official PC tool `mAi.exe` is that **the byte at file offset `0x300` equals `Q`** (the `TailDetect` value from its `Config.ini`). Otherwise it reports a file-type error (文件类型错误). In the stock image, address `0xE300` (offset `0x300`) holds the product label `"QLW\0"`. A modified application image must keep those bytes.
- Transfer frames used by the updater have the shape `DA | len u16 LE | model | cmd | seq | flag | BCC | payload[len]`, where **BCC is the XOR of the payload bytes**. That is a per-frame check only, not an image checksum. Font and image tables live in flash (read-only); patching them in place at constant size does not require recomputing any image-wide checksum.

### Font and image formats

Text is drawn by **`lcd_draw_string` at `0x165C4`**. It picks a font from the size argument (12, 16, 24, or 48) and advances `x` by `size/2` for each character.

All fonts are:

- **1 bit per pixel**, **row-major** (horizontal rows, 逐行式)
- **MSB = leftmost pixel**, `1` = foreground ink (阴码, 顺向)
- **Rows padded to a whole number of bytes** (`ceil(width / 8)` bytes per row)
- **Fixed width**, **no compression**, no width table
- This is the default output style of tools such as PCtoLCD2002. It is **not** the SSD1306 page/column format.

| Font | Address | Glyphs | Bytes / glyph | Indexing |
|---|---|---|---|---|
| ASCII 6×12 | `0x20A8A` | 95 (`0x20`–`0x7E`) | 12 (1 byte/row, 6 used bits) | `(c - 0x20) * 12` |
| ASCII 8×16 | `0x2048A` | 95 (+1 padding entry) | 16 | `(c - 0x20) * 16` |
| ASCII 12×24 | `0x20EFE` | 95 | 48 (2 bytes/row, 12 used bits) | `(c - 0x20) * 48` |
| Digits 24×48 | `0x23AA0` | 12 (`.`, `/`, `0`–`9`) | 144 (3 bytes/row) | `(c - 0x2E) * 144` |
| CJK 12×12 | `0x220CE` | 9 | 2 + 24 | record `{GB2312[2], bitmap}`, linear search |
| CJK 16×16 | `0x221B8` | 70 | 2 + 32 | same |
| CJK 24×24 | `0x22B04` | 54 | 2 + 72 | same |

CJK tables are indexed by a **2-byte GB2312 code**. The number of entries is **hard-coded** in the draw loops, so adding a new character means replacing an existing slot, or changing that bound and moving the table.

RGB565 images are drawn by a routine at `0x16568`: raw, row-major, 2 bytes per pixel, **big-endian**, no header. They occupy a contiguous region from `0x24160` to `0x36470` (USB-C pinout 70×230, Lightning pinout 63×233, a 160×30 logo, and a few icons).

### GPIO naming note

An early pass of the analysis swapped two GPIO helpers. The confirmed names are:

- `0x12E24` = **`GPIO_ResetPins`**
- `0x12F8C` = **`GPIO_SetPins`**

### Dumping your own firmware

Work only on hardware you own.

1. **Application image from the official upgrade package.** The vendor's PC installer ships a raw `Tail-QL.bin`. Treat file offset `0` as address `0xE000`. That image does **not** contain the bootloader.
2. **SWD dump of the MCU flash.** The HC32F460 exposes SWD (SWDIO/SWCLK). If readout protection allows it, a full dump is the way to recover the bootloader at `0x0000`–`0x9FFF` and the parameter pages at `0xA000`–`0xDFFF`, as well as the application at `0xE000`. On a full dump, pass the load address of the file to the scripts with `--base` (use `0x0` if the file starts at the beginning of flash; use `0xE000` if it is an application-only image).

This repository does not ship any dump.

### Extracting and replacing fonts and images

Install the dependency, then point the scripts at **your** `.bin`:

```bash
pip install -r requirements.txt

# Decode the seven font tables to PNG sheets + fonts.json
python3 scripts/tailql_fonts.py path/to/Tail-QL.bin out_fonts/

# Extract the known RGB565 images
python3 scripts/tailql_images.py path/to/Tail-QL.bin out_images/

# Replace one glyph; writes a NEW file and never flashes the device
python3 scripts/tailql_patch_glyph.py path/to/Tail-QL.bin patched.bin ascii_8x16 A glyph.png

# Explore a raw 1 bpp region (addresses are flash addresses, base 0xE000 by default)
python3 scripts/raw_bitmap_view.py path/to/Tail-QL.bin 0x20A8A 0x20EFE 1 12 preview.png
```

`tailql_patch_glyph.py` thresholds and resizes the PNG to the font cell. For CJK, the character must already exist in the table. Keep bytes at offset `0x300` (`QLW\0` in the stock image) unchanged. The script does not write to the device; flashing is up to you and is outside the scope of this repository.

### Open questions

- The **bootloader at `0x0`–`0x9FFF`** is missing from the application image. An SWD dump is needed to confirm how update blocks are addressed and whether the bootloader checks the image.
- **`Updata.exe`** (the PC-side updater bundled next to `mAi.exe`) has not been analysed.
- The HC32F460 datasheet and reference manual are not included here; get them from HDSC/XHSC.

---

## Français

### Matériel

- **MCU :** HDSC/XHSC **HC32F460** (Arm Cortex-M4). Le SVD et les manuels officiels sont disponibles chez le fabricant du silicium (HDSC/XHSC) ; ils ne sont pas redistribués ici.
- **Affichage :** dalle **240×284** pilotée par un contrôleur de type **NV3030B**. L'init et les commandes de fenêtre correspondent à cette famille (`0x2A` / `0x2B` / `0x2C` pour ouvrir une fenêtre et envoyer les pixels). En rotation 1, un décalage Y de `0x24` est appliqué. Les pixels sont en RGB565, octet de poids fort en premier. La taille apparaît comme `0xF0 × 0x11C` dans `lcd_set_rotation` en `0x15D74`.

### Carte mémoire

Disposition de la flash déduite de l'image applicative :

| Plage | Contenu |
|---|---|
| `0x0000`–`0x9FFF` | Bootloader. **Absent** du `.bin` applicatif officiel. Un dump SWD de l'appareil est nécessaire. |
| `0xA000`–`0xDFFF` | Zone de paramètres (émulation d'EEPROM), deux pages en `0xA000` et `0xC000`. Enregistrements `{0xFF, id, len, bcc}` plus les données. |
| `0xE000`–`0x3694B` | Application (l'image officielle `Tail-QL.bin`). |

La SRAM utilisée comprend une zone en `0x1FFF8000` (les données RW y sont décompressées au démarrage ; le SP initial vaut `0x1FFFE440`, dans SRAMH).

### Format de l'image applicative

- L'application **se charge en `0xE000`**, et non en `0x0`. Dans un `.bin` officiel typique, l'offset `0` du fichier correspond à l'adresse `0xE000` (le vecteur de reset pointe sur `0xE38D`).
- **Pas d'en-tête, pas de CRC global, pas de chiffrement, pas de signature.** Le fichier est une image flash brute. Les données de scatter-load ARMCC/armlink vont jusqu'à la fin du fichier : il n'y a pas non plus de pied de page.
- Le seul contrôle effectué par l'outil PC officiel `mAi.exe` est que **l'octet à l'offset `0x300` du fichier vaille `Q`** (valeur `TailDetect` de son `Config.ini`). Sinon il affiche une erreur de type de fichier (文件类型错误). Dans l'image d'origine, l'adresse `0xE300` (offset `0x300`) contient l'étiquette `"QLW\0"`. Une image applicative modifiée doit conserver ces octets.
- Les trames de transfert de l'outil de mise à jour ont la forme `DA | len u16 LE | model | cmd | seq | flag | BCC | payload[len]`, où le **BCC est le XOR des octets du payload**. C'est un contrôle par trame, pas une somme de contrôle de l'image. Les tables de polices et d'images sont en flash (lecture seule) : un patch à taille constante n'oblige à recalculer aucun checksum global.

### Formats des polices et des images

Le texte est dessiné par **`lcd_draw_string` en `0x165C4`**. La routine choisit la police selon l'argument de taille (12, 16, 24 ou 48) et avance `x` de `size/2` à chaque caractère.

Toutes les polices sont :

- **1 bit par pixel**, **balayage par lignes horizontales** (逐行式)
- **MSB = pixel de gauche**, `1` = encre (阴码, 顺向)
- **Lignes complétées à l'octet** (`ceil(largeur / 8)` octets par ligne)
- **Largeur fixe**, **sans compression**, sans table de largeurs
- C'est le style de sortie par défaut d'outils comme PCtoLCD2002. Ce n'est **pas** le format en pages/colonnes du SSD1306.

| Police | Adresse | Glyphes | Octets / glyphe | Indexation |
|---|---|---|---|---|
| ASCII 6×12 | `0x20A8A` | 95 (`0x20`–`0x7E`) | 12 (1 o/ligne, 6 bits utiles) | `(c - 0x20) * 12` |
| ASCII 8×16 | `0x2048A` | 95 (+1 entrée de remplissage) | 16 | `(c - 0x20) * 16` |
| ASCII 12×24 | `0x20EFE` | 95 | 48 (2 o/ligne, 12 bits utiles) | `(c - 0x20) * 48` |
| Chiffres 24×48 | `0x23AA0` | 12 (`.`, `/`, `0`–`9`) | 144 (3 o/ligne) | `(c - 0x2E) * 144` |
| CJK 12×12 | `0x220CE` | 9 | 2 + 24 | enregistrements `{GB2312[2], bitmap}`, recherche linéaire |
| CJK 16×16 | `0x221B8` | 70 | 2 + 32 | idem |
| CJK 24×24 | `0x22B04` | 54 | 2 + 72 | idem |

Les tables CJK sont indexées par un **code GB2312 sur 2 octets**. Le nombre d'entrées est **figé dans le code** des boucles de dessin : pour ajouter un caractère, il faut remplacer une entrée existante, ou modifier cette borne et déplacer la table.

Les images RGB565 sont dessinées par une routine en `0x16568` : brut, ligne par ligne, 2 octets par pixel, **big-endian**, sans en-tête. Elles occupent une zone contiguë de `0x24160` à `0x36470` (brochage USB-C 70×230, brochage Lightning 63×233, un logo 160×30 et quelques icônes).

### Note sur les GPIO

Une première passe d'analyse avait inversé deux helpers GPIO. Les noms confirmés sont :

- `0x12E24` = **`GPIO_ResetPins`**
- `0x12F8C` = **`GPIO_SetPins`**

### Comment dumper son propre firmware

Travaillez uniquement sur un appareil qui vous appartient.

1. **Image applicative du paquet de mise à jour officiel.** L'installeur PC du fabricant fournit un `Tail-QL.bin` brut. L'offset `0` du fichier correspond à l'adresse `0xE000`. Cette image **ne contient pas** le bootloader.
2. **Dump SWD de la flash du MCU.** Le HC32F460 expose le SWD (SWDIO/SWCLK). Si la protection en lecture le permet, un dump complet est le moyen de récupérer le bootloader en `0x0000`–`0x9FFF` et les pages de paramètres en `0xA000`–`0xDFFF`, ainsi que l'application en `0xE000`. Sur un dump complet, passez l'adresse de base du fichier aux scripts avec `--base` (`0x0` si le fichier commence au début de la flash ; `0xE000` s'il s'agit d'une image applicative seule).

Ce dépôt ne fournit aucun dump.

### Extraire et remplacer les polices et les images

Installez la dépendance, puis pointez les scripts vers **votre** `.bin` :

```bash
pip install -r requirements.txt

# Décode les sept tables de polices en planches PNG + fonts.json
python3 scripts/tailql_fonts.py chemin/vers/Tail-QL.bin out_fonts/

# Extrait les images RGB565 connues
python3 scripts/tailql_images.py chemin/vers/Tail-QL.bin out_images/

# Remplace un glyphe ; écrit un NOUVEAU fichier et ne flashe jamais l'appareil
python3 scripts/tailql_patch_glyph.py chemin/vers/Tail-QL.bin patched.bin ascii_8x16 A glyph.png

# Explore une zone 1 bpp brute (adresses flash, base 0xE000 par défaut)
python3 scripts/raw_bitmap_view.py chemin/vers/Tail-QL.bin 0x20A8A 0x20EFE 1 12 preview.png
```

`tailql_patch_glyph.py` seuille et redimensionne le PNG à la cellule de la police. Pour le CJK, le caractère doit déjà exister dans la table. Conservez les octets à l'offset `0x300` (`QLW\0` dans l'image d'origine). Le script n'écrit pas sur l'appareil ; le flashage est à votre charge et sort du cadre de ce dépôt.

### Questions ouvertes

- Le **bootloader en `0x0`–`0x9FFF`** est absent de l'image applicative. Un dump SWD est nécessaire pour confirmer l'adressage des blocs de mise à jour et une éventuelle vérification de l'image par le bootloader.
- **`Updata.exe`** (l'outil de mise à jour côté PC livré avec `mAi.exe`) n'a pas été analysé.
- La datasheet et le manuel de référence du HC32F460 ne sont pas inclus ici ; ils sont à récupérer chez HDSC/XHSC.
