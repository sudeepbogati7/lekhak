"""Fake Wayland tools backed by files in the test root."""


def install_wayland_fakes(t, window_class="firefox"):
    r = t.root
    t.fake("wl-paste", f'''
if [ "$1" = --primary ]; then [ -f {r}/primary.txt ] && cat {r}/primary.txt && exit 0; exit 1; fi
if [ "$1" = --list-types ]; then [ -f {r}/cliptype.txt ] && cat {r}/cliptype.txt && exit 0; [ -f {r}/clip.txt ] && echo text/plain && exit 0; exit 1; fi
if [ "$1" = -t ] || [ "$1" = --type ]; then [ -f {r}/clip.bin ] && cat {r}/clip.bin && exit 0; exit 1; fi
if [ -f {r}/stuckimg.bin ]; then case "$*" in *text/plain*) exit 1;; *) cat {r}/stuckimg.bin; exit 0;; esac; fi
[ -f {r}/clip.txt ] && cat {r}/clip.txt && exit 0
echo "Nothing is copied" >&2; exit 1
''')
    t.fake("wl-copy", f'''
if [ "$1" = --clear ]; then rm -f {r}/clip.txt {r}/clip.bin {r}/cliptype.txt; echo "CLEAR" >> "$LOG"; exit 0; fi
if [ "$1" = --type ] && [ "$2" != text/plain ]; then cat > {r}/clip.bin; echo "$2" > {r}/cliptype.txt; rm -f {r}/clip.txt; echo "COPYTYPE $2" >> "$LOG"; exit 0; fi
cat > {r}/clip.txt; echo "COPY $(cat {r}/clip.txt)" >> "$LOG"
''')
    t.fake("wtype", f'''
echo "WTYPE $*" >> "$LOG"
case "$*" in
  "-M ctrl a -m ctrl") touch {r}/all.flag ;;
  "-M ctrl c -m ctrl")
     if [ -f {r}/all.flag ]; then [ -f {r}/field.txt ] && cp {r}/field.txt {r}/clip.txt
     else [ -f {r}/selection.txt ] && cp {r}/selection.txt {r}/clip.txt; fi ;;
esac
''')
    t.fake("hyprctl", f'''
if [ "$1" = dispatch ]; then
  spec="$2"
  case "$spec" in *'window = "address:'*)
    a=$(printf '%s' "$spec" | sed -n 's/.*address:\\([^"]*\\)".*/\\1/p')
    echo "FOCUS $a" >> "$LOG"; printf '%s' "$a" > {r}/addr.txt; exit 0;;
  esac
  mods=$(printf '%s' "$spec" | sed -n 's/.*mods = "\\([^"]*\\)".*/\\1/p')
  key=$(printf '%s' "$spec" | sed -n 's/.*key = "\\([^"]*\\)".*/\\1/p')
  case "$spec" in *'"down"'*) ;; *) exit 0;; esac
  echo "KEY $mods $key" >> "$LOG"
  case "$mods $key" in
    "CTRL A") touch {r}/all.flag ;;
    "CTRL SHIFT Home") [ -f {r}/before.txt ] && cp {r}/before.txt {r}/sel.txt && cp {r}/sel.txt {r}/primary.txt ;;
    "SHIFT Home") [ -f {r}/line.txt ] && cp {r}/line.txt {r}/sel.txt && cp {r}/sel.txt {r}/primary.txt ;;
    " Right") rm -f {r}/sel.txt ;;
    "CTRL C")
       if [ -f {r}/all.flag ]; then [ -f {r}/field.txt ] && cp {r}/field.txt {r}/clip.txt
       elif [ -f {r}/sel.txt ] && [ -f {r}/slowcopy ]; then (sleep 0.5; cp {r}/sel.txt {r}/clip.txt) >/dev/null 2>&1 &
       elif [ -f {r}/sel.txt ]; then cp {r}/sel.txt {r}/clip.txt
       else [ -f {r}/selection.txt ] && cp {r}/selection.txt {r}/clip.txt; fi ;;
  esac
  exit 0
fi
addr=$(cat {r}/addr.txt 2>/dev/null || echo 0xabc)
pid=$(cat {r}/pid.txt 2>/dev/null || echo 0)
echo "{{\\"class\\": \\"{window_class}\\", \\"address\\": \\"$addr\\", \\"pid\\": $pid}}"
''')
    t.fake("notify-send", 'echo "NOTIFY $*" >> "$LOG"\n')


def write(t, name, text):
    (t.root / name).write_text(text)
