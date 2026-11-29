#!/usr/bin/env bash
# Lädt die Fotos von boabao.es (Squarespace-CDN) und rechnet sie als WebP für die Demo-Seite um.
# Die Bilder gehören Boa-Bao und werden deshalb nicht ins Repo eingecheckt (siehe .gitignore).
# Benötigt: curl, ImageMagick (convert).
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p assets .raw
CDN="https://images.squarespace-cdn.com/content/v1/5fce169890e5b06becb45dce"
# name|pfad auf dem CDN|breite
while IFS='|' read -r name path width; do
  [ -z "$name" ] && continue
  ext="${path##*.}"
  raw=".raw/$name.$ext"
  [ -s "$raw" ] || curl -sSL -A "Mozilla/5.0" -o "$raw" "$CDN/$path?format=2500w"
  if [ "$ext" = "png" ]; then
    convert "$raw" -resize "${width}x" -define webp:lossless=true "assets/$name.webp"
  else
    convert "$raw" -resize "${width}x>" -strip -quality 76 "assets/$name.webp"
  fi
  echo "assets/$name.webp"
done <<'LIST'
hero-fachada|1607698558335-T9U0W83GAVPMRWVQ1ZZV/boa-bao-barcelona.jpg|1600
hero-sala|1607696444848-DM5CKK1ONPTZ9X389W2W/BoaBaoBarcelona-footer.jpg|1920
hero-padthai|1607695524937-CVYLLEJRE7BVZYT6W8WF/BoaBaoBarcelona-separador.jpg|1920
sala-escalera|1607694722707-33K90453KP4QHJLKRC6W/image-asset.jpeg|1100
barra|1617362178508-WQMXKVGV8ARQUC49MR1Y/boa-bao-barcelona-1.jpg|1100
lima|1607695950282-IQYU3RPKXUGVMJHNP0OG/boa-bao-barcelona-3.jpg|900
tomyam|1607695991354-O1JN0UDVVANKR4FDGNV5/boa-bao-barcelona-4.jpg|900
coctel|1607696023746-4CSK6EVSOFDEGC4AOJUC/boa-bao-barcelona-5.jpg|1000
curry|1607696055061-ODJFELDEUFD60AEMGNRZ/boa-bao-barcelona-6.jpg|900
postre|1607696085274-2JICDPTULU368IE59T6N/boa-bao-barcelona-7.jpg|900
dimsum|1607696184888-L28D4IYPOCAX329JEG0V/boa-bao-barcelona-8.jpg|1000
palillos|1617362193807-0AKYTFZJQR5VAR3VEXP4/BoaBao181.jpg|900
pasaporte|1617362209502-JR08U2L1MX7BI0TFEM5C/BoaBao186.jpg|900
retrato|1617362204273-E1468KN90EEPKRVX6ARG/Bao_Bao_-21.JPG|900
rincon|1617362224031-BLDGU7DQ9WB7L5KC4APP/Estu%CC%81dioCozinhaBoaBaoBarcelona-10+copia.jpg|900
ventanal|1617362231236-OHMA9LJ74R62OWDNK2HZ/IMG_2983.jpg|900
mono|1617362236127-WJATVM512MWLT5TP5ELG/monkey47-019.jpg|900
caligrafia|1617362239975-J1NCLRB60VBI9JSBX535/IMG_2996.jpg|900
delivery|1647876871234-02G9S57U13UJCM217OCJ/boabao-delivery-barcelona.jpg|1000
logo|1627450483338-ZROF012Y5EO3Y01EWSOL/BOA-BAO.png|600
LIST
