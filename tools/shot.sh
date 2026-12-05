#!/bin/bash
# 用法: shot.sh out.png file1.svg file2.svg ...  把多张 SVG 拼成一页截图
out=$1; shift
html=${TMPDIR:-/tmp}/cb_sheet_$$.html
{ echo '<html><body style="margin:0;background:#ddd;display:flex;flex-wrap:wrap;gap:8px;padding:8px;width:1296px">'
  for f in "$@"; do echo "<img src=\"file://$f\" width=640>"; done
  echo '</body></html>'; } > $html
n=$#; rows=$(( (n+1)/2 ))
"/Applications/Brave Browser.app/Contents/MacOS/Brave Browser" --headless=new --disable-gpu --hide-scrollbars --allow-file-access-from-files \
  --window-size=1312,$(( rows*408+16 )) --screenshot=$out file://$html >/dev/null 2>&1
